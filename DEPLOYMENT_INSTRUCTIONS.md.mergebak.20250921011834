# KoreNet Production Deployment Instructions

## Prerequisites

1. **Azure CLI**: Install and authenticate
   ```bash
   # Install Azure CLI (if not already installed)
   curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
   
   # Login to Azure
   az login
   ```

2. **Required Permissions**: Ensure your Azure account has:
   - Contributor role on the subscription
   - Ability to create App Services and DNS zones
   - Access to manage SSL certificates

## Quick Deployment

Run the automated deployment script:

```bash
chmod +x deploy-to-production.sh
./deploy-to-production.sh
```

## Manual Deployment Steps

If you prefer manual deployment:

### 1. Build the Application
```bash
dotnet publish KoreNet.API/KoreNet.API.csproj -c Release -o ./publish
```

### 2. Create Azure Resources
```bash
# Create resource group
<<<<<<< HEAD
az group create --name korenet --location "East US"

# Deploy infrastructure
az deployment group create \
    --resource-group korenet \
=======
az group create --name KoreNet-RG --location "East US"

# Deploy infrastructure
az deployment group create \
    --resource-group KoreNet-RG \
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    --template-file Infrastructure/bicep/app-service.bicep
```

### 3. Deploy Application
```bash
# Create deployment package
cd publish && zip -r ../korenet-api.zip . && cd ..

# Deploy to App Service
az webapp deployment source config-zip \
<<<<<<< HEAD
    --resource-group korenet \
=======
    --resource-group KoreNet-RG \
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    --name WebhooksAPI \
    --src korenet-api.zip
```

### 4. Configure Custom Domain
```bash
# Add custom domain
az webapp config hostname add \
<<<<<<< HEAD
    --resource-group korenet \
=======
    --resource-group KoreNet-RG \
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    --webapp-name WebhooksAPI \
    --hostname api.korenet.cloud

# Enable SSL
az webapp config ssl bind \
<<<<<<< HEAD
    --resource-group korenet \
=======
    --resource-group KoreNet-RG \
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
    --name WebhooksAPI \
    --certificate-thumbprint auto \
    --ssl-type SNI
```

## Verification

After deployment, verify the following endpoints:

1. **Health Check**: https://api.korenet.cloud/health
2. **Swagger UI**: https://api.korenet.cloud/swagger
3. **Sasfin Ledger Verification**: https://api.korenet.cloud/api/vault/verify-sasfin-ledger
4. **Standard Bank Ledger Verification**: https://api.korenet.cloud/api/vault/verify-standard-bank-ledger

## Audit Reports

The comprehensive audit reports are included in the deployment:

- **Sasfin Bank Audit Report**: `sasfin_bank_audit_report.json`
- **Standard Bank Audit Report**: `standard_bank_audit_report.json`

Both reports include:
- Cryptographic verification with SHA-256 and SHA-384 hashing
- SARB compliance status
- Transaction-level verification details
- Audit trail integrity verification

## Troubleshooting

### Common Issues

1. **Authentication Errors**: Ensure you're logged into Azure CLI
2. **Domain Configuration**: Verify DNS records point to Azure App Service
3. **SSL Certificate Issues**: Allow time for certificate provisioning (up to 30 minutes)

### Support Commands

```bash
# Check deployment status
<<<<<<< HEAD
az webapp show --resource-group korenet --name WebhooksAPI --query "state"

# View application logs
az webapp log tail --resource-group korenet --name WebhooksAPI

# Restart application
az webapp restart --resource-group korenet --name WebhooksAPI
=======
az webapp show --resource-group KoreNet-RG --name WebhooksAPI --query "state"

# View application logs
az webapp log tail --resource-group KoreNet-RG --name WebhooksAPI

# Restart application
az webapp restart --resource-group KoreNet-RG --name WebhooksAPI
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
```

## Security Notes

- All endpoints require proper authentication
- Audit reports contain sensitive banking information
- SSL/TLS encryption is enforced for all communications
- Azure Key Vault integration for secure credential management
