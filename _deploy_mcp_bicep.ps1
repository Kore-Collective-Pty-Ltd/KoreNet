#Requires -Version 5.1
# Deploys mcp-infra.bicep to korenetprod using a temp copy to avoid VS Code file locks.

Set-StrictMode -Off
$ErrorActionPreference = "Stop"

$tempDir = Join-Path $env:TEMP "korenet-bicep-deploy"
New-Item -ItemType Directory -Path $tempDir -Force | Out-Null

$srcDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Copy bicep source to temp
Copy-Item -Path (Join-Path $srcDir "infra\bicep\mcp-infra.bicep") -Destination (Join-Path $tempDir "mcp-infra.bicep") -Force
Copy-Item -Path (Join-Path $srcDir "infra\bicep\modules") -Destination (Join-Path $tempDir "modules") -Recurse -Force

Write-Host "Copied bicep to $tempDir" -ForegroundColor Cyan

# Build to ARM JSON
$armFile = Join-Path $tempDir "mcp-infra.json"
Write-Host "Compiling Bicep..." -ForegroundColor Cyan
az.cmd bicep build --file (Join-Path $tempDir "mcp-infra.bicep") --outfile $armFile
if ($LASTEXITCODE -ne 0) { throw "Bicep build failed" }

Write-Host "Deploying ARM template to korenetprod..." -ForegroundColor Cyan

# Build parameters as inline JSON (since we can't reference .bicepparam with ARM template)
$paramsJson = @{
  location               = @{ value = "eastus" }
  environment            = @{ value = "prod" }
  aksClusterName         = @{ value = "akskoreneet" }
  existingAksResourceGroup = @{ value = "korenetprod" }
  createAcr              = @{ value = $false }
  acrName                = @{ value = "korenetsacr" }
  serviceBusNamespaceName = @{ value = "sb-korenet-mcp" }
  serviceBusSku          = @{ value = "Standard" }
  enableKeyVault         = @{ value = $false }
  tags                   = @{ value = @{
    environment = "prod"
    project     = "korenet-mcp"
    managedBy   = "bicep"
    cluster     = "akskoreneet"
  }}
} | ConvertTo-Json -Depth 10

$paramsFile = Join-Path $tempDir "params.json"
$paramsJson | Set-Content -Path $paramsFile -Encoding UTF8

$deploymentName = "mcp-infra-prod-" + (Get-Date -Format "yyyyMMddHHmm")

az.cmd deployment group create `
  --resource-group korenetprod `
  --template-file $armFile `
  --parameters "@$paramsFile" `
  --name $deploymentName `
  --mode Incremental `
  -o json

if ($LASTEXITCODE -ne 0) { throw "Deployment failed" }

Write-Host "`nDeployment succeeded: $deploymentName" -ForegroundColor Green
