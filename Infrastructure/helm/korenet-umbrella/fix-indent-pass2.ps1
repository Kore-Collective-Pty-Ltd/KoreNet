#!/usr/bin/env pwsh
# fix-indent-pass2.ps1 — second pass for remaining indentation issues:
# 1. Fixes 0-indent "- name:" items inside env: blocks (before UNIVERSAL_LICK_HMAC_KEY)
# 2. Fixes their children (2-space items that should be 4-space after their parent is fixed)
# 3. Converts map-style "  KEY: VALUE" env items to sequence-style "  - name: KEY\n    value: VALUE"

$chartDir = Join-Path $PSScriptRoot "charts"
$skipCharts = @("uma", "verify")

$fixed = 0; $alreadyOk = 0

$dirs = Get-ChildItem $chartDir -Directory | Where-Object { $skipCharts -notcontains $_.Name }

foreach ($dir in $dirs) {
    $file = Join-Path $dir.FullName "values.yaml"
    if (-not (Test-Path $file)) { continue }

    $lines = [System.IO.File]::ReadAllLines($file)
    $modified = $false

    # Find env: at top-level
    $envStart = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -eq 'env:') { $envStart = $i; break }
    }
    if ($envStart -eq -1) { $alreadyOk++; continue }

    # --- Pass A: fix 0-indent "- name:" list items and their children inside env block ---
    $inBrokenRange = $false
    $hasZeroIndentItems = $false

    for ($i = $envStart + 1; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]

        # Top-level key = exit env block
        if ($line -match '^[a-zA-Z]') { break }
        if ($line -eq '') { continue }

        if ($line -match '^- ') {
            # 0-indent list item inside env → broken
            $inBrokenRange = $true
            $hasZeroIndentItems = $true
            $lines[$i] = '  ' + $line
            $modified = $true
        } elseif ($line -match '^  - ') {
            # 2-indent list item → already correct, exit broken range
            $inBrokenRange = $false
        } elseif ($inBrokenRange -and $line -match '^  ') {
            # Child item of a broken 0-indent → needs 2 more spaces
            $lines[$i] = '  ' + $line
            $modified = $true
        }
    }

    # --- Pass B: fix map-style "  KEY: VALUE" items inside env block ---
    # Only needed if env block has map items (lines matching '^  [A-Z][^-]' but not '^  -')
    $envLines = New-Object System.Collections.Generic.List[string]
    $hasMixedMap = $false
    $envEnd = $envStart + 1

    for ($i = $envStart + 1; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($line -match '^[a-zA-Z]') { $envEnd = $i; break }
        if ($line -eq '') { $envLines.Add($line); continue }

        # Check for map-style item: "  KEY: VALUE" (2-indent key: value, not a list item)
        if ($line -match '^  [a-zA-Z_][^:]*:') {
            $hasMixedMap = $true
        }
        $envLines.Add($line)
    }

    if ($hasMixedMap) {
        # Convert map items to sequence items
        $newEnvLines = New-Object System.Collections.Generic.List[string]
        $i2 = 0
        while ($i2 -lt $envLines.Count) {
            $line = $envLines[$i2]
            if ($line -eq '') { $newEnvLines.Add($line); $i2++; continue }

            # Map-style item: "  KEY: VALUE or "  KEY: 'VALUE'"
            if ($line -match '^  ([a-zA-Z_][^-][^:]*?):\s*(.*)$') {
                $key = $Matches[1].TrimEnd()
                $val = $Matches[2].Trim()
                $newEnvLines.Add("  - name: $key")
                if ($val -ne '') {
                    $newEnvLines.Add("    value: $val")
                }
                $modified = $true
                $i2++
            } else {
                $newEnvLines.Add($line)
                $i2++
            }
        }

        # Replace env block in lines array
        $beforeEnv = [System.Linq.Enumerable]::Take($lines, $envStart + 1)
        $afterEnv  = [System.Linq.Enumerable]::Skip($lines, $envEnd)
        $newLines  = [System.Linq.Enumerable]::Concat($beforeEnv, $newEnvLines)
        $newLines  = [System.Linq.Enumerable]::Concat($newLines, $afterEnv)
        $lines = [System.Linq.Enumerable]::ToArray($newLines)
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
Write-Host "Already OK : $alreadyOk"
