# Regenerate all welcome_<client>_full.zip archives by zipping each *_prod and *_pack folder.
# It temporarily injects the top-level README.md (if present) into each folder so the README is included in the zip, then removes the temp file.

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$base = Join-Path $repoRoot 'deliverables\welcome_packs'
$globalReadme = Join-Path $base 'README.md'

$dirs = Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '(_prod$|_pack$)' }
if (-not $dirs) { Write-Host "No client folders found in $base"; exit 0 }

foreach ($d in $dirs) {
    $client = ($d.Name -replace '(_prod$|_pack$)','')
    Write-Host "Processing folder: $($d.FullName) -> welcome_${client}_full.zip"
    $zipPath = Join-Path $base ("welcome_${client}_full.zip")

    # If global README exists, copy it into the client folder as WELCOME_README.md temporarily
    $tempReadme = $null
    if (Test-Path $globalReadme) {
        $tempReadme = Join-Path $d.FullName 'WELCOME_README.md'
        Copy-Item -Path $globalReadme -Destination $tempReadme -Force
    }

    # Create the zip (overwrite if exists)
    if (Test-Path $zipPath) { Remove-Item -Path $zipPath -Force -ErrorAction SilentlyContinue }
    Compress-Archive -Path (Join-Path $d.FullName '*') -DestinationPath $zipPath -Force
    Write-Host "  Created $zipPath"

    # Cleanup temp readme
    if ($tempReadme -and (Test-Path $tempReadme)) { Remove-Item -Path $tempReadme -Force }
}

Write-Host 'All welcome zips regenerated.' -ForegroundColor Green
