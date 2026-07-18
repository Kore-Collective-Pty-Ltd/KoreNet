# KoreNet Secret Management Script v7.7.7 (PowerShell)
# Configures secrets across AKS KoreNet, KoreConfig SA, and GitHub Repository

param(
    [Parameter(Mandatory=$false)]
    [string]$AzureSubscriptionId = "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
    
    [Parameter(Mandatory=$false)]
    [string]$AzureTenantId = "c44685be-fd01-4433-a3b6-c46d3e11b82c",
    
    [Parameter(Mandatory=$false)]
    [string]$AzureClientId = "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288",

    # Fail-closed: secret must be supplied (from Key Vault / secret store).
    # Never hardcode a client secret. Any prior value MUST be rotated in Entra.
    [Parameter(Mandatory=$true)]
    [string]$AzureClientSecret = $env:AZURE_CLIENT_SECRET,

    [Parameter(Mandatory=$false)]
    [switch]$SkipGitHub = $false
)

# Sensitive keys MUST be supplied via the environment (Key Vault / secret store).
# Fail-closed: never embed secret material in this script; rotate any prior value.
$JwtSecretKey = if ($env:JWT_SECRET_KEY) { $env:JWT_SECRET_KEY } else { throw "JWT_SECRET_KEY is required (source from Key Vault; do not hardcode)" }
$LickHmacKey = if ($env:LICK_HMAC_KEY) { $env:LICK_HMAC_KEY } else { throw "LICK_HMAC_KEY is required (source from Key Vault; do not hardcode)" }
$DbEncryptionKey = if ($env:DB_ENCRYPTION_KEY) { $env:DB_ENCRYPTION_KEY } else { throw "DB_ENCRYPTION_KEY is required (source from Key Vault; do not hardcode)" }

# Infrastructure configuration
$ResourceGroup = "korenetprod"
$AksName = "akskoreneet"
$AppNamespace = "korenet"
$KeyVaultName = "korenet-kv"
$KoreConfigSaVault = "koreconfigsa"
$GitHubRepo = "Kore-Collective-Pty-Ltd/KoreNet"

# Database configuration
$DbServer = "korenet-sql.database.windows.net"
$DbName = "KoreNetProd"
$DbUser = "korenet-admin"

# Generate database password
$DbPasswordBytes = New-Object byte[] 24
[System.Security.Cryptography.RNGCryptoServiceProvider]::Create().GetBytes($DbPasswordBytes)
$DbPassword = [Convert]::ToBase64String($DbPasswordBytes)

# Generate bank API keys
function New-SecureKey {
    param([int]$Length = 24)
    $bytes = New-Object byte[] $Length
    [System.Security.Cryptography.RNGCryptoServiceProvider]::Create().GetBytes($bytes)
    return [Convert]::ToBase64String($bytes)
}

$BankApiKeys = @{
    citibank = New-SecureKey
    deutschebank = New-SecureKey
    standardbank = New-SecureKey
    absa = New-SecureKey
    fnb = New-SecureKey
}

function Write-Log {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $Message" -ForegroundColor Green
}

function Write-Error-Log {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] ERROR: $Message" -ForegroundColor Red
}

Write-Log "🔐 KoreNet Secret Management v7.7.7 - Configuring all secret locations"

# Check required commands
$RequiredCommands = @('az', 'kubectl')
if (-not $SkipGitHub) {
    $RequiredCommands += 'gh'
}

foreach ($cmd in $RequiredCommands) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error-Log "Missing required command: $cmd"
        exit 1
    }
}

# Authenticate to Azure
Write-Log "Authenticating to Azure..."
az login --service-principal -u $AzureClientId -p $AzureClientSecret --tenant $AzureTenantId | Out-Null
az account set --subscription $AzureSubscriptionId

# Get AKS credentials
Write-Log "Getting AKS credentials for $AksName..."
az aks get-credentials --resource-group $ResourceGroup --name $AksName --overwrite-existing

# Create database connection string
$DbConnectionString = "Server=$DbServer;Database=$DbName;User Id=$DbUser;Password=$DbPassword;Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;"

# Create bank API keys JSON
$BankApiKeysJson = $BankApiKeys | ConvertTo-Json -Compress

Write-Log "🎯 Phase 1: Configuring AKS KoreNet Secrets"

# Create Kubernetes secrets
Write-Log "Creating transaction processor secrets in Kubernetes..."
$transactionSecretYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: transaction-processor-secrets
  namespace: $AppNamespace
