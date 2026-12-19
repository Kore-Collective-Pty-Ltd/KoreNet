<<<<<<< origin/main
#!/usr/bin/env pwsh

<#
.SYNOPSIS
Deploy KoreNet Production Blockchain Infrastructure to Azure

.DESCRIPTION
This script deploys the complete KoreNet blockchain infrastructure to Azure using Bicep templates.
It provisions AKS, PostgreSQL, Redis, Key Vault, Container Registry, and all supporting services.

.PARAMETER ResourceGroup
Name of the Azure Resource Group to deploy to

.PARAMETER Location
Azure region for deployment (default: East US 2)

.PARAMETER SubscriptionId
Azure subscription ID (optional, uses current subscription)

.EXAMPLE
.\deploy-blockchain-production.ps1 -ResourceGroup "rg-korenet-prod" -Location "East US 2"
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroup,
    
    [Parameter(Mandatory = $false)]
    [string]$Location = "East US 2",
    
    [Parameter(Mandatory = $false)]
    [string]$SubscriptionId
)

# Script configuration
$ErrorActionPreference = "Stop"
$WarningPreference = "Continue"

# Colors for output
function Write-Success { param([string]$Message) Write-Host "✅ $Message" -ForegroundColor Green }
function Write-Info { param([string]$Message) Write-Host "ℹ️  $Message" -ForegroundColor Cyan }
function Write-Warning { param([string]$Message) Write-Host "⚠️  $Message" -ForegroundColor Yellow }
function Write-Error { param([string]$Message) Write-Host "❌ $Message" -ForegroundColor Red }

Write-Info "🚀 Starting KoreNet Production Blockchain Infrastructure Deployment"
Write-Info "=================================================="

# Set subscription if provided
if ($SubscriptionId) {
    Write-Info "Setting Azure subscription to: $SubscriptionId"
    az account set --subscription $SubscriptionId
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to set subscription"
        exit 1
    }
}

# Verify Azure CLI login
Write-Info "Verifying Azure CLI authentication..."
$currentAccount = az account show --query "{name:name, id:id}" --output json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) {
    Write-Error "Azure CLI not authenticated. Please run 'az login'"
    exit 1
}
Write-Success "Authenticated as: $($currentAccount.name) (Subscription: $($currentAccount.id))"

# Check if resource group exists
Write-Info "Checking resource group: $ResourceGroup"
$rgExists = az group exists --name $ResourceGroup --output tsv
if ($rgExists -eq "false") {
    Write-Info "Creating resource group: $ResourceGroup in $Location"
    az group create --name $ResourceGroup --location $Location
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create resource group"
        exit 1
    }
    Write-Success "Resource group created successfully"
} else {
    Write-Success "Resource group already exists"
}

# Generate secure passwords
Write-Info "Generating secure passwords..."
$postgresPassword = -join ((33..126) | Get-Random -Count 16 | ForEach-Object { [char]$_ })
$kubernetesSpSecret = -join ((33..126) | Get-Random -Count 24 | ForEach-Object { [char]$_ })

Write-Success "Passwords generated successfully"

# Validate Bicep template
Write-Info "Validating Bicep template..."
$bicepPath = ".\infra\blockchain-production.bicep"
if (-not (Test-Path $bicepPath)) {
    Write-Error "Bicep template not found at: $bicepPath"
    exit 1
}

az deployment group validate `
    --resource-group $ResourceGroup `
    --template-file $bicepPath `
    --parameters environmentName="production" `
    --parameters location="$Location" `
    --parameters postgreSQLAdminPassword="$postgresPassword" `
    --parameters kubernetesServicePrincipalSecret="$kubernetesSpSecret"

if ($LASTEXITCODE -ne 0) {
    Write-Error "Bicep template validation failed"
    exit 1
}
Write-Success "Bicep template validation passed"

# Preview deployment
Write-Info "Previewing deployment changes..."
az deployment group what-if `
    --resource-group $ResourceGroup `
    --template-file $bicepPath `
    --parameters environmentName="production" `
    --parameters location="$Location" `
    --parameters postgreSQLAdminPassword="$postgresPassword" `
    --parameters kubernetesServicePrincipalSecret="$kubernetesSpSecret"

