param(
    [switch]$Check
)

$ErrorActionPreference = "Stop"
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$source = Join-Path $projectRoot "site\index.html"
$styles = Join-Path $projectRoot "site\personal\personal.css"
$scripts = Join-Path $projectRoot "site\personal\personal.js"
$target = Join-Path $projectRoot "personal-index.html"
$systemSource = Join-Path $projectRoot "site\personal\index.html"
$systemTarget = Join-Path $projectRoot "landing-index.html"

foreach ($path in @($source, $styles, $scripts, $systemSource)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Personal page source is missing: $path"
    }
}

$sourceHtml = Get-Content -Raw -Encoding UTF8 -LiteralPath $source
$styleText = (Get-Content -Raw -Encoding UTF8 -LiteralPath $styles).Trim()
$scriptText = (Get-Content -Raw -Encoding UTF8 -LiteralPath $scripts).Trim()
$styleTag = "  <style>`r`n$styleText`r`n  </style>"
$scriptTag = "  <script>`r`n$scriptText`r`n  </script>"
$styleMarker = '<link rel="stylesheet" href="/personal/personal\.css\?v=[^"]+">'
$scriptMarker = '<script src="/personal/personal\.js\?v=[^"]+"></script>'

if ([regex]::Matches($sourceHtml, $styleMarker).Count -ne 1 -or [regex]::Matches($sourceHtml, $scriptMarker).Count -ne 1) {
    throw "Personal page compatibility markers were not found exactly once in: $source"
}

$compatibilityHtml = [regex]::Replace(
    $sourceHtml,
    $styleMarker,
    [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $styleTag },
    1
)
$compatibilityHtml = [regex]::Replace(
    $compatibilityHtml,
    $scriptMarker,
    [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $scriptTag },
    1
)

if ($compatibilityHtml -match $styleMarker -or $compatibilityHtml -match $scriptMarker) {
    throw "Personal page compatibility markers were not fully replaced in: $source"
}

$expectedHash = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.UTF8Encoding]::new($false).GetBytes($compatibilityHtml)
    )
).Replace("-", "")
$targetHash = if (Test-Path -LiteralPath $target -PathType Leaf) {
    (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
}
else {
    $null
}

$systemHtml = Get-Content -Raw -Encoding UTF8 -LiteralPath $systemSource
$expectedSystemHash = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.UTF8Encoding]::new($false).GetBytes($systemHtml)
    )
).Replace("-", "")
$systemTargetHash = if (Test-Path -LiteralPath $systemTarget -PathType Leaf) {
    (Get-FileHash -LiteralPath $systemTarget -Algorithm SHA256).Hash
}
else {
    $null
}

if ($Check) {
    if ($expectedHash -ne $targetHash) {
        throw "personal-index.html is out of sync. Run scripts\\sync-personal-page.ps1."
    }
    if ($expectedSystemHash -ne $systemTargetHash) {
        throw "landing-index.html is out of sync. Run scripts\\sync-personal-page.ps1."
    }

    Write-Host "Root and system-entry compatibility copies are in sync."
    return
}

[System.IO.File]::WriteAllText($target, $compatibilityHtml, [System.Text.UTF8Encoding]::new($false))
[System.IO.File]::WriteAllText($systemTarget, $systemHtml, [System.Text.UTF8Encoding]::new($false))
Write-Host "Generated compatibility copies for the personal root and system entry pages."
