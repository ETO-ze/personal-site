param(
    [int]$PublicPort = 8787,
    [int]$BackendPort = 9095,
    [switch]$NoBrowser,
    [switch]$SkipOwnerPrompt
)

$ErrorActionPreference = "Stop"
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$siteRoot = Join-Path $projectRoot "site"
$authRoot = Join-Path $projectRoot "auth-service"
$runtimeRoot = Join-Path $projectRoot ".local-data"
$logRoot = Join-Path $runtimeRoot "logs"
$runtimeFile = Join-Path $runtimeRoot "runtime.json"
$databasePath = Join-Path $runtimeRoot "auth.sqlite3"
$venvRoot = Join-Path $projectRoot ".venv"
$venvPython = Join-Path $venvRoot "Scripts\python.exe"
$wheelhouse = Join-Path $projectRoot "wheelhouse"
$gatewayScript = Join-Path $PSScriptRoot "local-gateway.py"
$backendScript = Join-Path $authRoot "server.py"
$syncScript = Join-Path $PSScriptRoot "sync-personal-page.ps1"

function Find-PythonBootstrap {
    $pyLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        return @{ File = $pyLauncher.Source; Prefix = @("-3") }
    }
    $python = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if ($python) {
        return @{ File = $python.Source; Prefix = @() }
    }
    throw "Python 3.10 or newer was not found. Install Python from python.org, then run Start DuskRain.cmd again."
}

function Test-PortAvailable([int]$Port) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
        $listener.Start()
        return $true
    }
    catch {
        return $false
    }
    finally {
        if ($listener) { $listener.Stop() }
    }
}

function Wait-Healthy([string]$Url, [System.Diagnostics.Process]$Process, [string]$Name) {
    for ($attempt = 0; $attempt -lt 50; $attempt++) {
        if ($Process.HasExited) {
            throw "$Name stopped before it became ready."
        }
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
            if ($response.StatusCode -eq 200) { return }
        }
        catch {
            Start-Sleep -Milliseconds 200
        }
    }
    throw "$Name did not become ready."
}

function New-EphemeralSecret {
    $bytes = New-Object byte[] 32
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return ([System.BitConverter]::ToString($bytes)).Replace("-", "").ToLowerInvariant()
}

function Quote-ProcessArgument([string]$Value) {
    return '"' + $Value.Replace('"', '\"') + '"'
}

if (Test-Path -LiteralPath $runtimeFile -PathType Leaf) {
    try {
        $existing = Get-Content -Raw -LiteralPath $runtimeFile | ConvertFrom-Json
        $existingGateway = Get-Process -Id ([int]$existing.gateway_pid) -ErrorAction Stop
        $existingUrl = [string]$existing.url
        $response = Invoke-WebRequest -UseBasicParsing -Uri ($existingUrl.TrimEnd("/") + "/__local/healthz") -TimeoutSec 2
        if ($existingGateway -and $response.StatusCode -eq 200) {
            Write-Host "DuskRain is already running: $existingUrl" -ForegroundColor Green
            if (-not $NoBrowser) { Start-Process $existingUrl }
            exit 0
        }
    }
    catch {
        & (Join-Path $PSScriptRoot "stop-local.ps1") -Quiet
    }
}

if ($PublicPort -eq $BackendPort) {
    throw "The public and backend ports must be different."
}
if (-not (Test-PortAvailable $PublicPort)) {
    throw "Local port $PublicPort is already in use. Stop the other program or choose another -PublicPort."
}
if (-not (Test-PortAvailable $BackendPort)) {
    throw "Local backend port $BackendPort is already in use. Stop the other program or choose another -BackendPort."
}

New-Item -ItemType Directory -Path $runtimeRoot -Force | Out-Null
New-Item -ItemType Directory -Path $logRoot -Force | Out-Null

Write-Host "Preparing the local DuskRain runtime..." -ForegroundColor Cyan
$bootstrap = Find-PythonBootstrap
$versionText = & $bootstrap.File @($bootstrap.Prefix) -c "import sys; print('.'.join(map(str, sys.version_info[:3]))); raise SystemExit(sys.version_info < (3, 10))"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.10 or newer is required. Found: $versionText"
}
if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    & $bootstrap.File @($bootstrap.Prefix) -m venv $venvRoot
    if ($LASTEXITCODE -ne 0) { throw "Unable to create the local Python environment." }
}
$requirements = Join-Path $authRoot "requirements.txt"
$installed = $false
if (Test-Path -LiteralPath $wheelhouse -PathType Container) {
    & $venvPython -m pip install --disable-pip-version-check --quiet --no-index --find-links $wheelhouse -r $requirements
    $installed = $LASTEXITCODE -eq 0
}
if (-not $installed) {
    & $venvPython -m pip install --disable-pip-version-check --quiet -r $requirements
    $installed = $LASTEXITCODE -eq 0
}
if (-not $installed) { throw "Unable to install the local account-service dependency." }

