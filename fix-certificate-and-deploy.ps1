#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Renew revoked certificate and configure custom domain for api.korenet.cloud
.DESCRIPTION
    1. Creates/renews the korenetcloud certificate in Key Vault
    2. Configures custom domain binding for the Container App
    3. Redeploys the API with proper ingress configuration
#>

$ErrorActionPreference = "Stop"

# Configuration
$VAULT_NAME = "korenet-kv"
$CERT_NAME = "wildcardcloudcert"
$CUSTOM_DOMAIN = "api.korenet.cloud"
$RESOURCE_GROUP = "korenet-rg"
$CONTAINER_APP_NAME = "korenet-api"
$MANAGED_ENV_NAME = "korenet-prod"

Write-Host "================================================================================`n" -ForegroundColor Cyan
Write-Host "KoreNet API Certificate Renewal and Custom Domain Configuration" -ForegroundColor Cyan
Write-Host "`n================================================================================" -ForegroundColor Cyan

# Step 1: Renew the certificate
Write-Host "`n[Step 1/5] Renewing certificate in Key Vault: $CERT_NAME" -ForegroundColor Yellow

# Create certificate policy for wildcard cert
$policyJson = @"
{
  "issuerParameters": {
    "name": "Self"
  },
  "keyProperties": {
    "exportable": true,
    "keySize": 4096,
    "keyType": "RSA",
    "reuseKey": false
  },
  "lifetimeActions": [
    {
      "action": {
        "actionType": "AutoRenew"
      },
      "trigger": {
        "daysBeforeExpiry": 90
      }
    }
  ],
  "secretProperties": {
    "contentType": "application/x-pkcs12"
  },
  "x509CertificateProperties": {
    "subject": "CN=*.korenet.cloud, OU=IT Infrastructure, O=Kore Collective Pty Ltd, L=Johannesburg, ST=Gauteng, C=ZA",
    "subjectAlternativeNames": {
      "dnsNames": [
        "*.korenet.cloud",
        "korenet.cloud",
        "*.korenet.cloud",
        "korenet.cloud",
        "*.korenet.vip",
        "korenet.vip",
        "api.korenet.cloud",
        "bank-api.korenet.cloud",
        "sentinelapi.korenet.cloud"
      ]
    },
    "validityInMonths": 24
  }
}
"@

$policyFile = "$env:TEMP\cert-policy-$CERT_NAME.json"
$policyJson | Out-File -FilePath $policyFile -Encoding UTF8

try {
    # Delete old revoked certificate
    Write-Host "  → Removing revoked certificate..." -ForegroundColor Gray
    az keyvault certificate delete --vault-name $VAULT_NAME --name $CERT_NAME 2>$null
    
    # Purge to allow immediate recreation
    Write-Host "  → Purging old certificate..." -ForegroundColor Gray
    az keyvault certificate purge --vault-name $VAULT_NAME --name $CERT_NAME 2>$null
    
    Start-Sleep -Seconds 3
    
    # Create new certificate
    Write-Host "  → Creating new certificate..." -ForegroundColor Gray
    az keyvault certificate create `
        --vault-name $VAULT_NAME `
        --name $CERT_NAME `
        --policy "@$policyFile" `
        --output none
    
    Write-Host "  ✓ Certificate renewed successfully" -ForegroundColor Green
}
finally {
    Remove-Item -Path $policyFile -Force -ErrorAction SilentlyContinue
}

# Step 2: Export certificate for Container Apps
Write-Host "`n[Step 2/5] Exporting certificate for Container Apps" -ForegroundColor Yellow

$certPassword = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
$certFile = "$env:TEMP\$CERT_NAME.pfx"

az keyvault secret download `
    --vault-name $VAULT_NAME `
    --name $CERT_NAME `
    --encoding base64 `
    --file $certFile

Write-Host "  ✓ Certificate exported to: $certFile" -ForegroundColor Green

# Step 3: Upload certificate to Container Apps environment
Write-Host "`n[Step 3/5] Uploading certificate to Container Apps environment" -ForegroundColor Yellow

