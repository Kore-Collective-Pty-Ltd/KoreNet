# Fix Type B: nindent 8 -> nindent 10 inside envFrom template blocks
# Pattern matched: "        envFrom:\n        {{- toYaml . | nindent 8 }}"
# Only replaces nindent 8 when immediately following envFrom:

$cp = 'C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts'
$fixed = 0
$skipped = 0
$errors = @()

foreach ($f in Get-ChildItem -Path $cp -Recurse -Filter 'deployment.yaml') {
    try {
        $original = [IO.File]::ReadAllText($f.FullName)

        # Match: 8sp envFrom: followed on next line by 8sp {{- toYaml . | nindent 8 }}
        if ($original -match '(?m)^        envFrom:\r?\n        \{\{- toYaml \. \| nindent 8 \}\}') {
            $updated = $original -replace '((?m)^        envFrom:\r?\n        \{\{- toYaml \. \| nindent )8( \}\})', '${1}10${2}'
            [IO.File]::WriteAllText($f.FullName, $updated)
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
Write-Host "Type B (nindent 8->10) fixed: $fixed | skipped: $skipped | errors: $($errors.Count)"
if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Host "ERROR: $_" } }
