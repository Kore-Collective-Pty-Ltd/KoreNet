#!/usr/bin/env pwsh
# =============================================================================
# setup-akv-secrets.ps1
# Populates Azure Key Vault 'koreconfigsa' with all secrets required by KoreNet API.
# Run this ONCE per environment before the first deployment (or to rotate secrets).
#
# Prerequisites:
#   - az cli installed and logged in (`az login`)
#   - The operator's identity must have "Key Vault Secrets Officer" on koreconfigsa
#
# Usage:
#   .\Scripts\setup-akv-secrets.ps1
#   .\Scripts\setup-akv-secrets.ps1 -VaultName "koreconfigsa-uat"  # override vault
# =============================================================================

param(
    [string]$VaultName = "koreconfigsa",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Set-AkvSecret {
    param([string]$Name, [string]$Prompt, [string]$CurrentValue = "")

    if ($DryRun) {
        Write-Host "  [DRY-RUN] Would set secret: $Name" -ForegroundColor Cyan
        return
    }

    if ($CurrentValue) {
        $use = Read-Host "  $Prompt`n  (press Enter to keep existing value, or paste a new one)"
        $value = if ($use) { $use } else { $CurrentValue }
    }
    else {
        do { $value = Read-Host "  $Prompt" } while (-not $value)
    }

    az keyvault secret set `
        --vault-name $VaultName `
        --name $Name `
        --value $value `
        --output none

    Write-Host "  [OK] $Name" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== KoreNet API — AKV Secret Setup ===" -ForegroundColor Yellow
Write-Host "Vault: $VaultName"
if ($DryRun) { Write-Host "(Dry-run mode — no changes will be made)" -ForegroundColor Cyan }
Write-Host ""

# Verify vault exists and is accessible
Write-Host "Verifying vault access..." -ForegroundColor Gray
$vaultCheck = az keyvault show --name $VaultName --query "name" --output tsv 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Cannot access vault '$VaultName'. Ensure you are logged in (`az login`) and have Key Vault Secrets Officer."
    exit 1
}
Write-Host "Vault accessible: $vaultCheck" -ForegroundColor Green
Write-Host ""

# ---------------------------------------------------------------------------
# 1. Database
# ---------------------------------------------------------------------------
Write-Host "--- Database ---" -ForegroundColor Cyan
Set-AkvSecret `
    -Name "FabricDb-ConnectionString" `
    -Prompt "Azure SQL connection string`n  Format: Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;Authentication=Active Directory Default;Encrypt=True;TrustServerCertificate=False"

# ---------------------------------------------------------------------------
# 2. Azure Service Bus
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- Azure Service Bus ---" -ForegroundColor Cyan
Set-AkvSecret `
    -Name "ServiceBus-ConnectionString" `
    -Prompt "Service Bus connection string`n  Format: Endpoint=sb://<ns>.servicebus.windows.net/;SharedAccessKeyName=<policy>;SharedAccessKey=<key>"

# ---------------------------------------------------------------------------
# 3. Microsoft Graph (email sending)
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- Microsoft Graph ---" -ForegroundColor Cyan
Set-AkvSecret `
    -Name "MicrosoftGraph-TenantId" `
    -Prompt "Entra tenant ID (GUID)"
Set-AkvSecret `
    -Name "MicrosoftGraph-ClientId" `
    -Prompt "App registration client ID (GUID)"
Set-AkvSecret `
    -Name "MicrosoftGraph-ClientSecret" `
    -Prompt "App registration client secret value"

# ---------------------------------------------------------------------------
# 4. Application Insights
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- Application Insights ---" -ForegroundColor Cyan
Set-AkvSecret `
    -Name "ApplicationInsights-ConnectionString" `
    -Prompt "Application Insights connection string`n  Format: InstrumentationKey=<key>;IngestionEndpoint=https://..."

# ---------------------------------------------------------------------------
# 5. Redis
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- Azure Cache for Redis ---" -ForegroundColor Cyan
Set-AkvSecret `
    -Name "Redis-ConnectionString" `
    -Prompt "Redis connection string`n  Format: <host>.redis.cache.windows.net:6380,password=<key>,ssl=True,abortConnect=False"

# ---------------------------------------------------------------------------
# 6. JWT signing key
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- JWT ---" -ForegroundColor Cyan
Write-Host "  Tip: generate with: [Convert]::ToBase64String((1..64 | ForEach-Object { Get-Random -Maximum 256 }))"
Set-AkvSecret `
    -Name "JWT-API-KEY" `
    -Prompt "JWT signing key (base64-encoded, ≥ 32 bytes recommended)"

# ---------------------------------------------------------------------------
# 7. Encryption key
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- Encryption ---" -ForegroundColor Cyan
Write-Host "  Tip: generate with: [Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))"
Set-AkvSecret `
    -Name "Encryption-Key" `
    -Prompt "AES-256 encryption key (base64-encoded 32-byte key)"

# ---------------------------------------------------------------------------
# 8. Azure Blob Storage
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "--- Azure Blob Storage ---" -ForegroundColor Cyan
Set-AkvSecret `
    -Name "Azure-Blob-ConnectionString" `
    -Prompt "Blob Storage connection string (used for idempotency backups)`n  Format: DefaultEndpointsProtocol=https;AccountName=<acct>;AccountKey=<key>;EndpointSuffix=core.windows.net"

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "=== Done ===" -ForegroundColor Green
Write-Host "All secrets written to vault: $VaultName"
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Deploy SecretProviderClass:  kubectl apply -f k8s/korenet-api-secrets.yaml"
Write-Host "  2. Update tenantId placeholder in SecretProviderClass (#{AZURE_TENANT_ID}#)"
Write-Host "  3. Apply deployments:           kubectl apply -f k8s/korenet-api-deployment.yaml"
Write-Host ""