& $syncScript
if ($LASTEXITCODE -ne 0) { throw "Unable to refresh the local compatibility page." }

$baseUrl = "http://127.0.0.1:$PublicPort"
$env:DUSKRAIN_AUTH_DB = $databasePath
$env:DUSKRAIN_AUTH_SECRET = New-EphemeralSecret
$env:DUSKRAIN_AUTH_BASE_URL = $baseUrl
$env:DUSKRAIN_AUTH_ALLOWED_ORIGIN = $baseUrl
$env:DUSKRAIN_AUTH_MAIL_MODE = "disabled"
$env:DUSKRAIN_AUTH_REQUIRE_EMAIL_VERIFICATION = "false"
$env:DUSKRAIN_AUTH_REGISTRATION_ENABLED = "true"
$env:DUSKRAIN_LONGBRIDGE_OVERNIGHT_ENABLED = "false"

$backend = $null
$gateway = $null
try {
    Push-Location $authRoot
    try {
        & $venvPython "manage.py" "init-db"
        if ($LASTEXITCODE -ne 0) { throw "Unable to initialize the local database." }

        $ownerCountCode = 'import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute("select count(*) from users where role=''owner'' and status=''active''").fetchone()[0])'
        $ownerCount = [int](& $venvPython -c $ownerCountCode $databasePath)
        if ($ownerCount -eq 0 -and -not $SkipOwnerPrompt) {
            Write-Host ""
            Write-Host "No local owner exists yet. Create one now to use the hidden management pages." -ForegroundColor Yellow
            $choice = Read-Host "Create a local owner now? [Y/n]"
            if ([string]::IsNullOrWhiteSpace($choice) -or $choice.Trim().ToLowerInvariant() -eq "y") {
                $email = Read-Host "Local owner email"
                $displayName = Read-Host "Display name"
                & $venvPython "manage.py" "create-user" "--email" $email "--display-name" $displayName "--role" "owner"
                if ($LASTEXITCODE -ne 0) { throw "The local owner was not created." }
            }
        }
    }
    finally {
        Pop-Location
    }

    $backendOut = Join-Path $logRoot "auth-service.out.log"
    $backendError = Join-Path $logRoot "auth-service.error.log"
    $backendArgs = "-u $(Quote-ProcessArgument $backendScript) --host 127.0.0.1 --port $BackendPort"
    $backend = Start-Process -FilePath $venvPython -ArgumentList $backendArgs -WorkingDirectory $authRoot -WindowStyle Hidden -RedirectStandardOutput $backendOut -RedirectStandardError $backendError -PassThru
    Wait-Healthy "http://127.0.0.1:$BackendPort/healthz" $backend "The local account service"

    $gatewayOut = Join-Path $logRoot "gateway.out.log"
    $gatewayError = Join-Path $logRoot "gateway.error.log"
    $gatewayArgs = "-u $(Quote-ProcessArgument $gatewayScript) --host 127.0.0.1 --port $PublicPort --site-root $(Quote-ProcessArgument $siteRoot) --backend-host 127.0.0.1 --backend-port $BackendPort"
    $gateway = Start-Process -FilePath $venvPython -ArgumentList $gatewayArgs -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput $gatewayOut -RedirectStandardError $gatewayError -PassThru
    Wait-Healthy "$baseUrl/__local/healthz" $gateway "The local site"

    @{
        project_root = $projectRoot
        url = "$baseUrl/"
        public_port = $PublicPort
        backend_port = $BackendPort
        gateway_pid = $gateway.Id
        backend_pid = $backend.Id
        started_at = [DateTimeOffset]::Now.ToString("o")
    } | ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath $runtimeFile

    Write-Host ""
    Write-Host "DuskRain is running: $baseUrl/" -ForegroundColor Green
    Write-Host "Local data: $runtimeRoot"
    Write-Host "Double-click Stop DuskRain.cmd when you are finished."
    if (-not $NoBrowser) { Start-Process "$baseUrl/" }
}
catch {
    if ($gateway -and -not $gateway.HasExited) { Stop-Process -Id $gateway.Id -Force }
    if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force }
    throw
}
finally {
    Remove-Item Env:DUSKRAIN_AUTH_SECRET -ErrorAction SilentlyContinue
}
