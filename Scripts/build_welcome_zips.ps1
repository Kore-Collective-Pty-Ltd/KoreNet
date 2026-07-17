$base = Join-Path $PSScriptRoot '..\deliverables\welcome_packs'
$clients = @('absa_prod','capitec_prod','fnb_prod','elite_prod')
foreach ($c in $clients) {
    $src = Join-Path $base $c
    if (Test-Path $src) {
        $zip = Join-Path $base ("welcome_{0}_full.zip" -f ($c -replace '_prod$',''))
        if (Test-Path $zip) { Write-Host "$zip already exists, skipping." } else {
            Write-Host "Creating $zip from $src"
            Compress-Archive -Path (Join-Path $src '*') -DestinationPath $zip -Force
            Write-Host "  Created $zip"
        }
    } else { Write-Host "Source $src not found, skipping." }
}
