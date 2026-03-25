# ═══════════════════════════════════════════════════════════════════════════
# ADD AZURE SERVICE BUS CONNECTION STRING TO KORECONFIGSA KEY VAULT
# Version 7.7.7 - Production Configuration
# ═══════════════════════════════════════════════════════════════════════════

# Azure Key Vault Details
$vaultName = "koreconfigsa"
$vaultUri = "https://koreconfigsa.vault.azure.net/"

# Service Bus Configuration
$secretName = "SERVICEBUS-CONNECTION-STRING"
$serviceBusNamespace = "korenet-prod"  # Update with your Service Bus namespace name

Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "Azure Service Bus Connection String Configuration" -ForegroundColor Cyan
Write-Host "Key Vault: $vaultName" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""

# Check if Azure CLI is installed
try {
    $azVersion = az version --output json | ConvertFrom-Json
    Write-Host "✓ Azure CLI version: $($azVersion.'azure-cli')" -ForegroundColor Green
} catch {
    Write-Host "✗ Azure CLI not found. Please install: https://aka.ms/InstallAzureCLIDirect" -ForegroundColor Red
    exit 1
}

# Check if logged in
$account = az account show 2>$null
if (-not $account) {
    Write-Host "✗ Not logged into Azure. Running 'az login'..." -ForegroundColor Yellow
    az login
}

$currentAccount = az account show | ConvertFrom-Json
Write-Host "✓ Logged in as: $($currentAccount.user.name)" -ForegroundColor Green
Write-Host "✓ Subscription: $($currentAccount.name) ($($currentAccount.id))" -ForegroundColor Green
Write-Host ""

# Option 1: Get connection string from existing Service Bus namespace
Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Yellow
Write-Host "Option 1: Retrieve from existing Service Bus namespace" -ForegroundColor Yellow
Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Yellow
Write-Host ""

