# Provision treasury-events topic on korenet-bond-servicebus (Phase 9 platform wiring).
# Idempotent: creates topic only when missing. Does not echo secrets.
#
# Usage:
#   .\provision_treasury_events_topic.ps1
#   .\provision_treasury_events_topic.ps1 -WhatIf

param(
    [string]$ResourceGroup = "korenetprod",
    [string]$Namespace = "korenet-bond-servicebus",
    [string]$TopicName = "treasury-events",
    [switch]$WhatIf
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    Write-Error "Azure CLI (az) is required."
}

Write-Host "Checking Service Bus topic '$TopicName' on namespace '$Namespace' (rg=$ResourceGroup)..."

$exists = $false
az servicebus topic show `
    --resource-group $ResourceGroup `
    --namespace-name $Namespace `
    --name $TopicName `
    -o none 2>$null
if ($LASTEXITCODE -eq 0) {
    $exists = $true
    Write-Host "Topic '$TopicName' already exists."
} else {
    Write-Host "Topic '$TopicName' not found."
}

if (-not $exists) {
    if ($WhatIf) {
        Write-Host "[WhatIf] Would create topic '$TopicName' on $Namespace."
        exit 0
    }
    Write-Host "Creating topic '$TopicName'..."
    az servicebus topic create `
        --resource-group $ResourceGroup `
        --namespace-name $Namespace `
        --name $TopicName `
        --max-size 1024 `
        --enable-batched-operations true `
        -o none
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create topic '$TopicName'."
    }
    Write-Host "Topic '$TopicName' created."
}

# Optional: ops subscription for Teams channel wiring (idempotent)
$subName = "ops-integration"
az servicebus topic subscription show `
    --resource-group $ResourceGroup `
    --namespace-name $Namespace `
    --topic-name $TopicName `
    --name $subName `
    -o none 2>$null
if ($LASTEXITCODE -ne 0) {
    if (-not $WhatIf) {
        Write-Host "Creating subscription '$subName' on '$TopicName'..."
        az servicebus topic subscription create `
            --resource-group $ResourceGroup `
            --namespace-name $Namespace `
            --topic-name $TopicName `
            --name $subName `
            -o none
    }
}

@{
    resourceGroup = $ResourceGroup
    namespace     = $Namespace
    topic         = $TopicName
    status        = if ($exists) { "EXISTING" } else { "CREATED" }
    timestamp     = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
} | ConvertTo-Json -Compress
