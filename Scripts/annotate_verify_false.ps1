Param(
    [string]$Root = "$(Get-Location)"
)

Write-Host "Searching for Python files with 'verify=False' under: $Root"

$pyFiles = Get-ChildItem -Path $Root -Recurse -Include *.py -File -ErrorAction SilentlyContinue
foreach ($file in $pyFiles) {
    $changed = $false
    $lines = Get-Content $file.FullName
    $out = New-Object System.Collections.Generic.List[string]
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($line -match "verify\s*=\s*False") {
            # Check previous non-empty line for our warning to avoid duplicates
            $prevIndex = $i - 1
            while ($prevIndex -ge 0 -and $lines[$prevIndex].Trim() -eq "") { $prevIndex-- }
            $already = $false
            if ($prevIndex -ge 0) {
                if ($lines[$prevIndex] -match "WARNING: TLS verification disabled") { $already = $true }
            }
            if (-not $already) {
                $out.Add("# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.")
                $changed = $true
            }
        }
        $out.Add($line)
    }
    if ($changed) {
        $backup = "$($file.FullName).bak"
        Copy-Item -Path $file.FullName -Destination $backup -Force
        $out | Set-Content -Path $file.FullName -Encoding UTF8
        Write-Host "Annotated $($file.FullName) (backup at $backup)"
    }
}

Write-Host "Annotation pass complete."
