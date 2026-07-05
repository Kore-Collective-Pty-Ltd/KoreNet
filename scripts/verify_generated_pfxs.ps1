# Verify generated PFX files contain private keys and print Subject
$base = Join-Path $PSScriptRoot '..\deliverables\welcome_packs'
$pfxs = Get-ChildItem -Path $base -Recurse -Filter '*-client-cert-K0re.pfx' -File -ErrorAction SilentlyContinue
if (-not $pfxs) { Write-Host 'No PFXs found.'; exit 0 }

foreach ($f in $pfxs) {
    try {
        $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($f.FullName,'K0re',[System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable)
        Write-Host $f.FullName
        Write-Host "  Subject: $($cert.Subject)"
        Write-Host "  HasPrivateKey: $($cert.HasPrivateKey)"
    } catch {
        Write-Host "  ERROR loading $($f.FullName): $_"
    }
}