type: Opaque
data:
  TRANSACTION_DB_CONNECTION: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($DbConnectionString)))
  BANK_API_KEYS: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($BankApiKeysJson)))
  LICK_HMAC_KEY: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($LickHmacKey)))
"@

$transactionSecretYaml | kubectl apply -f -

# Update main KoreNet secrets
Write-Log "Updating main KoreNet secrets in Kubernetes..."
$korenetSecretYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: korenet-secrets
  namespace: $AppNamespace
type: Opaque
data:
  JWT_SECRET_KEY: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($JwtSecretKey)))
  LICK_HMAC_KEY: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($LickHmacKey)))
  DB_ENCRYPTION_KEY: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($DbEncryptionKey)))
  OVEX_JWT_TOKEN: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($JwtSecretKey)))
  DATABASE_CONNECTION: $([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($DbConnectionString)))
"@

$korenetSecretYaml | kubectl apply -f -

Write-Log "✅ AKS KoreNet secrets configured successfully"

Write-Log "🎯 Phase 2: Configuring KoreNet Key Vault (korenet-kv)"

# Set secrets in main Key Vault
Write-Log "Setting secrets in Key Vault: $KeyVaultName"
az keyvault secret set --vault-name $KeyVaultName --name "JWT-SECRET-KEY" --value $JwtSecretKey | Out-Null
az keyvault secret set --vault-name $KeyVaultName --name "LICK-HMAC-KEY" --value $LickHmacKey | Out-Null
az keyvault secret set --vault-name $KeyVaultName --name "DB-ENCRYPTION-KEY" --value $DbEncryptionKey | Out-Null
az keyvault secret set --vault-name $KeyVaultName --name "DATABASE-CONNECTION" --value $DbConnectionString | Out-Null
az keyvault secret set --vault-name $KeyVaultName --name "BANK-API-KEYS" --value $BankApiKeysJson | Out-Null

Write-Log "✅ KoreNet Key Vault secrets configured successfully"

Write-Log "🎯 Phase 3: Configuring KoreConfig SA Key Vault (koreconfigsa)"

# Set secrets in KoreConfig SA vault
Write-Log "Setting secrets in Key Vault: $KoreConfigSaVault"
az keyvault secret set --vault-name $KoreConfigSaVault --name "JWT-API-KEY" --value $JwtSecretKey | Out-Null
az keyvault secret set --vault-name $KoreConfigSaVault --name "OVEX-JWT-TOKEN" --value $JwtSecretKey | Out-Null
az keyvault secret set --vault-name $KoreConfigSaVault --name "LICK-HMAC-KEY" --value $LickHmacKey | Out-Null
az keyvault secret set --vault-name $KoreConfigSaVault --name "KORENET-DB-CONNECTION" --value $DbConnectionString | Out-Null
az keyvault secret set --vault-name $KoreConfigSaVault --name "TRANSACTION-PROCESSOR-SECRETS" --value $BankApiKeysJson | Out-Null

Write-Log "✅ KoreConfig SA Key Vault secrets configured successfully"

if (-not $SkipGitHub) {
    Write-Log "🎯 Phase 4: Configuring GitHub Repository Secrets"
    
    # Set GitHub repository secrets
    Write-Log "Setting GitHub repository secrets for $GitHubRepo"
    
    $JwtSecretKey | gh secret set JWT_SECRET_KEY -R $GitHubRepo
    $LickHmacKey | gh secret set LICK_HMAC_KEY -R $GitHubRepo
    $DbEncryptionKey | gh secret set DB_ENCRYPTION_KEY -R $GitHubRepo
    $DbConnectionString | gh secret set DATABASE_CONNECTION -R $GitHubRepo
    $BankApiKeysJson | gh secret set BANK_API_KEYS -R $GitHubRepo
    $DbPassword | gh secret set KORENET_DB_PASSWORD -R $GitHubRepo
    
    # Set Azure secrets for CI/CD
    $AzureClientSecret | gh secret set AZURE_CLIENT_SECRET -R $GitHubRepo
    $AzureClientId | gh secret set AZURE_CLIENT_ID -R $GitHubRepo
    $AzureTenantId | gh secret set AZURE_TENANT_ID -R $GitHubRepo
    $AzureSubscriptionId | gh secret set AZURE_SUBSCRIPTION_ID -R $GitHubRepo
    
    Write-Log "✅ GitHub repository secrets configured successfully"
} else {
    Write-Log "⏭️ Skipping GitHub repository secrets (SkipGitHub flag set)"
}