if ($LASTEXITCODE -ne 0) {
    Write-Error "Deployment preview failed"
    exit 1
}

# Confirm deployment
Write-Warning "This will deploy production blockchain infrastructure to Azure"
$confirmation = Read-Host "Do you want to continue? (y/N)"
if ($confirmation -ne "y" -and $confirmation -ne "Y") {
    Write-Info "Deployment cancelled by user"
    exit 0
}

# Deploy infrastructure
Write-Info "🚀 Deploying blockchain infrastructure..."
Write-Info "This may take 15-20 minutes for full deployment..."

$deploymentName = "korenet-blockchain-$(Get-Date -Format 'yyyyMMdd-HHmmss')"

az deployment group create `
    --resource-group $ResourceGroup `
    --name $deploymentName `
    --template-file $bicepPath `
    --parameters environmentName="production" `
    --parameters location="$Location" `
    --parameters postgreSQLAdminPassword="$postgresPassword" `
    --parameters kubernetesServicePrincipalSecret="$kubernetesSpSecret" `
    --verbose

if ($LASTEXITCODE -ne 0) {
    Write-Error "Infrastructure deployment failed"
    exit 1
}

Write-Success "Infrastructure deployment completed successfully!"

# Get deployment outputs
Write-Info "Retrieving deployment outputs..."
$outputs = az deployment group show `
    --resource-group $ResourceGroup `
    --name $deploymentName `
    --query "properties.outputs" `
    --output json | ConvertFrom-Json

# Display results
Write-Success "🎉 KoreNet Production Blockchain Infrastructure Deployed!"
Write-Info "=============================================="
Write-Info "Resource Group: $ResourceGroup"
Write-Info "Location: $Location"
Write-Info "Deployment Name: $deploymentName"
Write-Info ""
Write-Info "📊 Deployed Resources:"
Write-Info "  🏗️  AKS Cluster: $($outputs.AKS_CLUSTER_NAME.value)"
Write-Info "  🐘 PostgreSQL Server: $($outputs.DATABASE_SERVER_NAME.value)"
Write-Info "  🗃️  Redis Cache: $($outputs.REDIS_CACHE_NAME.value)"
Write-Info "  🔐 Key Vault: $($outputs.KEY_VAULT_NAME.value)"
Write-Info "  📦 Container Registry: $($outputs.AZURE_CONTAINER_REGISTRY_ENDPOINT.value)"
Write-Info "  💾 Bitcoin Storage: $($outputs.BITCOIN_STORAGE_NAME.value)"
Write-Info "  📈 Application Insights: Connected"
Write-Info "  📊 Log Analytics: Connected"
Write-Info ""
Write-Info "🔑 Next Steps:"
Write-Info "  1. Configure kubectl for AKS access:"
Write-Info "     az aks get-credentials --resource-group $ResourceGroup --name $($outputs.AKS_CLUSTER_NAME.value)"
Write-Info ""
Write-Info "  2. Deploy blockchain smart contracts:"
Write-Info "     cd KoreNet.Blockchain && npm run deploy:mainnet"
Write-Info ""
Write-Info "  3. Deploy Kubernetes applications:"
Write-Info "     kubectl apply -f .github/KoreNet/manifests/"
Write-Info ""
Write-Info "  4. Monitor deployment:"
Write-Info "     kubectl get pods -A"
Write-Info ""

# Save deployment information
$deploymentInfo = @{
    ResourceGroup = $ResourceGroup
    Location = $Location
    DeploymentName = $deploymentName
    DeploymentTime = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    Outputs = $outputs
    Credentials = @{
        PostgreSQLPassword = $postgresPassword
        KubernetesSecret = $kubernetesSpSecret
    }
} | ConvertTo-Json -Depth 10

$deploymentInfoPath = ".azure/deployment-info-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
$deploymentInfo | Out-File -FilePath $deploymentInfoPath -Encoding UTF8

Write-Info "💾 Deployment information saved to: $deploymentInfoPath"
Write-Info "⚠️  Keep this file secure - it contains sensitive credentials"

