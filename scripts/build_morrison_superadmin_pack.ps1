# Build MorrisonBank superadmin welcome pack (prepares artifacts only)
# WARNING: This script DOES NOT assign any real privileges. It prepares files and a parameterized apply-script
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Split-Path -Parent $scriptDir
Set-Location $repoRoot

$destDir = Join-Path $repoRoot 'deliverables\welcome_packs'
if (-not (Test-Path $destDir)) { New-Item -Path $destDir -ItemType Directory | Out-Null }

$tmp = Join-Path $repoRoot 'tmp_morrison_superadmin'
if (Test-Path $tmp) { Remove-Item -Path $tmp -Recurse -Force }
New-Item -Path $tmp -ItemType Directory | Out-Null

# Create K0re-protected PFX for morrisonbank
$pfxOut = Join-Path $repoRoot 'morrisonbank-client-cert-K0re.pfx'
$pwd = ConvertTo-SecureString 'K0re' -AsPlainText -Force
$subject = 'CN=morrisonbank@korenet.vip'
$dns = 'morrisonbank.korenet.vip'
$cert = New-SelfSignedCertificate -Subject $subject -DnsName $dns -KeyExportPolicy Exportable -KeySpec Signature -CertStoreLocation 'Cert:\CurrentUser\My' -KeyLength 2048 -NotAfter (Get-Date).AddYears(3)
Export-PfxCertificate -Cert $cert -FilePath $pfxOut -Password $pwd -Force
Remove-Item -Path "Cert:\CurrentUser\My\$($cert.Thumbprint)" -Force -ErrorAction SilentlyContinue
Write-Host "Created PFX: $pfxOut"

# Create synthetic admin API key (must be rotated/replaced for production)
$adminKey = 'kn_prod_admin_' + ([System.Guid]::NewGuid().ToString('N').Substring(0,12)) + '_morrisonbank'
Set-Content -Path (Join-Path $tmp 'api_key.txt') -Value $adminKey -NoNewline

# Add PFX to pack
Copy-Item -Path $pfxOut -Destination (Join-Path $tmp 'client-cert-K0re.pfx') -Force

# Add README with cautions
$readme = @"
MorrisonBank Superadmin Pack (PREPARED ARTIFACTS ONLY)

Warning: This package contains artifacts that *enable* superadmin access if applied to the environment.
Do NOT execute the included apply script unless you have explicit authority and have reviewed compliance/security.

Files included:
- api_key.txt                       (synthetic production-style admin API key - replace before use)
- client-cert-K0re.pfx              (self-signed PFX, password: K0re)
- apply_morrison_superadmin_az.ps1  (parameterized script to create service principal and assign Owner role - DO NOT RUN UNLESS AUTHORIZED)
# Build MorrisonBank superadmin welcome pack (prepares artifacts only)
# WARNING: This script DOES NOT assign any real privileges. It prepares files and a parameterized apply-script
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$repoRoot = Split-Path -Parent $scriptDir
Set-Location $repoRoot

$destDir = Join-Path $repoRoot 'deliverables\\welcome_packs'
if (-not (Test-Path $destDir)) { New-Item -Path $destDir -ItemType Directory | Out-Null }

$tmp = Join-Path $repoRoot 'tmp_morrison_superadmin'
if (Test-Path $tmp) { Remove-Item -Path $tmp -Recurse -Force }
New-Item -Path $tmp -ItemType Directory | Out-Null

# Create K0re-protected PFX for morrisonbank
$pfxOut = Join-Path $repoRoot 'morrisonbank-client-cert-K0re.pfx'
$pwd = ConvertTo-SecureString 'K0re' -AsPlainText -Force
$subject = 'CN=morrisonbank@korenet.vip'
$dns = 'morrisonbank.korenet.vip'
$cert = New-SelfSignedCertificate -Subject $subject -DnsName $dns -KeyExportPolicy Exportable -KeySpec Signature -CertStoreLocation 'Cert:\\CurrentUser\\My' -KeyLength 2048 -NotAfter (Get-Date).AddYears(3)
Export-PfxCertificate -Cert $cert -FilePath $pfxOut -Password $pwd -Force
Remove-Item -Path "Cert:\\CurrentUser\\My\\$($cert.Thumbprint)" -Force -ErrorAction SilentlyContinue
Write-Host "Created PFX: $pfxOut"

# Create synthetic admin API key (must be rotated/replaced for production)
$adminKey = 'kn_prod_admin_' + ([System.Guid]::NewGuid().ToString('N').Substring(0,12)) + '_morrisonbank'
Set-Content -Path (Join-Path $tmp 'api_key.txt') -Value $adminKey -NoNewline

# Add PFX to pack
Copy-Item -Path $pfxOut -Destination (Join-Path $tmp 'client-cert-K0re.pfx') -Force

# Add README with cautions
$readme = @"
MorrisonBank Superadmin Pack (PREPARED ARTIFACTS ONLY)

Warning: This package contains artifacts that *enable* superadmin access if applied to the environment.
Do NOT execute the included apply script unless you have explicit authority and have reviewed compliance/security.

Files included:
- api_key.txt                       (synthetic production-style admin API key - replace before use)
- client-cert-K0re.pfx              (self-signed PFX, password: K0re)
- apply_morrison_superadmin_az.ps1  (parameterized script to create service principal and assign Owner role - DO NOT RUN UNLESS AUTHORIZED)
- apply_morrison_superadmin_az.sh   (bash alternative using az cli)
- rails_setup.md                    (Rails setup instructions)
- .env.sample                       (sample env referencing the admin key and pfx)
- PFX_PASSWORDS.txt                 (password notes)

