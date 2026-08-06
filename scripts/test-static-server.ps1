$ErrorActionPreference = "Stop"
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$serverScript = Join-Path $PSScriptRoot "serve-static.ps1"
$siteRoot = Join-Path $projectRoot "site"
$stdoutLog = Join-Path $env:TEMP "duskrain-static-server-test.out.log"
$stderrLog = Join-Path $env:TEMP "duskrain-static-server-test.err.log"
$server = $null

try {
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

