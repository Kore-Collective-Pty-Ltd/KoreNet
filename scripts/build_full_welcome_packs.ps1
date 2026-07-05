# Build full welcome packs by adding docs and original PFXs to existing welcome zips
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
# repo root is the parent of the scripts directory
$repoRoot = Split-Path -Parent $scriptDir
Set-Location $repoRoot

$dest = Join-Path $repoRoot 'deliverables\welcome_packs'
if (-not (Test-Path $dest)) { New-Item -Path $dest -ItemType Directory | Out-Null }

$tmp = Join-Path $repoRoot 'tmp_welcome_work'
if (Test-Path $tmp) { Remove-Item -Path $tmp -Recurse -Force }
New-Item -Path $tmp -ItemType Directory | Out-Null

$welcomeZips = Get-ChildItem -Path $repoRoot -Filter 'welcome_*.zip' -File
if ($welcomeZips.Count -eq 0) { Write-Host 'No welcome_*.zip files found in repo root.'; exit 0 }

foreach ($zip in $welcomeZips) {
    $clientName = ($zip.BaseName -replace '^welcome_','')
    $outdir = Join-Path $tmp $clientName
    New-Item -Path $outdir -ItemType Directory | Out-Null

    Expand-Archive -Path $zip.FullName -DestinationPath $outdir -Force

    # Add production credentials doc if present
    $prodCredDoc = Join-Path $repoRoot 'docs\PRODUCTION_API_CREDENTIALS.md'
    if (Test-Path $prodCredDoc) { Copy-Item -Path $prodCredDoc -Destination $outdir -Force }

    # Add kip resync folder if present
    $kipFolder = Join-Path $repoRoot 'kip_resync_all_payments'
    if (Test-Path $kipFolder) { Copy-Item -Path $kipFolder -Destination $outdir -Recurse -Force }

    # Copy matching original PFX files (non -K0re.pfx) that contain the client name
    $pfxCandidates = Get-ChildItem -Path $repoRoot -Filter '*.pfx' -File | Where-Object { $_.Name -notlike '*-K0re.pfx' }
    foreach ($p in $pfxCandidates) {
        if ($p.Name.ToLower().Contains($clientName.ToLower())) {
            Copy-Item -Path $p.FullName -Destination (Join-Path $outdir $p.Name) -Force
        }
    }

    # Ensure fidelity original pfx is included (common case)
    if ($clientName -eq 'fidelity') {
        $fidelitySrc = Join-Path $repoRoot 'fidelity-client-cert.pfx'
        if (Test-Path $fidelitySrc) { Copy-Item -Path $fidelitySrc -Destination (Join-Path $outdir 'fidelity-client-cert.pfx') -Force }
    }

    # Add password note file
    $pwdNote = @"
PFX password for K0re-protected certificates: K0re
Original PFX password (if present in repository): B0zzwell
If different, use the password supplied by operations.
"@
    Set-Content -Path (Join-Path $outdir 'PFX_PASSWORDS.txt') -Value $pwdNote

    # Create final ZIP
    $zipOut = Join-Path $dest ("welcome_${clientName}_full.zip")
    if (Test-Path $zipOut) { Remove-Item -Path $zipOut -Force }
    Compress-Archive -Path (Join-Path $outdir '*') -DestinationPath $zipOut -Force

    Write-Host "Created $zipOut"
}

# Cleanup
Remove-Item -Path $tmp -Recurse -Force
Write-Host "All full welcome packs created in: $dest"