=======
#!/usr/bin/env pwsh

<#
.SYNOPSIS
Deploy KoreNet Production Blockchain Infrastructure to Azure

.DESCRIPTION
This script deploys the complete KoreNet blockchain infrastructure to Azure using Bicep templates.
It provisions AKS, PostgreSQL, Redis, Key Vault, Container Registry, and all supporting services.

.PARAMETER ResourceGroup
Name of the Azure Resource Group to deploy to

.PARAMETER Location
Azure region for deployment (default: East US 2)

.PARAMETER SubscriptionId
Azure subscription ID (optional, uses current subscription)

.EXAMPLE
.\deploy-blockchain-production.ps1 -ResourceGroup "rg-korenet-prod" -Location "East US 2"
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroup,
    
    [Parameter(Mandatory = $false)]
    [string]$Location = "East US 2",
    
    [Parameter(Mandatory = $false)]
    [string]$SubscriptionId
)

# Script configuration
$ErrorActionPreference = "Stop"
$WarningPreference = "Continue"

# Colors for output
function Write-Success { param([string]$Message) Write-Host "✅ $Message" -ForegroundColor Green }
function Write-Info { param([string]$Message) Write-Host "ℹ️  $Message" -ForegroundColor Cyan }
function Write-Warning { param([string]$Message) Write-Host "⚠️  $Message" -ForegroundColor Yellow }
function Write-Error { param([string]$Message) Write-Host "❌ $Message" -ForegroundColor Red }

Write-Info "🚀 Starting KoreNet Production Blockchain Infrastructure Deployment"
Write-Info "=================================================="

# Set subscription if provided
if ($SubscriptionId) {
    Write-Info "Setting Azure subscription to: $SubscriptionId"
    az account set --subscription $SubscriptionId
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to set subscription"
        exit 1
    }
}

# Verify Azure CLI login
Write-Info "Verifying Azure CLI authentication..."
$currentAccount = az account show --query "{name:name, id:id}" --output json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) {
    Write-Error "Azure CLI not authenticated. Please run 'az login'"
    exit 1
}
Write-Success "Authenticated as: $($currentAccount.name) (Subscription: $($currentAccount.id))"

# Check if resource group exists
Write-Info "Checking resource group: $ResourceGroup"
$rgExists = az group exists --name $ResourceGroup --output tsv
if ($rgExists -eq "false") {
    Write-Info "Creating resource group: $ResourceGroup in $Location"
    az group create --name $ResourceGroup --location $Location
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create resource group"
        exit 1
    }
    Write-Success "Resource group created successfully"
} else {
    Write-Success "Resource group already exists"
}

# Generate secure passwords
Write-Info "Generating secure passwords..."
$postgresPassword = -join ((33..126) | Get-Random -Count 16 | ForEach-Object { [char]$_ })
$kubernetesSpSecret = -join ((33..126) | Get-Random -Count 24 | ForEach-Object { [char]$_ })

Write-Success "Passwords generated successfully"

# Validate Bicep template
Write-Info "Validating Bicep template..."
$bicepPath = ".\infra\blockchain-production.bicep"
if (-not (Test-Path $bicepPath)) {
    Write-Error "Bicep template not found at: $bicepPath"
    exit 1
}

az deployment group validate `
    --resource-group $ResourceGroup `
    --template-file $bicepPath `
    --parameters environmentName="production" `
    --parameters location="$Location" `
    --parameters postgreSQLAdminPassword="$postgresPassword" `
    --parameters kubernetesServicePrincipalSecret="$kubernetesSpSecret"

if ($LASTEXITCODE -ne 0) {
    Write-Error "Bicep template validation failed"
    exit 1
}
Write-Success "Bicep template validation passed"

# Preview deployment
Write-Info "Previewing deployment changes..."
az deployment group what-if `
    --resource-group $ResourceGroup `
    --template-file $bicepPath `
    --parameters environmentName="production" `
    --parameters location="$Location" `
    --parameters postgreSQLAdminPassword="$postgresPassword" `
    --parameters kubernetesServicePrincipalSecret="$kubernetesSpSecret"

