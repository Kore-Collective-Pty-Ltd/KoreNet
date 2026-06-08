#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Register all production fleet agents with Azure Bot Service Teams channel.

.DESCRIPTION
    Reads infra/agent-registry/agents.yaml and ensures each agent with
    channels.azureBotService=true has a Bot registration pointing at
    https://teams-bot.korenet.cloud/api/messages with Teams channel enabled.

.PARAMETER DryRun
    List actions without calling Azure.

.EXAMPLE
    .\Register-AzureBotFleetChannels.ps1 -DryRun
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [string[]]$Agents = @(),
    [string]$MessagingEndpoint = "https://teams-bot.korenet.cloud/api/messages",
    [string]$ResourceGroup = "korenetprod",
    [string]$RegistryYaml = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
if (-not $RegistryYaml) { $RegistryYaml = Join-Path $RepoRoot "infra\agent-registry\agents.yaml" }

$agentSlugs = @(@($Agents) | ForEach-Object { [string]$_ } | Where-Object { $_ })
$AgentFilterJson = if ($agentSlugs.Count -eq 0) { '[]' } else { (ConvertTo-Json -InputObject $agentSlugs -Compress) }
$env:KORENET_AGENT_FILTER = $AgentFilterJson

$agentsJson = python -c @"
import json, os, yaml
from pathlib import Path
data = yaml.safe_load(Path(r'$RegistryYaml').read_text(encoding='utf-8'))
agents = [a for a in data.get('agents', []) if a.get('tier') == 'production' and a.get('channels', {}).get('azureBotService')]
filter_slugs = set(json.loads(os.environ.get('KORENET_AGENT_FILTER', '[]')))
if filter_slugs:
    agents = [a for a in agents if a.get('slug') in filter_slugs]
print(json.dumps(agents))
"@
$fleetAgents = @($agentsJson | ConvertFrom-Json)

Write-Host "`n==> Azure Bot Service channel registration ($($fleetAgents.Count) agents)" -ForegroundColor Cyan

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    throw "Azure CLI (az) required"
}

$tenantId = az account show --query tenantId -o tsv
if (-not $tenantId) { throw "Could not resolve Azure tenantId (az login required)" }

function Get-BotAppType([string]$botId) {
    $audience = az ad app show --id $botId --query signInAudience -o tsv 2>$null
    switch ($audience) {
        'AzureADMultipleOrgs' { return 'MultiTenant' }
        'AzureADandPersonalMicrosoftAccount' { return 'MultiTenant' }
        default { return 'SingleTenant' }
    }
}

$registered = 0
$skipped = 0
$failed = 0

function Get-FleetBotName([string]$Slug) {
    # Production bots use korenet-{slug} (legacy Register script used korenet-fleet-{slug}).
    return "korenet-$Slug"
}

function Get-ExistingBot([string]$Slug, [string]$ResourceGroupName) {
    foreach ($candidate in @((Get-FleetBotName $Slug), "korenet-fleet-$Slug")) {
        $existing = az bot show --name $candidate --resource-group $ResourceGroupName -o json 2>$null | ConvertFrom-Json
        if ($existing) {
            return @{ Name = $candidate; Bot = $existing }
        }
    }
    return $null
}

foreach ($fleetAgent in $fleetAgents) {
    $slug = [string]$fleetAgent.slug
    $botId = [string]$fleetAgent.botId
    $displayName = [string]$fleetAgent.displayName

    if ($fleetAgent.PSObject.Properties.Name -contains 'botIdPendingEntra' -and $fleetAgent.botIdPendingEntra) {
        Write-Host "  [skip] $slug � botIdPendingEntra" -ForegroundColor Yellow
        $skipped++
        continue
    }

    $botName = Get-FleetBotName $slug
    Write-Host "  → $displayName ($botId)" -ForegroundColor Gray

    if ($DryRun) {
        Write-Host "    [dry-run] az bot create/update $botName + Teams channel → $MessagingEndpoint" -ForegroundColor Yellow
        $registered++
        continue
    }

    $appType = Get-BotAppType $botId
    $existingBot = Get-ExistingBot -Slug $slug -ResourceGroupName $ResourceGroup
    if (-not $existingBot) {
        $createArgs = @(
            'bot', 'create',
            '--name', $botName,
            '--resource-group', $ResourceGroup,
            '--appid', $botId,
            '--app-type', $appType,
            '--endpoint', $MessagingEndpoint,
            '--display-name', $displayName,
            '-o', 'none'
        )
        if ($appType -eq 'SingleTenant') {
            $createArgs += @('--tenant-id', $tenantId)
        }
        & az @createArgs 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "    Failed to create bot $botName (check Entra app, MFA/az login, RBAC on $ResourceGroup)" -ForegroundColor Yellow
            $failed++
            continue
        }
        Write-Host "    [ok] Bot created: $botName ($appType)" -ForegroundColor Green
    } else {
        $botName = $existingBot.Name
        az bot update `
            --name $botName `
            --resource-group $ResourceGroup `
            --endpoint $MessagingEndpoint `
            -o none 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "    Failed to update bot $botName" -ForegroundColor Yellow
            $failed++
            continue
        }
        Write-Host "    [ok] Bot updated: $botName" -ForegroundColor Green
    }

    az bot msteams create --name $botName --resource-group $ResourceGroup -o none 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "    [ok] Teams channel enabled" -ForegroundColor Green
    }

    $registered++
}

Write-Host "`nRegistered/verified: $registered  Skipped: $skipped  Failed: $failed" -ForegroundColor Cyan
if ($failed -gt 0) {
    Write-Host "Tip: run 'az login' with MFA if Bot Service returns AADSTS50076." -ForegroundColor Yellow
}
