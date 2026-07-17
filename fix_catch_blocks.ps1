# fix_catch_blocks.ps1
# Replaces all catch (Exception ex) blocks that contain "Success = false" + "return"
# with: _logger.LogError(ex, "..."); throw;
# Handles nested braces (e.g., await _auditTrail.LogAsync("...", new { ... }))

$root = "C:\Code\KoreNetFinal\KoreNet"
$fixedFiles = 0
$skippedFiles = 0
$totalReplacements = 0

function Get-BraceDepthDelta {
    # Count brace depth change for a line, ignoring braces inside string literals
    param ([string]$line)
    $inSingle = $false   # not used in C#, but safe guard
    $inDouble = $false
    $inVerbatim = $false
    $depth = 0
    $chars = $line.ToCharArray()
    for ($c = 0; $c -lt $chars.Length; $c++) {
        $ch = $chars[$c]
        if ($inDouble) {
            if ($ch -eq '"') {
                # End of string (unless preceded by backslash-escape in an interpolated string)
                # For simplicity: check for \" escape (not backslash at end of line)
                if ($c -gt 0 -and $chars[$c-1] -eq '\') { continue }
                $inDouble = $false
            }
            # Skip characters inside strings — they don't affect brace depth
            continue
        }
        if ($ch -eq '"') { $inDouble = $true; continue }
        if ($ch -eq '/' -and $c + 1 -lt $chars.Length -and $chars[$c+1] -eq '/') {
            break  # rest of line is comment
        }
        if ($ch -eq '{') { $depth++ }
        elseif ($ch -eq '}') { $depth-- }
    }
    return $depth
}

function Fix-File {
    param ([string]$path)

    $raw = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
    # Normalise line endings to LF for processing; we'll restore CRLF at end
    $hasCrlf = $raw.Contains("`r`n")
    $text = $raw.Replace("`r`n", "`n")
    $lines = $text -split "`n"

    # Check if file has a _logger field — if not, only emit throw; (safe compile)
    $fileHasLogger = $raw -match '\b_logger\b'

    $out = [System.Collections.Generic.List[string]]::new($lines.Count)
    $i = 0
    $replacements = 0

    while ($i -lt $lines.Count) {
        $line = $lines[$i]

        # Match: catch (Exception ex)  -- also catches catch (Exception ex) { on same line
        if ($line -match '^(\s*)catch\s*\(\s*(Exception|System\.Exception)\s+ex\s*\)') {
            $catchIndent = $matches[1]
            $bodyIndent  = $catchIndent + "    "
            $out.Add($line)
            $i++

            # Skip blank lines between catch(...) and the opening brace
            while ($i -lt $lines.Count -and $lines[$i].Trim() -eq '') {
                $out.Add($lines[$i])
                $i++
            }

            # Opening brace on its own line  OR  catch already has { at end of same line
            if ($i -lt $lines.Count -and $lines[$i].Trim() -eq '{') {
                $out.Add($lines[$i])
                $i++
            }
            # (If brace was on catch line itself it was already added; braceDepth starts at 1 below)

            # Bracket-count body until matching closing brace (handles nested new { ... })
            $braceDepth = 1
            $bodyLines = [System.Collections.Generic.List[string]]::new()
            $closingBraceLine = ""

            while ($i -lt $lines.Count -and $braceDepth -gt 0) {
                $bodyLine = $lines[$i]
                $delta = Get-BraceDepthDelta -line $bodyLine
                $braceDepth += $delta

                if ($braceDepth -le 0) {
                    $closingBraceLine = $bodyLine
                } else {
                    $bodyLines.Add($bodyLine)
                }
                $i++
            }

            # Decide whether this block should be fixed
            $bodyText = $bodyLines -join "`n"
            $hasSuccessFalse = $bodyText -match '\bSuccess\s*=\s*false\b'
            $hasReturn       = $bodyText -match '\breturn\b'

            if ($hasSuccessFalse -and $hasReturn) {
                # Extract existing _logger.LogError line (if any) — keep exactly one
                $logErrorLine = $bodyLines |
                    Where-Object { $_ -match '_logger\.LogError\(\s*ex\b' } |
                    Select-Object -First 1

                # Emit fixed block body + closing brace
                if ($logErrorLine) {
                    $out.Add($logErrorLine)
                } elseif ($fileHasLogger) {
                    $out.Add("$bodyIndent" + '_logger.LogError(ex, "Operation failed.");')
                }
                # If no _logger in file at all, just throw; — avoids compile error
                $out.Add("$bodyIndent" + "throw;")
                $out.Add($closingBraceLine)
                $replacements++
            } else {
                # Leave block unchanged
                foreach ($bl in $bodyLines) { $out.Add($bl) }
                $out.Add($closingBraceLine)
            }
        } else {
            $out.Add($line)
            $i++
        }
    }

    if ($replacements -gt 0) {
        $result = $out -join "`n"
        if ($hasCrlf) { $result = $result.Replace("`n", "`r`n") }
        [System.IO.File]::WriteAllText($path, $result, [System.Text.Encoding]::UTF8)
    }

    return $replacements
}

Write-Host "Scanning for .cs files with catch-block violations..."

$files = Get-ChildItem -Path $root -Filter "*.cs" -Recurse |
    Where-Object { $_.FullName -notmatch '\\[Tt]ests?\\|\\[Tt]est[^\\]*\\|\.Tests\.' }

$total = ($files | Measure-Object).Count
Write-Host "Total .cs files to process: $total"
$processed = 0

foreach ($file in $files) {
    $processed++
    if ($processed % 100 -eq 0) {
        Write-Host "  Progress: $processed / $total  (fixed so far: $fixedFiles)"
    }

    # Quick pre-check — skip if no Success=false at all
    $quick = [System.IO.File]::ReadAllText($file.FullName)
    if ($quick -notmatch 'Success\s*=\s*false') {
        $skippedFiles++
        continue
    }
    if ($quick -notmatch 'catch\s*\(\s*(Exception|System\.Exception)\s+ex\s*\)') {
        $skippedFiles++
        continue
    }

    $count = Fix-File -path $file.FullName
    if ($count -gt 0) {
        Write-Host "  FIXED [$count replacements]: $($file.FullName)"
        $fixedFiles++
        $totalReplacements += $count
    } else {
        $skippedFiles++
    }
}

Write-Host ""
Write-Host "=== DONE ==="
Write-Host "Files modified : $fixedFiles"
Write-Host "Total catch blocks fixed: $totalReplacements"
Write-Host "Files skipped  : $skippedFiles"