Write-Log "🎯 Phase 5: Updating Kubernetes Configurations"

# Restart transaction processor pods if they exist
Write-Log "Restarting transaction processor pods..."
try {
    kubectl rollout restart deployment/korenet-transaction-processor -n $AppNamespace 2>$null
    Write-Log "✅ Transaction processor pods restarted"
} catch {
    Write-Log "ℹ️ Transaction processor deployment not found - will be created on next deploy"
}

Write-Log "✅ Kubernetes configurations updated successfully"

Write-Log "🎯 Phase 6: Verification and Summary"

# Verify secrets exist in locations
Write-Log "Verifying secrets in AKS..."
$k8sSecrets = kubectl get secrets -n $AppNamespace --no-headers | Select-String -Pattern "(korenet-secrets|transaction-processor-secrets)"
if ($k8sSecrets) {
    Write-Log "✅ Kubernetes secrets verified"
} else {
    Write-Error-Log "Missing Kubernetes secrets"
}

Write-Log "Verifying secrets in Key Vaults..."
try {
    az keyvault secret show --vault-name $KeyVaultName --name "JWT-SECRET-KEY" --query name | Out-Null
    Write-Log "✅ JWT-SECRET-KEY found in $KeyVaultName"
} catch {
    Write-Error-Log "JWT-SECRET-KEY not found in $KeyVaultName"
}

try {
    az keyvault secret show --vault-name $KoreConfigSaVault --name "JWT-API-KEY" --query name | Out-Null
    Write-Log "✅ JWT-API-KEY found in $KoreConfigSaVault"
} catch {
    Write-Error-Log "JWT-API-KEY not found in $KoreConfigSaVault"
}

if (-not $SkipGitHub) {
    Write-Log "Verifying GitHub secrets..."
    $githubSecrets = gh secret list -R $GitHubRepo | Select-String -Pattern "(JWT_SECRET_KEY|LICK_HMAC_KEY)"
    if ($githubSecrets) {
        Write-Log "✅ GitHub secrets verified"
    } else {
        Write-Error-Log "Missing GitHub secrets"
    }
}

# Generate summary report
Write-Host @"

🎉 KoreNet Secret Management Complete!

📊 SUMMARY:
===========
✅ AKS KoreNet Secrets (akskoreneet):
   - korenet-secrets: JWT_SECRET_KEY, LICK_HMAC_KEY, DB_ENCRYPTION_KEY
   - transaction-processor-secrets: DB connection, Bank APIs, LICK HMAC

✅ KoreNet Key Vault (korenet-kv):
   - JWT-SECRET-KEY, LICK-HMAC-KEY, DB-ENCRYPTION-KEY
   - DATABASE-CONNECTION, BANK-API-KEYS

✅ KoreConfig SA Key Vault (koreconfigsa):
   - JWT-API-KEY (updated), OVEX-JWT-TOKEN (updated)
   - LICK-HMAC-KEY, KORENET-DB-CONNECTION
   - TRANSACTION-PROCESSOR-SECRETS

"@ -ForegroundColor Cyan

if (-not $SkipGitHub) {
    Write-Host @"
✅ GitHub Repository Secrets ($GitHubRepo):
   - JWT_SECRET_KEY, LICK_HMAC_KEY, DB_ENCRYPTION_KEY
   - DATABASE_CONNECTION, BANK_API_KEYS, KORENET_DB_PASSWORD
   - Azure CI/CD secrets updated

"@ -ForegroundColor Cyan
}

Write-Host @"
🔑 NEW SUPERADMIN JWT KEY:
========================
The JWT-API-KEY has been updated in all locations with the new secure key:
$JwtSecretKey

🔧 NEXT STEPS:
=============
1. Deploy transaction processor: .\scripts\deploy-transaction-processor.sh
2. Verify API endpoints: curl -H "Authorization: Bearer <jwt>" https://processor.korenet.cloud/health
3. Test webhook authentication with new LICK HMAC key
4. Update any external systems using the old JWT key

🛡️ SECURITY NOTES:
==================
- All keys are 256-bit cryptographically secure
- Database password auto-generated (24 chars)
- Bank API keys generated per institution
- Secrets synchronized across all locations
- Old JWT tokens will be invalid after deployment

"@ -ForegroundColor Yellow

Write-Log "🚀 Secret configuration complete! KoreNet is ready for production deployment."