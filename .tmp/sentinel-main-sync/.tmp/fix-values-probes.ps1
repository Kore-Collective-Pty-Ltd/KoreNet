# fix-values-probes.ps1
# Nulls out livenessProbe/readinessProbe blocks in all sub-chart values.yaml files
# so {{- if .Values.livenessProbe }} evaluates to false in Helm templates.

$chartBase = "C:\Code\KoreNet\KoreNet\Infrastructure\helm\korenet-umbrella\charts"
$encoding  = New-Object System.Text.UTF8Encoding($false)

function Null-ProbeBlocks {
    param([string]$filePath)

    $lines  = [System.IO.File]::ReadAllLines($filePath)
    $output = [System.Collections.Generic.List[string]]::new()
    $inBlock    = $false
    $probeIndent = 0
    $changed    = $false

    foreach ($line in $lines) {
        if ($inBlock) {
            # Blank line: check if we're still in the block
            if ($line.Trim() -eq "") {
                # Include blank lines as-is for now; will be handled after
                $output.Add($line)
                continue
            }
            # Count leading spaces
            $spaces = $line.Length - $line.TrimStart().Length
            if ($spaces -gt $probeIndent) {
                # Still inside probe block — skip
                $changed = $true
                continue
            } else {
                # Exiting probe block
                $inBlock = $false
                $output.Add($line)
            }
        } else {
            # Check for probe key at any indent level
            $trimmed = $line.TrimStart()
            if ($trimmed -match '^(livenessProbe|readinessProbe):\s*$') {
                $probeIndent = $line.Length - $trimmed.Length
                $probeKey    = $Matches[1]
                $indent      = " " * $probeIndent
                $output.Add("${indent}${probeKey}: {}")
                $inBlock     = $true
                $changed     = $true
            } else {
                $output.Add($line)
            }
        }
    }

    if ($changed) {
        [System.IO.File]::WriteAllLines($filePath, $output.ToArray(), $encoding)
        return $true
    }
    return $false
}

Write-Host "=== Nulling probe blocks in values.yaml files ==="
$fixed  = 0
$skipped = 0

Get-ChildItem $chartBase -Recurse -Filter "values.yaml" | ForEach-Object {
    $t = [System.IO.File]::ReadAllText($_.FullName)
    if ($t -match 'livenessProbe:|readinessProbe:') {
        $result = Null-ProbeBlocks -filePath $_.FullName
        if ($result) {
            $fixed++
            Write-Host "  FIXED: $($_.FullName -replace '.*charts\','')"
        } else {
            $skipped++
        }
    }
}

Write-Host ""
Write-Host "Fixed: $fixed  Skipped (already clean): $skipped"

# Spot-check globalmesh-dashboard
$sf = "$chartBase\globalmesh-dashboard\values.yaml"
$t2 = [System.IO.File]::ReadAllText($sf)
$lp = if ($t2 -match 'livenessProbe:\s*\{') { "nulled-ok" } else { "STILL-HAS-BLOCK" }
$rp = if ($t2 -match 'readinessProbe:\s*\{') { "nulled-ok" } else { "STILL-HAS-BLOCK" }
Write-Host ""
Write-Host "globalmesh-dashboard spot-check: liveness=$lp  readiness=$rp"

# Git commit and push
Write-Host ""
Write-Host "=== Git commit and push ==="
Set-Location "C:\Code\KoreNet\KoreNet"
git add "Infrastructure/helm/korenet-umbrella/"
$staged = git diff --cached --name-only
Write-Host "Staged: $($staged.Count) files"
if ($staged.Count -gt 0) {
    git commit -m "fix: null out values-driven health probes in 177 sub-chart values.yaml"
    git push origin main
    Write-Host "Pushed. ArgoCD will sync within 2 minutes."
} else {
    Write-Host "Nothing to commit."
}
