param(
    [string]$Root = (Join-Path $PSScriptRoot "..\site"),
    [int]$Port = 8787,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$siteRoot = [System.IO.Path]::GetFullPath((Resolve-Path -LiteralPath $Root).Path)
$siteRootPrefix = $siteRoot.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
$listener = $null
$selectedPort = $null

for ($candidate = $Port; $candidate -lt ($Port + 10); $candidate++) {
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $candidate)
        $listener.Start()
        $selectedPort = $candidate
        break
    }
    catch {
        if ($listener) {
            $listener.Stop()
            $listener = $null
        }
    }
}

if (-not $listener) {
    throw "No available local port was found between $Port and $($Port + 9)."
}

$mimeTypes = @{
    ".html" = "text/html; charset=utf-8"
    ".css" = "text/css; charset=utf-8"
    ".js" = "text/javascript; charset=utf-8"
    ".json" = "application/json; charset=utf-8"
    ".svg" = "image/svg+xml"
    ".png" = "image/png"
    ".jpg" = "image/jpeg"
    ".jpeg" = "image/jpeg"
    ".gif" = "image/gif"
    ".webp" = "image/webp"
    ".avif" = "image/avif"
    ".ico" = "image/x-icon"
    ".txt" = "text/plain; charset=utf-8"
}

function Send-Response {
    param(
        [System.IO.Stream]$Stream,
        [int]$StatusCode,
        [string]$StatusText,
        [byte[]]$Body,
        [string]$ContentType = "text/plain; charset=utf-8",
        [bool]$SendBody = $true
    )

    $headers = "HTTP/1.1 $StatusCode $StatusText`r`nContent-Type: $ContentType`r`nContent-Length: $($Body.Length)`r`nCache-Control: no-cache`r`nConnection: close`r`n`r`n"
    $headerBytes = [System.Text.Encoding]::ASCII.GetBytes($headers)
    $Stream.Write($headerBytes, 0, $headerBytes.Length)
    if ($SendBody -and $Body.Length -gt 0) {
        $Stream.Write($Body, 0, $Body.Length)
    }
}

$url = "http://127.0.0.1:$selectedPort/"
Write-Host "DuskRain preview: $url"
Write-Host "Press Ctrl+C to stop."
if (-not $NoBrowser) {
    Start-Process $url
}

try {
    while ($true) {
        $client = $listener.AcceptTcpClient()
        try {
            $stream = $client.GetStream()
            $reader = [System.IO.StreamReader]::new($stream, [System.Text.Encoding]::ASCII, $false, 4096, $true)
            $requestLine = $reader.ReadLine()
            if ([string]::IsNullOrWhiteSpace($requestLine)) {
                continue
            }

            while ($true) {
                $headerLine = $reader.ReadLine()
                if ([string]::IsNullOrEmpty($headerLine)) {
                    break
                }
            }

            $parts = $requestLine.Split(" ")
            if ($parts.Length -lt 2 -or $parts[0] -notin @("GET", "HEAD")) {
                $body = [System.Text.Encoding]::UTF8.GetBytes("Method not allowed")
                Send-Response -Stream $stream -StatusCode 405 -StatusText "Method Not Allowed" -Body $body
                continue
            }

            $requestPath = [System.Uri]::UnescapeDataString(($parts[1] -split "\?", 2)[0])
            if ($requestPath.EndsWith("/")) {
                $requestPath += "index.html"
            }

            $relativePath = $requestPath.TrimStart("/").Replace("/", [System.IO.Path]::DirectorySeparatorChar)
            $filePath = [System.IO.Path]::GetFullPath((Join-Path $siteRoot $relativePath))
            $insideRoot = $filePath.StartsWith($siteRootPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or $filePath.Equals($siteRoot, [System.StringComparison]::OrdinalIgnoreCase)

            if (-not $insideRoot) {
                $body = [System.Text.Encoding]::UTF8.GetBytes("Forbidden")
                Send-Response -Stream $stream -StatusCode 403 -StatusText "Forbidden" -Body $body
                continue
            }

            if (-not (Test-Path -LiteralPath $filePath -PathType Leaf)) {
                $body = [System.Text.Encoding]::UTF8.GetBytes("Not found")
                Send-Response -Stream $stream -StatusCode 404 -StatusText "Not Found" -Body $body
                continue
            }

            $body = [System.IO.File]::ReadAllBytes($filePath)
            $extension = [System.IO.Path]::GetExtension($filePath).ToLowerInvariant()
            $contentType = if ($mimeTypes.ContainsKey($extension)) { $mimeTypes[$extension] } else { "application/octet-stream" }
            Send-Response -Stream $stream -StatusCode 200 -StatusText "OK" -Body $body -ContentType $contentType -SendBody ($parts[0] -eq "GET")
        }
        catch {
            Write-Warning $_.Exception.Message
        }
        finally {
            $client.Close()
        }
    }
}
finally {
    $listener.Stop()
}
