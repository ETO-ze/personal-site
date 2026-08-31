$ErrorActionPreference = "Stop"
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$serverScript = Join-Path $PSScriptRoot "serve-static.ps1"
$syncScript = Join-Path $PSScriptRoot "sync-personal-page.ps1"
$siteRoot = Join-Path $projectRoot "site"
$stdoutLog = Join-Path $env:TEMP "duskrain-static-server-test.out.log"
$stderrLog = Join-Path $env:TEMP "duskrain-static-server-test.err.log"
$server = $null

try {
    & $syncScript -Check
    $compatibilityPage = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $projectRoot "personal-index.html")
    if ($compatibilityPage -notmatch '<style>' -or $compatibilityPage -notmatch '<script>' -or $compatibilityPage -match '/personal/(personal|motion)\.(css|js)') {
        throw "The generated personal-index.html is not a self-contained compatibility page."
    }

    $mainPage = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $siteRoot "index.html")
    $systemPage = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $siteRoot "personal\index.html")
    if ($mainPage -notmatch '<link rel="canonical" href="https://duskrain.cn/">' -or $mainPage -match '/personal/motion\.js|anime\.esm') {
        throw "The root URL is not configured as the modular personal site."
    }
    if ($systemPage -notmatch '<title>DuskRain Control Nexus</title>' -or $systemPage -match '/personal/motion\.js') {
        throw "The /personal/ URL is not configured as the system entry page."
    }

    $server = Start-Process -FilePath "powershell.exe" -ArgumentList @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", $serverScript,
        "-Root", $siteRoot,
        "-Port", "8879",
        "-NoBrowser"
    ) -WindowStyle Hidden -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog -PassThru

    $ready = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        Start-Sleep -Milliseconds 250
        if (Get-NetTCPConnection -LocalPort 8879 -State Listen -ErrorAction SilentlyContinue) {
            $ready = $true
            break
        }
    }
    if (-not $ready) {
        throw "Static server did not start."
    }

    $checks = @(
        "http://127.0.0.1:8879/",
        "http://127.0.0.1:8879/personal/",
        "http://127.0.0.1:8879/styles.css",
        "http://127.0.0.1:8879/personal/personal.css",
        "http://127.0.0.1:8879/personal/personal.js",
        "http://127.0.0.1:8879/account/",
        "http://127.0.0.1:8879/auth/auth.css",
        "http://127.0.0.1:8879/auth/session.js",
        "http://127.0.0.1:8879/account/messages/",
        "http://127.0.0.1:8879/account/messages/messages.css",
        "http://127.0.0.1:8879/account/messages/messages.js",
        "http://127.0.0.1:8879/account/investment/",
        "http://127.0.0.1:8879/account/investment/investment.css",
        "http://127.0.0.1:8879/account/investment/investment.js",
        "http://127.0.0.1:8879/account/investment-d889d1f5240580696d85/",
        "http://127.0.0.1:8879/account/investment-d889d1f5240580696d85/admin.css",
        "http://127.0.0.1:8879/account/investment-d889d1f5240580696d85/admin.js",
        "http://127.0.0.1:8879/personal/assets/duskrain-planet-horizon-mobile.avif"
    )
    foreach ($url in $checks) {
        $response = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 10
        "{0}`t{1}`t{2}" -f $response.StatusCode, $response.RawContentLength, $url
    }
}
finally {
    if ($server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id -Force
        $server.WaitForExit()
    }
    if (Test-Path -LiteralPath $stderrLog) {
        $errors = Get-Content -Raw -LiteralPath $stderrLog
        if ($errors) {
            Write-Warning $errors
        }
    }
}
