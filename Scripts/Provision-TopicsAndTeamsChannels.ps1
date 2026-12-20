#Requires -Version 7.0
<#
.SYNOPSIS
  End-to-end: sync topic?channel catalog, provision SB topics, create Teams channels, wire ConfigMaps.

.DESCRIPTION
  1. sync_eventbus_channel_catalog.py [byte 0x9d] merge TOPIC_CHANNEL_MAP into eventbus-channels.json
  2. provision_teams_eventbus_topics.py [byte 0x9d] create all topics + teams-dispatcher on korenet-servicebus-premium
  3. provision_mcp_bus_wireup.py [byte 0x9d] MCP module subscriptions (optional)
  4. Provision-EventBusTeamsChannels.ps1 [byte 0x9d] create missing Teams channels via Graph
  5. Sync-EventBusTeamsChannelWiring.ps1 [byte 0x9d] regenerate ConfigMaps + optional kubectl apply

.PARAMETER TeamId
  KoreNet Teams team ID (defaults to $env:TEAMS_TEAM_ID).

.PARAMETER SkipTeamsChannels
  Skip Graph channel creation (SB topics + wiring only).

.PARAMETER ApplyKubectl
  Apply teams-eventbus-channels ConfigMap and merge into korenet-secrets in cluster.

.PARAMETER PushKeyVault
  Push channel IDs to koreconfigsa Key Vault.

.EXAMPLE
  $env:TEAMS_TEAM_ID = 'fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4'
  $env:SERVICE_BUS_CONNECTION_STRING = (az keyvault secret show --vault-name koreconfigsa --name ServiceBus-ConnectionString -o tsv --query value)
  .\Scripts\Provision-TopicsAndTeamsChannels.ps1 -ApplyKubectl
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$TeamId = $env:TEAMS_TEAM_ID,
    [switch]$SkipTeamsChannels,
    [switch]$SkipMcpWireup,
    [switch]$ApplyKubectl,
    [switch]$PushKeyVault,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'python3' }

function Invoke-Step {
    param([string]$Label, [scriptblock]$Action)
    Write-Host "`n=== $Label ===" -ForegroundColor Cyan
    if ($DryRun) {
        Write-Host "  [dry-run] skipped" -ForegroundColor Yellow
        return
    }
    & $Action
    if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) {
        throw "Step failed: $Label (exit $LASTEXITCODE)"
    }
}

Write-Host "KoreNet Topics + Teams Channels provision" -ForegroundColor Cyan
Write-Host "  Root   : $root"
Write-Host "  TeamId : $(if ($TeamId) { $TeamId } else { '(resolve from catalog)' })"

# Load SB conn string from Key Vault if not set
if (-not $env:SERVICE_BUS_CONNECTION_STRING -and -not $DryRun) {
    if (Get-Command az -ErrorAction SilentlyContinue) {
        foreach ($secretName in @('ServiceBus-ConnectionString', 'SERVICE-BUS-CONNECTION-STRING', 'SERVICEBUS-CONNECTION-STRING')) {
            $val = az keyvault secret show --vault-name koreconfigsa --name $secretName --query value -o tsv 2>$null
            if ($LASTEXITCODE -eq 0 -and $val) {
                $env:SERVICE_BUS_CONNECTION_STRING = $val.Trim()
                Write-Host "  Loaded SERVICE_BUS_CONNECTION_STRING from Key Vault ($secretName)" -ForegroundColor DarkGreen
                break
            }
        }
    }
}

Invoke-Step 'Sync channel catalog from TOPIC_CHANNEL_MAP' {
    Push-Location $root
    try {
        & $py (Join-Path $root 'Scripts\sync_eventbus_channel_catalog.py')
    }
    finally {
        Pop-Location
    }
}

Invoke-Step 'Provision Teams-routed Service Bus topics' {
    Push-Location $root
    try {
        & $py (Join-Path $root 'Scripts\provision_teams_eventbus_topics.py')
    }
    finally {
        Pop-Location
    }
}

if (-not $SkipMcpWireup) {
    Invoke-Step 'Provision MCP bus wireup (module subscriptions)' {
        Push-Location $root
        try {
            & $py (Join-Path $root 'Scripts\provision_mcp_bus_wireup.py')
        }
        finally {
            Pop-Location
        }
    }
}

if (-not $SkipTeamsChannels) {
    $provisionArgs = @{
        TeamId = $TeamId
    }
    if ($DryRun) { $provisionArgs['DryRun'] = $true }
    Invoke-Step 'Create missing Teams channels (Graph)' {
        & (Join-Path $root 'Scripts\Provision-EventBusTeamsChannels.ps1') @provisionArgs
    }
}

$syncArgs = @{}
if ($PushKeyVault) { $syncArgs['PushKeyVault'] = $true }
if ($ApplyKubectl) { $syncArgs['ApplyKubectl'] = $true }
if ($DryRun) { $syncArgs['DryRun'] = $true }

Invoke-Step 'Sync Teams channel wiring (ConfigMaps + secrets)' {
    & (Join-Path $root 'Scripts\Sync-EventBusTeamsChannelWiring.ps1') @syncArgs
}

Write-Host "`nAll steps complete." -ForegroundColor Green
