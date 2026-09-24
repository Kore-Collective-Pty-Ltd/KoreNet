#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Register production fleet agents with Azure Bot Service + Teams channel.

.EXAMPLE
    pwsh -File Scripts/Register-AzureBotFleetChannels.ps1 -Agents tokoloshe

.NOTES
    Requires MFA-capable az login for management.azure.com (not just Graph).
    If az bot create fails with AADSTS50076, run:
      az logout
      az login --tenant c44685be-fd01-4433-a3b6-c46d3e11b82c --scope https://management.azure.com/.default
    Then re-run this script, or deploy ARM fallback:
      pwsh -File Scripts/Register-AzureBotFleetChannels.ps1 -Agents tokoloshe -UseArmFallback
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$UseArmFallback,
    [string[]]$Agents = @(),
    [string]$MessagingEndpoint = 'https://teams-bot.korenet.cloud/api/messages',
    [string]$ResourceGroup = 'korenetprod',
    [string]$RegistryYaml = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
if (-not $RegistryYaml) { $RegistryYaml = Join-Path $RepoRoot 'infra\agent-registry\agents.yaml' }
$FleetBotBicep = Join-Path $RepoRoot 'infra\azure\bots\fleet-bot.bicep'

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
    throw 'Azure CLI (az) required'
}

$tenantId = az account show --query tenantId -o tsv
if (-not $tenantId) { throw 'Could not resolve Azure tenantId (az login required)' }

function Test-ManagementPlaneLogin {
    $probe = az group show --name $ResourceGroup --query name -o tsv 2>&1
    if ($LASTEXITCODE -eq 0) { return $true }
    $text = ($probe | Out-String)
    if ($text -match 'AADSTS50076|InteractionRequired|multi-factor authentication') {
        Write-Host "`n[MFA REQUIRED] Azure management API blocked this session." -ForegroundColor Red
        Write-Host "Run these commands, complete MFA in the browser, then re-run this script:" -ForegroundColor Yellow
        Write-Host '  az logout' -ForegroundColor Gray
        Write-Host "  az login --tenant $tenantId --scope https://management.azure.com/.default" -ForegroundColor Gray
        return $false
    }
    Write-Host "`n[FAIL] Cannot access resource group $ResourceGroup :" -ForegroundColor Red
    Write-Host "  $text" -ForegroundColor DarkYellow
    return $false
}

if (-not $DryRun -and -not (Test-ManagementPlaneLogin)) {
    exit 1
}

function Get-BotAppType([string]$botId) {
    $audience = az ad app show --id $botId --query signInAudience -o tsv 2>$null
    switch ($audience) {
        'AzureADMultipleOrgs' { return 'MultiTenant' }
        'AzureADandPersonalMicrosoftAccount' { return 'MultiTenant' }
        default { return 'SingleTenant' }
    }
}

