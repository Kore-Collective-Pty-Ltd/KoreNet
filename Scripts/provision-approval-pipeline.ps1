#!/usr/bin/env pwsh
#Requires -Version 7.0
<#
.SYNOPSIS
    KoreNet Approval Pipeline Bootstrap (PowerShell port).

.DESCRIPTION
    Provisions the Azure infrastructure behind the KoreNet approval pipeline:
      1) Azure Service Bus namespace / topic / subscription
      2) Azure Event Hubs namespace / event hub / consumer group
      3) Persists the resulting connection strings into Azure Key Vault
         (KoreNet doctrine: secrets are NEVER echoed to stdout).

    Prereqs:
      - Azure CLI installed and logged in:      az login
      - Correct subscription selected:          az account set --subscription "<SUBSCRIPTION_ID_OR_NAME>"

.NOTES
    Faithful port of the bash bootstrap. The one intentional deviation is that
    connection strings are written to Key Vault rather than printed, per the
    KoreNet "never echo a secret" rule. Only Key Vault secret NAMES are shown.
#>

[CmdletBinding()]
param(
    # -----------------------------
    # Variables - EDIT THESE FIRST
    # -----------------------------
    [string]$ResourceGroup = 'korenet-rg',
    [string]$Location       = 'southafricanorth',

    # Service Bus
    [string]$SbNamespace    = 'korenet-bus',
    [string]$SbTopic        = 'korenet-approvals',
    [string]$SbSubscription = 'approval-service',

    # Event Hubs
    [string]$EhNamespace    = 'korenet-ehns',
    [string]$EhName         = 'graph-change-notifications',
    [string]$EhConsumerGroup = 'approval-processor',

    # Optional retention / sizing
    [int]$SbTopicMaxSizeMb   = 5120,   # 5 GB
    [string]$SbDupWindowIso  = 'P1D',  # 1 day duplicate detection window
    [string]$SbTtlIso        = 'P14D', # 14 days
    [int]$SbMaxDeliveryCount = 10,

    [int]$EhPartitionCount        = 2,
    [int]$EhMessageRetentionDays  = 1,

    # Key Vault to receive the connection strings (doctrine-compliant secret sink)
    [string]$KeyVault                = 'koreconfigsa',
    [string]$SbConnectionSecretName  = 'KORENET-APPROVALS-SB-CONNECTION',
    [string]$EhConnectionSecretName  = 'KORENET-APPROVALS-EH-CONNECTION'
)

# Fail fast, treat cmdlet errors as terminating (bash: set -euo pipefail)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Invoke-Az {
    param([Parameter(Mandatory)][string[]]$Arguments)
    & az @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "az $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
}

# -----------------------------
# Basic checks
# -----------------------------
Write-Host 'Checking Azure CLI login...'
Invoke-Az @('account', 'show', '--output', 'none')

Write-Host 'Ensuring resource group exists...'
$rgExists = (& az group exists --name $ResourceGroup) -eq 'true'
if ($LASTEXITCODE -ne 0) { throw "az group exists --name $ResourceGroup failed with exit code $LASTEXITCODE" }
if ($rgExists) {
    $rgLocation = & az group show --name $ResourceGroup --query location --output tsv
    Write-Host "Resource group '$ResourceGroup' already exists in location '$rgLocation'; leaving it as-is."
}
else {
    Invoke-Az @('group', 'create', '--name', $ResourceGroup, '--location', $Location, '--output', 'none')
}

# -----------------------------
# 1) Azure Service Bus
# -----------------------------
Write-Host 'Creating Azure Service Bus namespace...'
Invoke-Az @(
    'servicebus', 'namespace', 'create',
    '--name', $SbNamespace,
    '--resource-group', $ResourceGroup,
    '--location', $Location,
    '--sku', 'Premium',
    '--output', 'none'
)

Write-Host 'Creating Azure Service Bus topic with duplicate detection...'
Invoke-Az @(
    'servicebus', 'topic', 'create',
    '--resource-group', $ResourceGroup,
    '--namespace-name', $SbNamespace,
    '--name', $SbTopic,
    '--enable-duplicate-detection', 'true',
    '--duplicate-detection-history-time-window', $SbDupWindowIso,
    '--default-message-time-to-live', $SbTtlIso,
    '--max-size', $SbTopicMaxSizeMb,
    '--output', 'none'
)

Write-Host 'Creating Azure Service Bus subscription with dead-lettering...'
Invoke-Az @(
    'servicebus', 'topic', 'subscription', 'create',
    '--resource-group', $ResourceGroup,
    '--namespace-name', $SbNamespace,
    '--topic-name', $SbTopic,
    '--name', $SbSubscription,
    '--max-delivery-count', $SbMaxDeliveryCount,
    '--enable-dead-lettering-on-message-expiration', 'true',
    '--output', 'none'
)

