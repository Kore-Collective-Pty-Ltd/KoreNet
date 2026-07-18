# Embed MANIFEST.csv and MANIFEST_QA.txt into every welcome_*.zip under deliverables/welcome_packs
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$base = Join-Path $repoRoot 'deliverables\welcome_packs'
$manifest = Join-Path $base 'MANIFEST.csv'
$qa = Join-Path $base 'MANIFEST_QA.txt'
$report = Join-Path $base 'EMBED_REPORT.txt'

if (-not (Test-Path $manifest)) { Write-Error "Missing $manifest"; exit 1 }
if (-not (Test-Path $qa)) { Write-Error "Missing $qa"; exit 1 }

$zips = Get-ChildItem -Path $base -Filter 'welcome_*.zip' -File -ErrorAction SilentlyContinue
if (-not $zips) { Write-Host "No welcome_*.zip files found in $base"; exit 0 }

$results = @()

foreach ($z in $zips) {
    $zipName = $z.Name
    Write-Host "Processing $zipName"
    $temp1 = Join-Path ([System.IO.Path]::GetTempPath()) ("embed_{0}_{1}" -f ($zipName -replace '[^a-zA-Z0-9]','_'), (Get-Random))
    $temp2 = Join-Path ([System.IO.Path]::GetTempPath()) ("embed_verify_{0}_{1}" -f ($zipName -replace '[^a-zA-Z0-9]','_'), (Get-Random))
    New-Item -ItemType Directory -Path $temp1 | Out-Null

    try {
        Expand-Archive -Path $z.FullName -DestinationPath $temp1 -Force
        Copy-Item -Path $manifest -Destination (Join-Path $temp1 'MANIFEST.csv') -Force
        Copy-Item -Path $qa -Destination (Join-Path $temp1 'MANIFEST_QA.txt') -Force

        # Recreate zip (overwrite)
        if (Test-Path $z.FullName) { Remove-Item -Path $z.FullName -Force }
        Compress-Archive -Path (Join-Path $temp1 '*') -DestinationPath $z.FullName -Force

        # Verify by extracting new zip to temp2 and checking files
        New-Item -ItemType Directory -Path $temp2 | Out-Null
        Expand-Archive -Path $z.FullName -DestinationPath $temp2 -Force
        $hasManifest = Test-Path (Join-Path $temp2 'MANIFEST.csv')
        $hasQA = Test-Path (Join-Path $temp2 'MANIFEST_QA.txt')
        $status = if ($hasManifest -and $hasQA) { 'OK' } else { 'MISSING' }
        $results += [pscustomobject]@{ Zip = $zipName; Status = $status; HasManifest = $hasManifest; HasQA = $hasQA }
    } catch {
        $results += [pscustomobject]@{ Zip = $zipName; Status = 'ERROR'; Error = $_.ToString() }
    } finally {
        # cleanup temps
        if (Test-Path $temp1) { Remove-Item -Path $temp1 -Recurse -Force -ErrorAction SilentlyContinue }
        if (Test-Path $temp2) { Remove-Item -Path $temp2 -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

# Write report
$lines = @()
$lines += "Embed report generated: $(Get-Date -Format u)"
foreach ($r in $results) {
    if ($r.Status -eq 'OK') { $lines += ("{0}: {1}" -f $r.Zip, 'OK') }
    elseif ($r.Status -eq 'MISSING') { $lines += ("{0}: MISSING MANIFEST or QA (Manifest={1}, QA={2})" -f $r.Zip, $r.HasManifest, $r.HasQA) }
    else { $lines += ("{0}: ERROR - {1}" -f $r.Zip, $r.Error) }
}

$lines | Out-File -FilePath $report -Encoding UTF8
Write-Host "Embed completed; report written to: $report" -ForegroundColor Green