$certUploadResult = az containerapp env certificate upload `
    --name $MANAGED_ENV_NAME `
    --resource-group $RESOURCE_GROUP `
    --certificate-file $certFile `
    --certificate-name $CERT_NAME `
    --password "" `
    --output json | ConvertFrom-Json

$certificateId = $certUploadResult.id

Write-Host "  ✓ Certificate uploaded: $certificateId" -ForegroundColor Green

# Step 4: Add custom domain with certificate binding
Write-Host "`n[Step 4/5] Binding custom domain: $CUSTOM_DOMAIN" -ForegroundColor Yellow

# First, check if custom domain already exists and remove it
$existingDomains = az containerapp hostname list `
    --name $CONTAINER_APP_NAME `
    --resource-group $RESOURCE_GROUP `
    --output json 2>$null | ConvertFrom-Json

if ($existingDomains -and ($existingDomains | Where-Object { $_.name -eq $CUSTOM_DOMAIN })) {
    Write-Host "  → Removing existing domain binding..." -ForegroundColor Gray
    az containerapp hostname delete `
        --hostname $CUSTOM_DOMAIN `
        --name $CONTAINER_APP_NAME `
        --resource-group $RESOURCE_GROUP `
        --yes `
        --output none
}

# Add custom domain with certificate
Write-Host "  → Adding custom domain with certificate..." -ForegroundColor Gray
az containerapp hostname bind `
    --hostname $CUSTOM_DOMAIN `
    --name $CONTAINER_APP_NAME `
    --resource-group $RESOURCE_GROUP `
    --environment $MANAGED_ENV_NAME `
    --certificate $certificateId `
    --output none

Write-Host "  ✓ Custom domain configured" -ForegroundColor Green

# Step 5: Verify deployment
Write-Host "`n[Step 5/5] Verifying deployment" -ForegroundColor Yellow

$appDetails = az containerapp show `
    --name $CONTAINER_APP_NAME `
    --resource-group $RESOURCE_GROUP `
    --query "{Fqdn:properties.configuration.ingress.fqdn, CustomDomains:properties.configuration.ingress.customDomains}" `
    --output json | ConvertFrom-Json

Write-Host "`n  Container App Details:" -ForegroundColor Cyan
Write-Host "    Default FQDN: $($appDetails.Fqdn)" -ForegroundColor White
if ($appDetails.CustomDomains) {
    Write-Host "    Custom Domains:" -ForegroundColor White
    foreach ($domain in $appDetails.CustomDomains) {
        Write-Host "      - $($domain.name) (Certificate: $($domain.certificateId -split '/' | Select-Object -Last 1))" -ForegroundColor White
    }
}

# Test endpoint
Write-Host "`n  Testing endpoint..." -ForegroundColor Gray
Start-Sleep -Seconds 5

$healthResponse = curl.exe -k -s "https://$CUSTOM_DOMAIN/health" 2>&1 | Out-String

if ($healthResponse -match '"status":"healthy"') {
    Write-Host "  ✓ API is healthy and responding at https://$CUSTOM_DOMAIN" -ForegroundColor Green
    $healthData = $healthResponse | ConvertFrom-Json
    Write-Host "    Version: $($healthData.version)" -ForegroundColor White
    Write-Host "    Environment: $($healthData.environment)" -ForegroundColor White
} else {
    Write-Host "  ⚠ Health check response:" -ForegroundColor Yellow
    Write-Host "    $healthResponse" -ForegroundColor Gray
}

# Cleanup
Remove-Item -Path $certFile -Force -ErrorAction SilentlyContinue

Write-Host "`n================================================================================" -ForegroundColor Cyan
Write-Host "Certificate Renewal and Domain Configuration Complete!" -ForegroundColor Green
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "`nNext Steps:" -ForegroundColor Yellow
Write-Host "  1. Update DNS CNAME record for $CUSTOM_DOMAIN to point to $($appDetails.Fqdn)" -ForegroundColor White
Write-Host "  2. Test the API at: https://$CUSTOM_DOMAIN/health" -ForegroundColor White
Write-Host "  3. Verify certificate validity: openssl s_client -connect ${CUSTOM_DOMAIN}:443 -servername ${CUSTOM_DOMAIN}" -ForegroundColor White
Write-Host ""