Write-Host 'Fetching Azure Service Bus connection string...'
$SbConnectionString = & az servicebus namespace authorization-rule keys list `
    --resource-group $ResourceGroup `
    --namespace-name $SbNamespace `
    --name RootManageSharedAccessKey `
    --query primaryConnectionString `
    --output tsv
if ($LASTEXITCODE -ne 0) { throw 'Failed to fetch Service Bus connection string' }

# -----------------------------
# 2) Azure Event Hubs
# -----------------------------
Write-Host 'Creating Azure Event Hubs namespace...'
Invoke-Az @(
    'eventhubs', 'namespace', 'create',
    '--name', $EhNamespace,
    '--resource-group', $ResourceGroup,
    '--location', $Location,
    '--sku', 'Standard',
    '--output', 'none'
)

Write-Host 'Creating Azure Event Hub...'
Invoke-Az @(
    'eventhubs', 'eventhub', 'create',
    '--resource-group', $ResourceGroup,
    '--namespace-name', $EhNamespace,
    '--name', $EhName,
    '--partition-count', $EhPartitionCount,
    '--cleanup-policy', 'Delete',
    '--retention-time-in-hours', ($EhMessageRetentionDays * 24),
    '--output', 'none'
)

Write-Host 'Creating Azure Event Hub consumer group...'
Invoke-Az @(
    'eventhubs', 'eventhub', 'consumer-group', 'create',
    '--resource-group', $ResourceGroup,
    '--namespace-name', $EhNamespace,
    '--eventhub-name', $EhName,
    '--name', $EhConsumerGroup,
    '--output', 'none'
)

Write-Host 'Creating Event Hub authorization rule for app access...'
Invoke-Az @(
    'eventhubs', 'eventhub', 'authorization-rule', 'create',
    '--resource-group', $ResourceGroup,
    '--namespace-name', $EhNamespace,
    '--eventhub-name', $EhName,
    '--name', 'app-access',
    '--rights', 'Listen', 'Send',
    '--output', 'none'
)

Write-Host 'Fetching Azure Event Hub connection string...'
$EhConnectionString = & az eventhubs eventhub authorization-rule keys list `
    --resource-group $ResourceGroup `
    --namespace-name $EhNamespace `
    --eventhub-name $EhName `
    --name 'app-access' `
    --query primaryConnectionString `
    --output tsv
if ($LASTEXITCODE -ne 0) { throw 'Failed to fetch Event Hub connection string' }

# -----------------------------
# 3) Persist secrets to Key Vault (NOT stdout)
# -----------------------------
Write-Host "Storing Service Bus connection string in Key Vault '$KeyVault' as '$SbConnectionSecretName'..."
Invoke-Az @(
    'keyvault', 'secret', 'set',
    '--vault-name', $KeyVault,
    '--name', $SbConnectionSecretName,
    '--value', $SbConnectionString,
    '--output', 'none'
)

Write-Host "Storing Event Hub connection string in Key Vault '$KeyVault' as '$EhConnectionSecretName'..."
Invoke-Az @(
    'keyvault', 'secret', 'set',
    '--vault-name', $KeyVault,
    '--name', $EhConnectionSecretName,
    '--value', $EhConnectionString,
    '--output', 'none'
)

# Scrub in-memory copies
$SbConnectionString = $null
$EhConnectionString = $null

# -----------------------------
# 4) Output for app settings (secret NAMES only)
# -----------------------------
Write-Host ''
Write-Host '=============================================='
Write-Host 'KoreNet approval infrastructure provisioned'
Write-Host '=============================================='
Write-Host ''
Write-Host "Azure Service Bus Namespace: $SbNamespace"
Write-Host "Azure Service Bus Topic:     $SbTopic"
Write-Host "Azure Service Bus Sub:       $SbSubscription"
Write-Host ''
Write-Host "Azure Event Hubs Namespace:  $EhNamespace"
Write-Host "Azure Event Hub:             $EhName"
Write-Host "Consumer Group:              $EhConsumerGroup"
Write-Host ''
Write-Host 'SECRETS (stored in Key Vault, values not printed):'
Write-Host "  Key Vault:                 $KeyVault"
Write-Host "  Service Bus conn secret:   $SbConnectionSecretName"
Write-Host "  Event Hub conn secret:     $EhConnectionSecretName"
Write-Host ''
Write-Host 'Next steps:'
Write-Host "1) Reference '$SbConnectionSecretName' from Key Vault in your approval producer / consumer config (Workload Identity)."
Write-Host '2) Use the Event Hub as the Microsoft Graph change notification target.'
Write-Host '3) Create the Teams Workflows webhook in Teams UI and bind it in your approval service.'