$retrieveExisting = Read-Host "Do you want to retrieve from existing Service Bus namespace? (y/N)"
if ($retrieveExisting -eq 'y' -or $retrieveExisting -eq 'Y') {
    $namespace = Read-Host "Enter Service Bus namespace name (default: $serviceBusNamespace)"
    if ([string]::IsNullOrWhiteSpace($namespace)) {
        $namespace = $serviceBusNamespace
    }
    
    $resourceGroup = Read-Host "Enter resource group name (default: korenet-prod-rg)"
    if ([string]::IsNullOrWhiteSpace($resourceGroup)) {
        $resourceGroup = "korenet-prod-rg"
    }
    
    Write-Host "Retrieving Service Bus connection string..." -ForegroundColor Cyan
    
    try {
        # Get the primary connection string for RootManageSharedAccessKey
        $connectionString = az servicebus namespace authorization-rule keys list `
            --resource-group $resourceGroup `
            --namespace-name $namespace `
            --name RootManageSharedAccessKey `
            --query primaryConnectionString `
            --output tsv
        
        if ([string]::IsNullOrWhiteSpace($connectionString)) {
            Write-Host "✗ Failed to retrieve connection string" -ForegroundColor Red
            Write-Host "  Please verify the namespace name and resource group" -ForegroundColor Yellow
            exit 1
        }
        
        Write-Host "✓ Connection string retrieved successfully" -ForegroundColor Green
        Write-Host "  Namespace: $namespace" -ForegroundColor Gray
        Write-Host "  Endpoint: $($connectionString.Split(';')[0])" -ForegroundColor Gray
        
    } catch {
        Write-Host "✗ Error retrieving connection string: $($_.Exception.Message)" -ForegroundColor Red
        exit 1
    }
} else {
    # Option 2: Manual entry
    Write-Host ""
    Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Yellow
    Write-Host "Option 2: Manual entry" -ForegroundColor Yellow
    Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Enter the Service Bus connection string:" -ForegroundColor Cyan
    Write-Host "(Format: Endpoint=sb://namespace.servicebus.windows.net/;SharedAccessKeyName=...;SharedAccessKey=...)" -ForegroundColor Gray
    $connectionString = Read-Host 
    
    if ([string]::IsNullOrWhiteSpace($connectionString)) {
        Write-Host "✗ Connection string cannot be empty" -ForegroundColor Red
        exit 1
    }
    
    # Validate format
    if ($connectionString -notmatch "^Endpoint=sb://.*\.servicebus\.windows\.net/;.*SharedAccessKeyName=.*;SharedAccessKey=.*$") {
        Write-Host "✗ Invalid connection string format" -ForegroundColor Red
        Write-Host "  Expected format: Endpoint=sb://...;SharedAccessKeyName=...;SharedAccessKey=..." -ForegroundColor Yellow
        exit 1
    }
    
    Write-Host "✓ Connection string format validated" -ForegroundColor Green
}

Write-Host ""
Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Cyan
Write-Host "Storing in Azure Key Vault" -ForegroundColor Cyan
Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Cyan
Write-Host ""

# Store in Key Vault
try {
    Write-Host "Storing secret '$secretName' in Key Vault '$vaultName'..." -ForegroundColor Cyan
    
    $result = az keyvault secret set `
        --vault-name $vaultName `
        --name $secretName `
        --value $connectionString `
        --output json | ConvertFrom-Json
    
    if ($result) {
        Write-Host "✓ Secret stored successfully!" -ForegroundColor Green
        Write-Host "  Secret Name: $secretName" -ForegroundColor Gray
        Write-Host "  Version: $($result.id.Split('/')[-1])" -ForegroundColor Gray
        Write-Host "  Created: $($result.attributes.created)" -ForegroundColor Gray
    }
} catch {
    Write-Host "✗ Error storing secret: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
    Write-Host "Common issues:" -ForegroundColor Yellow
    Write-Host "  - Ensure you have 'Key Vault Secrets Officer' role on the Key Vault" -ForegroundColor Yellow
    Write-Host "  - Verify the Key Vault name is correct: $vaultName" -ForegroundColor Yellow
    Write-Host "  - Check if Key Vault firewall is blocking your IP address" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Cyan
Write-Host "Environment Variable Configuration" -ForegroundColor Cyan
Write-Host "────────────────────────────────────────────────────────────" -ForegroundColor Cyan
Write-Host ""
Write-Host "To use this secret in your application, reference it as:" -ForegroundColor White
Write-Host ""
Write-Host "  Environment Variable: SERVICEBUS_CONNECTION_STRING" -ForegroundColor Yellow
Write-Host '  Key Vault Reference:  @Microsoft.KeyVault(VaultName=koreconfigsa;SecretName=SERVICEBUS-CONNECTION-STRING)' -ForegroundColor Yellow
Write-Host ""
Write-Host "For appsettings.Production.json:" -ForegroundColor White
Write-Host '  "Messaging": {' -ForegroundColor Gray
Write-Host '    "ServiceBus": {' -ForegroundColor Gray
Write-Host '      "ConnectionString": "#{SERVICEBUS_CONNECTION_STRING}#"' -ForegroundColor Gray
Write-Host '    }' -ForegroundColor Gray
Write-Host '  }' -ForegroundColor Gray
Write-Host ""
Write-Host "For Azure App Service / Container Apps:" -ForegroundColor White
Write-Host "  Add application setting:" -ForegroundColor Gray
Write-Host "  Name:  SERVICEBUS_CONNECTION_STRING" -ForegroundColor Gray
Write-Host '  Value: @Microsoft.KeyVault(VaultName=koreconfigsa;SecretName=SERVICEBUS-CONNECTION-STRING)' -ForegroundColor Gray
Write-Host ""
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "Configuration Complete!" -ForegroundColor Green
Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor White
Write-Host "  1. Update application settings to reference the Key Vault secret" -ForegroundColor Gray
Write-Host "  2. Grant managed identity access to Key Vault if using MSI" -ForegroundColor Gray
Write-Host "  3. Restart application to load new configuration" -ForegroundColor Gray
Write-Host "  4. Verify Service Bus connectivity with health check endpoint" -ForegroundColor Gray
Write-Host ""

# Optional: Verify the secret was stored
$verify = Read-Host "Verify secret was stored correctly? (y/N)"
if ($verify -eq 'y' -or $verify -eq 'Y') {
    Write-Host ""
    Write-Host "Retrieving secret (masked)..." -ForegroundColor Cyan
    try {
        $storedSecret = az keyvault secret show `
            --vault-name $vaultName `
            --name $secretName `
            --query value `
            --output tsv
        
        if ($storedSecret) {
            # Mask the secret for display
            $endpoint = $storedSecret -replace "(Endpoint=sb://[^;]+).*", '$1;...'
            Write-Host "✓ Secret verified: $endpoint" -ForegroundColor Green
        }
    } catch {
        Write-Host "✗ Could not verify secret: $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "Done! Service Bus connection string is now stored in koreconfigsa." -ForegroundColor Green
