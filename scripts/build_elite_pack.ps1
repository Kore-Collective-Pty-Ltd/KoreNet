<#
Build a full welcome pack for client "elite".
Creates a self-signed PFX protected with password 'K0re', adds sample API key, rails setup notes, .env sample, and zips into deliverables/welcome_packs/welcome_elite_full.zip

Usage:
  pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\build_elite_pack.ps1

This script is idempotent and safe to run locally. It does not contact external services.
#>

$ErrorActionPreference = 'Stop'

$client = 'elite'
$pfxPassword = 'K0re'
$workDir = Join-Path $PSScriptRoot "..\deliverables\welcome_packs\${client}_pack"
$zipOut = Join-Path $PSScriptRoot "..\deliverables\welcome_packs\welcome_${client}_full.zip"
$tempCertName = "CN=${client}.local"
$pfxName = "${client}-client-cert-K0re.pfx"
$pfxPath = Join-Path (Resolve-Path "$PSScriptRoot\..\") $pfxName

# ensure directories
if (Test-Path $workDir) { Remove-Item -Recurse -Force $workDir }
New-Item -ItemType Directory -Path $workDir | Out-Null

# create self-signed cert and export PFX
Write-Host "Creating self-signed certificate for $client..."
$cert = New-SelfSignedCertificate -DnsName "${client}.local" -CertStoreLocation "Cert:\CurrentUser\My" -NotAfter (Get-Date).AddYears(5)
$secure = ConvertTo-SecureString -String $pfxPassword -Force -AsPlainText
$pfxExportPath = Join-Path $workDir $pfxName

try {
    Export-PfxCertificate -Cert $cert -FilePath $pfxExportPath -Password $secure -Force | Out-Null
    Write-Host "Exported PFX to $pfxExportPath"
} catch {
    Write-Warning ("Failed to export PFX to {0}: {1}" -f $pfxExportPath, $_)
}

# create sample files
$clientDir = $workDir
Set-Location -Path $clientDir

# API key (placeholder)
Set-Content -Path (Join-Path $clientDir 'api_key.txt') -Value 'ELITE-PROD-API-KEY-REPLACE-ME' -Encoding UTF8

# rails setup
$rails = @"
Rails setup (minimal)

1. Install Ruby, Bundler and Node/Yarn as required by the app.
2. Copy `.env.sp` to `.env` and replace with real values.
3. Run `bundle install` then `bin/rails db:setup`.
4. Use `rails credentials:edit` for sensitive secrets.
"@
Set-Content -Path (Join-Path $clientDir 'rails_setup.md') -Value $rails -Encoding UTF8

# env sample
Set-Content -Path (Join-Path $clientDir '.env.sample') -Value @"
AZURE_CLIENT_ID=<replace>
AZURE_CLIENT_SECRET=<replace>
AZURE_SUBSCRIPTION_ID=<replace>
AZURE_TENANT_ID=<replace>
APP_ENV=production
"@ -Encoding UTF8

# README
$readme = @"
Welcome Elite

This package contains:
- `$pfxName` (protected with password 'K0re')
- api_key.txt (placeholder API key)
- rails_setup.md
- .env.sample

Security: Replace placeholder keys and rotate credentials after onboarding. Do not commit secrets.
"@
Set-Content -Path (Join-Path $clientDir 'README.txt') -Value $readme -Encoding UTF8

# package into zip
if (Test-Path $zipOut) { Remove-Item -Force $zipOut }
Write-Host "Creating zip: $zipOut"
Compress-Archive -Path (Join-Path $clientDir '*') -DestinationPath $zipOut -Force

Write-Host "Pack created: $zipOut"

# cleanup: remove certificate from store
try {
    $thumb = $cert.Thumbprint
    $store = New-Object System.Security.Cryptography.X509Certificates.X509Store('My','CurrentUser')
    $store.Open('ReadWrite')
    $c = $store.Certificates | Where-Object { $_.Thumbprint -eq $thumb }
    if ($c) { $store.Remove($c) }
    $store.Close()
} catch {
    Write-Warning "Unable to remove certificate from store: $_"
}

Write-Host 'Done.' -ForegroundColor Green
