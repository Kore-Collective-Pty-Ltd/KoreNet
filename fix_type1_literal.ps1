# Fix Type A: literal 8sp list items under envFrom → shift to 10sp
# Rule: inside "        envFrom:" block (8sp key):
#   - "        - " (8sp dash) → "          - " (10sp dash)
#   - "            " (12sp alpha content) → "              " (14sp content)
# Stops when a new 8sp keyword/template line is encountered.
# Handles both configMapRef and secretRef list items.

$cp = 'C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts'
$fixed = 0
$skipped = 0
$errors = @()

foreach ($f in Get-ChildItem -Path $cp -Recurse -Filter 'deployment.yaml') {
    try {
        $raw = [IO.File]::ReadAllText($f.FullName)

        # Quick pre-check: skip if no 8sp envFrom issue present
        if ($raw -notmatch '(?m)^        - (configMapRef|secretRef):') {
            $skipped++
            continue
        }

        $useCRLF = $raw -match '\r\n'
        $normalized = $raw -replace '\r\n', "`n"
        $lines = $normalized -split "`n"

        $newLines = [System.Collections.Generic.List[string]]::new($lines.Count)
        $inEnvFrom = $false
        $changed = $false

        for ($i = 0; $i -lt $lines.Count; $i++) {
            $line = $lines[$i]

            if ($inEnvFrom) {
                # 8sp dash (list item: configMapRef, secretRef, etc.) → 10sp
                if ($line -cmatch '^        - ') {
                    $newLines.Add('  ' + $line)
                    $changed = $true
                    continue
                }
                # 12sp alphabetic content (name: / optional:) → 14sp
                if ($line -cmatch '^            [a-zA-Z]') {
                    $newLines.Add('  ' + $line)
                    $changed = $true
                    continue
                }
                # Exit envFrom block on any 8sp non-list line or template tag
                if ($line -cmatch '^        [a-zA-Z#{]') {
                    $inEnvFrom = $false
                }
            }

            # Detect "        envFrom:" (exactly 8sp key, no suffix)
            if ($line -ceq '        envFrom:') {
                $inEnvFrom = $true
            }

            $newLines.Add($line)
        }

        if ($changed) {
            $result = $newLines -join "`n"
            if ($useCRLF) { $result = $result -replace '(?<!\r)\n', "`r`n" }
            [IO.File]::WriteAllText($f.FullName, $result)
            Write-Host "Fixed: $($f.Directory.Name)/$($f.Name)"
            $fixed++
        } else {
            $skipped++
        }

    } catch {
        $errors += "$($f.FullName): $_"
    }
}

Write-Host ""
Write-Host "Type A (literal 8sp envFrom items) fixed: $fixed | skipped: $skipped | errors: $($errors.Count)"
if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Host "ERROR: $_" } }
