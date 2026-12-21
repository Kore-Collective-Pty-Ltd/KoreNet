#!/usr/bin/env pwsh
# fix-indent.ps1 — adds 2-space indent to broken env items in sub-chart values.yaml files
# Root cause: lines after "key: UNIVERSAL_LICK_HMAC_KEY" dropped to 0-indent instead of 2-indent

$chartDir = Join-Path $PSScriptRoot "charts"
# Skip locally modified files that already have correct changes
$skipCharts = @("uma", "verify")

$fixed = 0; $alreadyOk = 0; $skipped = 0

$dirs = Get-ChildItem $chartDir -Directory | Where-Object { $skipCharts -notcontains $_.Name }

foreach ($dir in $dirs) {
    $file = Join-Path $dir.FullName "values.yaml"
    if (-not (Test-Path $file)) { continue }

    $lines = [System.IO.File]::ReadAllLines($file)

    # Find the line index of the HMAC key (1-based in shell output = 0-based here)
    $breakIdx = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^\s+key:\s+UNIVERSAL_LICK_HMAC_KEY') {
            # Only fix if the NEXT line starts with "- " at 0-indent (broken)
            if (($i + 1) -lt $lines.Count -and $lines[$i + 1] -match '^- ') {
                $breakIdx = $i + 1
            }
            break
        }
    }

    if ($breakIdx -eq -1) {
        $alreadyOk++
        continue
    }

    # Add 2 spaces to every line from breakIdx until a top-level YAML key (^[a-zA-Z])
    $modified = $false
    for ($i = $breakIdx; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^[a-zA-Z]') { break }   # top-level key — stop
        if ($lines[$i] -eq '') { continue }              # blank lines — leave as-is
        $lines[$i] = '  ' + $lines[$i]
        $modified = $true
    }

    if ($modified) {
        [System.IO.File]::WriteAllLines($file, $lines, [System.Text.Encoding]::UTF8)
        $fixed++
        Write-Host "FIXED  $($dir.Name)" -ForegroundColor Green
    } else {
        $alreadyOk++
    }
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor Cyan
Write-Host "Fixed   : $fixed" -ForegroundColor Green
Write-Host "Already OK / no pattern : $alreadyOk"
Write-Host "Skipped (local edits)   : $($skipCharts.Count)"