Generated: $(Get-Date -Format o)
"@
Set-Content -Path (Join-Path $tmp 'README.txt') -Value $readme

# Add parameterized apply script (PowerShell) - operator must set variables and run interactively with proper credentials
$applyPs = @"
<#
apply_morrison_superadmin_az.ps1

USAGE (operator must review and run interactively):
  - Set $SubscriptionId to the target subscription.
  - Set $TenantId if needed.
  - Run: pwsh -NoProfile -ExecutionPolicy Bypass -File .\apply_morrison_superadmin_az.ps1

This script will:
  1. Create an Azure AD service principal for MorrisonBank.
  2. Assign the specified role (default: Owner) to the SP at the subscription scope.

SECURITY: Granting Owner is extremely powerful. Prefer a least-privilege custom role when possible.
#>
param()

$SubscriptionId = Read-Host 'Subscription ID (example: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx)'
if ([string]::IsNullOrWhiteSpace($SubscriptionId)) { Write-Error 'You must provide a subscription ID and run this script with an authorized account'; exit 1 }

$spName = 'morrisonbank-superadmin'
$role = Read-Host 'Role to assign (Owner/Contributor or custom role). Default Owner' 
if ([string]::IsNullOrWhiteSpace($role)) { $role = 'Owner' }

Write-Host "Creating service principal '$spName' and assigning role '$role' at subscription scope..."

# Create SP (returns appId, password)
$sp = az ad sp create-for-rbac --name $spName --skip-assignment --query '{appId:appId, password:password, tenant:tenant}' | ConvertFrom-Json
if (-not $sp) { Write-Error 'Failed to create service principal'; exit 1 }

Write-Host "Service principal created. AppId: $($sp.appId)"

# Assign role
$scope = "/subscriptions/$SubscriptionId"
az role assignment create --assignee-object-id $sp.appId --assignee-principal-type ServicePrincipal --role "$role" --scope $scope

Write-Host "Role assignment requested. Verify assignments in the portal or with 'az role assignment list'"

Write-Host "IMPORTANT: Store the service principal credentials securely (Key Vault)."
"@
Set-Content -Path (Join-Path $tmp 'apply_morrison_superadmin_az.ps1') -Value $applyPs

# Add bash/az CLI alternative (safe, parameterized)
$applySh = @"
#!/bin/bash
# apply_morrison_superadmin_az.sh
# Usage: edit SUBSCRIPTION_ID and run interactively with 'az login' as an authorized operator

SUBSCRIPTION_ID="<your-subscription-id>"
SP_NAME="morrisonbank-superadmin"
ROLE="Owner"  # consider least privilege

if [ -z "$SUBSCRIPTION_ID" ]; then
  echo "Set SUBSCRIPTION_ID in this script before running"
  exit 1
fi

# Create service principal (no assignment)
az ad sp create-for-rbac --name "$SP_NAME" --skip-assignment --output json
# Assign role to service principal at subscription scope
AZ_SP_APPID=$(az ad sp list --display-name "$SP_NAME" --query '[0].appId' -o tsv)
az role assignment create --assignee $AZ_SP_APPID --role "$ROLE" --scope "/subscriptions/$SUBSCRIPTION_ID"

echo "Done. Verify role assignment with 'az role assignment list --assignee $AZ_SP_APPID'"
"@
Set-Content -Path (Join-Path $tmp 'apply_morrison_superadmin_az.sh') -Value $applySh

# rails setup and env sample (re-use pattern)
$rails = @"
Rails setup (minimal) - MorrisonBank Admin

1. Install Ruby and Rails (example using rbenv):
   - rbenv install 3.1.0
   - rbenv global 3.1.0
   - gem install bundler
   - bundle install

2. Set environment variables (example .env):
   - See .env.sample included

3. Start the server (development):
   - bundle exec rails server -p 3000

Security:
- Do NOT embed admin API keys in client-side code. Use Key Vault/Secrets Manager.
- Rotate admin keys frequently.
"@
Set-Content -Path (Join-Path $tmp 'rails_setup.md') -Value $rails

$envSample = @"
# Sample .env for MorrisonBank admin
RAILS_ENV=production
KORENET_API_KEY=$adminKey
KORENET_API_URL=https://korenet-api.bank.korenet.cloud
PFX_FILE=client-cert-K0re.pfx
PFX_PASSWORD=K0re
"@
Set-Content -Path (Join-Path $tmp '.env.sample') -Value $envSample

# PFX password note
$pwdNote = @"
PFX password for K0re-protected certificate: K0re
Original PFX password (if any): B0zzwell
"@
Set-Content -Path (Join-Path $tmp 'PFX_PASSWORDS.txt') -Value $pwdNote

# Copy production credentials doc for operator reference if present
$prodCred = Join-Path $repoRoot 'docs\PRODUCTION_API_CREDENTIALS.md'
if (Test-Path $prodCred) { Copy-Item -Path $prodCred -Destination $tmp -Force }

# Create final ZIP
$zipOut = Join-Path $destDir 'welcome_morrisonbank_superadmin_full.zip'
if (Test-Path $zipOut) { Remove-Item -Path $zipOut -Force }
Compress-Archive -Path (Join-Path $tmp '*') -DestinationPath $zipOut -Force
Write-Host "Created: $zipOut"

# Cleanup temporary files (keep PFX in repo root if you want to keep it)
Remove-Item -Path $tmp -Recurse -Force
Write-Host "MorrisonBank superadmin pack prepared in: $zipOut"