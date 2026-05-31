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
    [string]$MessagingEndpoint = "https://teams-bot.korenet.cloud/api/messages",
    [string]$ResourceGroup = "korenetprod",
    [string]$RegistryYaml = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
if (-not $RegistryYaml) { $RegistryYaml = Join-Path $RepoRoot "infra\agent-registry\agents.yaml" }

$agentsJson = python -c @"
import json, yaml
from pathlib import Path
data = yaml.safe_load(Path(r'$RegistryYaml').read_text(encoding='utf-8'))
agents = [a for a in data.get('agents', []) if a.get('tier') == 'production' and a.get('channels', {}).get('azureBotService')]
print(json.dumps(agents))
"@
$agents = $agentsJson | ConvertFrom-Json

Write-Host "`n==> Azure Bot Service channel registration ($($agents.Count) agents)" -ForegroundColor Cyan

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

foreach ($agent in $agents) {
    $slug = $agent.slug
    $botId = $agent.botId
    $displayName = $agent.displayName

    if ($agent.PSObject.Properties.Name -contains 'botIdPendingEntra' -and $agent.botIdPendingEntra) {
        Write-Host "  [skip] $slug � botIdPendingEntra" -ForegroundColor Yellow
        $skipped++
        continue
    }

    $botName = "korenet-fleet-$slug"
    Write-Host "  ? $displayName ($botId)" -ForegroundColor Gray

    if ($DryRun) {
        Write-Host "    [dry-run] az bot create/update + Teams channel ? $MessagingEndpoint" -ForegroundColor Yellow
        $registered++
        continue
    }

    $appType = Get-BotAppType $botId
    $existing = az bot show --name $botName --resource-group $ResourceGroup -o json 2>$null | ConvertFrom-Json
    if (-not $existing) {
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