function Get-FleetBotName([string]$Slug) {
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

function Invoke-AzBotCommand {
    param(
        [string[]]$Args,
        [string]$FailureHint
    )
    $output = & az @Args 2>&1
    $exit = $LASTEXITCODE
    if ($exit -ne 0) {
        Write-Host "    [FAIL] $FailureHint" -ForegroundColor Red
        foreach ($line in @($output)) {
            Write-Host "      $line" -ForegroundColor DarkYellow
        }
    }
    return @{ Exit = $exit; Output = ($output | Out-String) }
}

function Deploy-FleetBotArm {
    param(
        [string]$BotName,
        [string]$BotId,
        [string]$DisplayName,
        [string]$Tenant,
        [string]$Endpoint
    )
    if (-not (Test-Path $FleetBotBicep)) {
        Write-Host "    [FAIL] Missing ARM template: $FleetBotBicep" -ForegroundColor Red
        return 1
    }
    $deploymentName = "fleet-bot-$BotName-$(Get-Date -Format 'yyyyMMddHHmmss')"
    $result = Invoke-AzBotCommand -Args @(
        'deployment', 'group', 'create',
        '--resource-group', $ResourceGroup,
        '--name', $deploymentName,
        '--template-file', $FleetBotBicep,
        '--parameters',
        "botServiceName=$BotName",
        "msaAppId=$BotId",
        "msaAppTenantId=$Tenant",
        "displayName=$DisplayName",
        "messagingEndpoint=$Endpoint",
        '-o', 'json'
    ) -FailureHint "ARM deploy failed for $BotName"
    return $result.Exit
}

$registered = 0
$skipped = 0
$failed = 0

foreach ($fleetAgent in $fleetAgents) {
    $slug = [string]$fleetAgent.slug
    $botId = [string]$fleetAgent.botId
    $displayName = [string]$fleetAgent.displayName

    if ($fleetAgent.PSObject.Properties.Name -contains 'botIdPendingEntra' -and $fleetAgent.botIdPendingEntra) {
        Write-Host "  [skip] $slug - botIdPendingEntra" -ForegroundColor Yellow
        $skipped++
        continue
    }

    $botName = Get-FleetBotName $slug
    Write-Host "  -> $displayName ($botId)" -ForegroundColor Gray

    if ($DryRun) {
        Write-Host "    [dry-run] create/update $botName -> $MessagingEndpoint" -ForegroundColor Yellow
        $registered++
        continue
    }

    $existingBot = Get-ExistingBot -Slug $slug -ResourceGroupName $ResourceGroup
    if ($existingBot) {
        $botName = $existingBot.Name
        $update = Invoke-AzBotCommand -Args @(
            'bot', 'update',
            '--name', $botName,
            '--resource-group', $ResourceGroup,
            '--endpoint', $MessagingEndpoint,
            '-o', 'none'
        ) -FailureHint "az bot update failed for $botName"
        if ($update.Exit -ne 0) { $failed++; continue }
        Write-Host "    [ok] Bot updated: $botName" -ForegroundColor Green
    }
    elseif ($UseArmFallback) {
        $armExit = Deploy-FleetBotArm -BotName $botName -BotId $botId -DisplayName $displayName -Tenant $tenantId -Endpoint $MessagingEndpoint
        if ($armExit -ne 0) { $failed++; continue }
        Write-Host "    [ok] Bot deployed via ARM: $botName" -ForegroundColor Green
    }
    else {
        $appType = Get-BotAppType $botId
        $createArgs = @(
            'bot', 'create',
            '--name', $botName,
            '--resource-group', $ResourceGroup,
            '--appid', $botId,
            '--app-type', $appType,
            '--endpoint', $MessagingEndpoint,
            '--display-name', $displayName,
            '--sku', 'F0',
            '--location', 'global',
            '-o', 'json'
        )
        if ($appType -eq 'SingleTenant') {
            $createArgs += @('--tenant-id', $tenantId)
        }
        $create = Invoke-AzBotCommand -Args $createArgs -FailureHint "az bot create failed for $botName"
        if ($create.Exit -ne 0) {
            if ($create.Output -match 'AADSTS50076|InteractionRequired') {
                Write-Host "    [hint] Run: az login --tenant $tenantId --scope https://management.azure.com/.default" -ForegroundColor DarkGray
            }
            Write-Host '    [hint] Or retry with -UseArmFallback after MFA login' -ForegroundColor DarkGray
            $failed++
            continue
        }
        Write-Host "    [ok] Bot created: $botName ($appType)" -ForegroundColor Green
    }

    $existingChannel = az bot show --name $botName --resource-group $ResourceGroup --query "properties.enabledChannels" -o tsv 2>$null
    if ($existingChannel -notmatch 'MsTeamsChannel') {
        $teams = Invoke-AzBotCommand -Args @(
            'bot', 'msteams', 'create',
            '--name', $botName,
            '--resource-group', $ResourceGroup,
            '-o', 'none'
        ) -FailureHint "Teams channel enable failed for $botName"
        if ($teams.Exit -eq 0) {
            Write-Host '    [ok] Teams channel enabled' -ForegroundColor Green
        }
    }
    else {
        Write-Host '    [ok] Teams channel already enabled' -ForegroundColor Green
    }

    $registered++
}

Write-Host "`nRegistered/verified: $registered  Skipped: $skipped  Failed: $failed" -ForegroundColor Cyan
if ($failed -gt 0) { exit 1 }