if ($LASTEXITCODE -ne 0) {
    Write-Error "Deployment preview failed"
    exit 1
}

# Confirm deployment
Write-Warning "This will deploy production blockchain infrastructure to Azure"
$confirmation = Read-Host "Do you want to continue? (y/N)"
if ($confirmation -ne "y" -and $confirmation -ne "Y") {
    Write-Info "Deployment cancelled by user"
    exit 0
}

# Deploy infrastructure
Write-Info "🚀 Deploying blockchain infrastructure..."
Write-Info "This may take 15-20 minutes for full deployment..."

$deploymentName = "korenet-blockchain-$(Get-Date -Format 'yyyyMMdd-HHmmss')"

az deployment group create `
    --resource-group $ResourceGroup `
    --name $deploymentName `
    --template-file $bicepPath `
    --parameters environmentName="production" `
    --parameters location="$Location" `
    --parameters postgreSQLAdminPassword="$postgresPassword" `
    --parameters kubernetesServicePrincipalSecret="$kubernetesSpSecret" `
    --verbose

if ($LASTEXITCODE -ne 0) {
    Write-Error "Infrastructure deployment failed"
    exit 1
}

Write-Success "Infrastructure deployment completed successfully!"

# Get deployment outputs
Write-Info "Retrieving deployment outputs..."
$outputs = az deployment group show `
    --resource-group $ResourceGroup `
    --name $deploymentName `
    --query "properties.outputs" `
    --output json | ConvertFrom-Json

# Display results
Write-Success "🎉 KoreNet Production Blockchain Infrastructure Deployed!"
Write-Info "=============================================="
Write-Info "Resource Group: $ResourceGroup"
Write-Info "Location: $Location"
Write-Info "Deployment Name: $deploymentName"
Write-Info ""
Write-Info "📊 Deployed Resources:"
Write-Info "  🏗️  AKS Cluster: $($outputs.AKS_CLUSTER_NAME.value)"
Write-Info "  🐘 PostgreSQL Server: $($outputs.DATABASE_SERVER_NAME.value)"
Write-Info "  🗃️  Redis Cache: $($outputs.REDIS_CACHE_NAME.value)"
Write-Info "  🔐 Key Vault: $($outputs.KEY_VAULT_NAME.value)"
Write-Info "  📦 Container Registry: $($outputs.AZURE_CONTAINER_REGISTRY_ENDPOINT.value)"
Write-Info "  💾 Bitcoin Storage: $($outputs.BITCOIN_STORAGE_NAME.value)"
Write-Info "  📈 Application Insights: Connected"
Write-Info "  📊 Log Analytics: Connected"
Write-Info ""
Write-Info "🔑 Next Steps:"
Write-Info "  1. Configure kubectl for AKS access:"
Write-Info "     az aks get-credentials --resource-group $ResourceGroup --name $($outputs.AKS_CLUSTER_NAME.value)"
Write-Info ""
Write-Info "  2. Deploy blockchain smart contracts:"
Write-Info "     cd KoreNet.Blockchain && npm run deploy:mainnet"
Write-Info ""
Write-Info "  3. Deploy Kubernetes applications:"
Write-Info "     kubectl apply -f .github/KoreNet/manifests/"
Write-Info ""
Write-Info "  4. Monitor deployment:"
Write-Info "     kubectl get pods -A"
Write-Info ""

# Save deployment information
$deploymentInfo = @{
    ResourceGroup = $ResourceGroup
    Location = $Location
    DeploymentName = $deploymentName
    DeploymentTime = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    Outputs = $outputs
    Credentials = @{
        PostgreSQLPassword = $postgresPassword
        KubernetesSecret = $kubernetesSpSecret
    }
} | ConvertTo-Json -Depth 10

$deploymentInfoPath = ".azure/deployment-info-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
$deploymentInfo | Out-File -FilePath $deploymentInfoPath -Encoding UTF8

Write-Info "💾 Deployment information saved to: $deploymentInfoPath"
Write-Info "⚠️  Keep this file secure - it contains sensitive credentials"

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
Write-Success "🚀 KoreNet Production Blockchain Infrastructure Ready!"