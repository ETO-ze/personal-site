param([switch]$Quiet)

$ErrorActionPreference = "Stop"
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$runtimeFile = Join-Path $projectRoot ".local-data\runtime.json"

function Stop-RecordedProcess([int]$ProcessId, [string]$ExpectedMarker) {
    if ($ProcessId -le 0) { return $false }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
    if (-not $process) { return $false }
    $commandLine = [string]$process.CommandLine
    if (
        $commandLine.IndexOf($projectRoot, [System.StringComparison]::OrdinalIgnoreCase) -lt 0 -or
        $commandLine.IndexOf($ExpectedMarker, [System.StringComparison]::OrdinalIgnoreCase) -lt 0
    ) {
        if (-not $Quiet) {
            Write-Warning "Skipped process $ProcessId because it does not belong to this project."
        }
        return $false
    }
    Stop-Process -Id $ProcessId -Force
    return $true
}

if (-not (Test-Path -LiteralPath $runtimeFile -PathType Leaf)) {
    if (-not $Quiet) { Write-Host "DuskRain is not running." }
    exit 0
}

try {
    $runtime = Get-Content -Raw -LiteralPath $runtimeFile | ConvertFrom-Json
    $gatewayStopped = Stop-RecordedProcess ([int]$runtime.gateway_pid) "local-gateway.py"
    $backendStopped = Stop-RecordedProcess ([int]$runtime.backend_pid) "auth-service\server.py"
    if (-not $Quiet) {
        if ($gatewayStopped -or $backendStopped) {
            Write-Host "DuskRain local services stopped." -ForegroundColor Green
        }
        else {
            Write-Host "No running DuskRain process was found."
        }
    }
}
finally {
    Remove-Item -LiteralPath $runtimeFile -Force -ErrorAction SilentlyContinue
}
