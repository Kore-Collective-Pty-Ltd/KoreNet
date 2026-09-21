$ErrorActionPreference = 'Stop'
$pwd = ConvertTo-SecureString 'K0re' -AsPlainText -Force
$subject = 'CN=gustavo@korenet.vip'
$dns = 'gustavo.korenet.vip'
$cert = New-SelfSignedCertificate -Subject $subject -DnsName $dns -KeyExportPolicy Exportable -KeySpec Signature -CertStoreLocation 'Cert:\CurrentUser\My' -KeyLength 2048 -NotAfter (Get-Date).AddYears(2)
$outPath = Join-Path (Get-Location) 'gustavo-client-cert-K0re.pfx'
Export-PfxCertificate -Cert $cert -FilePath $outPath -Password $pwd -Force
# Remove from store to avoid leaving cert behind
try { Remove-Item -Path "Cert:\CurrentUser\My\$($cert.Thumbprint)" -Force -ErrorAction SilentlyContinue } catch {}
Write-Host "Created $outPath"
