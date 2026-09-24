# KoreNet.API Deployment Guide

## Overview
This guide provides instructions for deploying KoreNet.API to Azure App Service (WebhooksAPI) with custom domains hooks.korenet.cloud and api.korenet.cloud.

## Prerequisites
- Azure subscription with appropriate permissions
- Azure CLI or PowerShell installed
- .NET 9.0 SDK
- Domain ownership verification for korenet.cloud

## Deployment Options

### Option 1: Azure DevOps Pipeline
1. Import the `azure-pipelines.yml` file into your Azure DevOps project
2. Configure the following variables in your pipeline:
   - `JWT_SECRET_KEY`: JWT signing key
   - `FABRIC_DB_CONNECTION_STRING`: Database connection string
   - `PAYLOCKX_BASE_URL`: PayLockX API base URL
   - `PAYLOCKX_API_KEY`: PayLockX API key
3. Run the pipeline to deploy

### Option 2: Bicep Template
```bash
# Deploy using Azure CLI
az deployment group create \
  --resource-group korenet \
  --template-file Infrastructure/bicep/app-service.bicep \
  --parameters location="East US"
```

### Option 3: Terraform
```bash
# Initialize Terraform
cd Infrastructure/terraform
terraform init

# Plan deployment
terraform plan

# Apply deployment
terraform apply
```

### Option 4: Manual Deployment
```bash
# Build and publish the application
dotnet publish KoreNet.API/KoreNet.API.csproj -c Release -o ./publish

# Create deployment package
cd publish
zip -r ../korenet-api.zip .

# Deploy using Azure CLI
az webapp deployment source config-zip \
  --resource-group korenet \
  --name WebhooksAPI \
  --src korenet-api.zip
```

## Custom Domain Configuration

### DNS Configuration
Configure the following DNS records for your domain:

```
hooks.korenet.cloud    CNAME    webhooksapi.azurewebsites.net
api.korenet.cloud      CNAME    webhooksapi.azurewebsites.net
```

### SSL Certificate Setup
The deployment templates automatically configure managed SSL certificates for both custom domains.

## Environment Configuration

### App Settings
Configure the following application settings in Azure App Service:

| Setting | Value | Description |
|---------|-------|-------------|
| `ASPNETCORE_ENVIRONMENT` | Production | Environment name |
| `JWT__SecretKey` | [Secret] | JWT signing key |
| `JWT__Issuer` | korenet.cloud | JWT issuer |
| `JWT__Audience` | api.korenet.cloud | JWT audience |
| `ConnectionStrings__FabricDb` | [Connection String] | Database connection |
| `PayLockX__BaseUrl` | [URL] | PayLockX API URL |
| `PayLockX__ApiKey` | [Secret] | PayLockX API key |

### Connection Strings
Configure database connection strings in the Azure portal under Configuration > Connection strings.

## Health Checks
The application provides the following health check endpoints:

- `/health` - General health status
- `/health/ready` - Readiness probe
- `/health/live` - Liveness probe
- `/api/info` - Service information

## Monitoring
Application Insights is automatically configured for monitoring and telemetry.

## Security Features
- HTTPS enforcement
- Custom security headers
- Rate limiting
- JWT authentication
- Content compression
- Static content caching

## Troubleshooting

### Common Issues
1. **Custom domain not working**: Verify DNS configuration and SSL certificate status
2. **Application not starting**: Check application logs in Azure portal
3. **Database connection issues**: Verify connection string and firewall rules
4. **PayLockX integration issues**: Check API key and endpoint configuration

### Logs
Access application logs through:
- Azure portal > App Service > Log stream
- Application Insights > Logs
- Kudu console: `https://webhooksapi.scm.azurewebsites.net`

## Scaling
The App Service is configured with Premium v3 tier for production workloads. Scale out rules can be configured based on:
- CPU usage
- Memory usage
- Request count
- Response time

## Backup and Recovery
Configure automated backups in Azure App Service for:
- Application files
- Configuration settings
- Database backups (separate configuration required)

## Support
For deployment issues, contact the KoreNet development team or refer to the main README.md for additional documentation.
## Azure Key Vault & TLS Orchestrator

This tool validates and, if requested, remediates Azure Key Vault access and TLS secret bindings for KoreNet.

Location:
- Infrastructure/helm/scripts/akv-tls-orchestrator.ps1

Prerequisites:
- Azure CLI 2.40+ authenticated (service principal preferred)
- PowerShell 7.2+
- kubectl configured (for AKS in-cluster checks)
- OpenSSL installed on the operator host

Defaults (production-aligned):
- Key Vault: koreconfigsa
- Certificates: wildcardcloudcert (*.korenet.cloud), wildcardvipcert (*.korenet.vip)
- Namespace: korenet
- TLS secrets: korenet-api-tls, paylockx-monitor-tls

Examples:
- Diagnostics only (no changes), writes JSON report:
  pwsh ./Infrastructure/helm/scripts/akv-tls-orchestrator.ps1 -DryRun

- Create/update TLS secrets from Azure Key Vault PFX:
  pwsh ./Infrastructure/helm/scripts/akv-tls-orchestrator.ps1 -PFXPassword 'REDACTED' -AutoRemediate

- Include Terraform drift comparison:
  pwsh ./Infrastructure/helm/scripts/akv-tls-orchestrator.ps1 -TerraformMode -TFStatePath ./Infrastructure/terraform/terraform.tfstate

Notes:
- ACME/Let’s Encrypt is not used in production. The orchestrator binds Azure Key Vault wildcard certificates via Kubernetes secrets.
- Do not modify public nameservers. Network repairs focus on Private Endpoint and the privatelink.vaultcore.azure.net Private DNS zone.
- NSG helper rules use safe public IP detection and timestamped names and validate creation automatically.
