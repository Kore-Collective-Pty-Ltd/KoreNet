#Requires -Version 7.0
<#
.SYNOPSIS
  Provision Entra app, Key Vault secrets, and LICK identity for one fleet agent from agents.yaml.

.PARAMETER AgentSlug
  Registry slug, e.g. tokoloshe

.PARAMETER KeyVaultName
  Key Vault for bot secrets (default koreconfigsa).

.EXAMPLE
  pwsh -File Scripts/Provision-RegistryAgent.ps1 -AgentSlug tokoloshe
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$AgentSlug,
    [string]$KeyVaultName = 'koreconfigsa',
    [string]$LickVaultName = 'korenet-kv',
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$RegistryYaml = Join-Path $RepoRoot 'infra\agent-registry\agents.yaml'

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    throw 'Azure CLI (az) is required.'
}

$agentJson = python -c @"
import json, yaml, sys
from pathlib import Path
data = yaml.safe_load(Path(r'$RegistryYaml').read_text(encoding='utf-8'))
for a in data.get('agents', []):
    if a.get('slug') == '$AgentSlug':
        print(json.dumps(a))
        sys.exit(0)
print('NOT_FOUND')
"@

if ($agentJson -eq 'NOT_FOUND') { throw "Agent '$AgentSlug' not found in agents.yaml" }
$agent = $agentJson | ConvertFrom-Json
$displayName = "$($agent.displayName) - KoreNet Sovereign Fleet"
$registryBotId = [string]$agent.botId

Write-Host "`n=== Provision registry agent: $($agent.displayName) ($AgentSlug) ===" -ForegroundColor Cyan
Write-Host "Registry botId: $registryBotId" -ForegroundColor Gray

function Get-ExistingAppId {
    param([string]$Name)
    $filter = [uri]::EscapeDataString("displayName eq '$Name'")
    $apps = az rest --method GET --uri "https://graph.microsoft.com/v1.0/applications?`$filter=$filter&`$select=id,appId,displayName" -o json 2>$null | ConvertFrom-Json
    if ($apps.value -and $apps.value.Count -gt 0) {
        return [string]$apps.value[0].appId
    }
    return $null
}

$appId = $null
try {
    az ad app show --id $registryBotId -o none 2>$null
    if ($LASTEXITCODE -eq 0) {
        $appId = $registryBotId
        Write-Host "[ok] Entra app exists for registry botId" -ForegroundColor Green
    }
} catch { }

if (-not $appId) {
    $appId = Get-ExistingAppId -Name $displayName
    if ($appId) {
        Write-Host "[ok] Reusing Entra app by display name: $appId" -ForegroundColor Yellow
    }
}

if (-not $appId -and -not $DryRun) {
    Write-Host "Creating Entra app registration..." -ForegroundColor Yellow
    $created = az ad app create --display-name $displayName --sign-in-audience AzureADMyOrg -o json | ConvertFrom-Json
    $appId = [string]$created.appId
    $objectId = [string]$created.id
    az ad sp create --id $appId | Out-Null
    az ad app update --id $appId --identifier-uris "api://teams-bot.korenet.cloud/$appId" | Out-Null
    Write-Host "[ok] Created Entra appId $appId" -ForegroundColor Green
} elseif ($DryRun -and -not $appId) {
    Write-Host "[dry-run] Would create Entra app: $displayName" -ForegroundColor Yellow
    $appId = $registryBotId
}

if ($appId -and $appId -ne $registryBotId -and -not $DryRun) {
    Write-Host "Updating agents.yaml botId $registryBotId -> $appId" -ForegroundColor Yellow
    python -c @"
import yaml
from pathlib import Path
p = Path(r'$RegistryYaml')
data = yaml.safe_load(p.read_text(encoding='utf-8'))
for a in data.get('agents', []):
    if a.get('slug') == '$AgentSlug':
        a['botId'] = '$appId'
        a['entraProvisionedAt'] = __import__('datetime').datetime.utcnow().isoformat() + 'Z'
        break
p.write_text(yaml.dump(data, sort_keys=False, allow_unicode=True), encoding='utf-8')
print('updated')
"@
    & (Join-Path $RepoRoot 'Scripts\generate_agent_registry.py') | Out-Null
    & (Join-Path $RepoRoot 'Scripts\generate_teams_botagents_from_registry.py') | Out-Null
    Push-Location (Join-Path $RepoRoot 'MSTeamsNotification.Module')
    try {
        & (Join-Path $RepoRoot 'MSTeamsNotification.Module\Build-AgentManifests.ps1') -Agent $AgentSlug
        if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-AgentManifests failed for $AgentSlug" }
    } finally { Pop-Location }
    $registryBotId = $appId
}

if (-not $DryRun -and $appId) {
    $cred = az ad app credential reset --id $appId --display-name 'KoreNet Bot Framework' --years 2 --append -o json | ConvertFrom-Json
    $botSecretName = "teams-bot-$AgentSlug-secret"
    az keyvault secret set --vault-name $KeyVaultName --name $botSecretName --value $cred.password -o none | Out-Null
    Write-Host "[ok] Key Vault secret: $KeyVaultName/$botSecretName" -ForegroundColor Green

    $clientIdRef = [string]$agent.credentials.azureClientIdRef
    if ($clientIdRef) {
        $clientIdSecretName = ($clientIdRef -replace '^agents/', '' -replace '/', '-')
        if ($clientIdSecretName -notmatch 'azure-client-id$') {
            $clientIdSecretName = "agents-$AgentSlug-azure-client-id"
        }
        az keyvault secret set --vault-name $KeyVaultName --name $clientIdSecretName --value $appId -o none 2>$null | Out-Null
        az keyvault secret set --vault-name $KeyVaultName --name "agents/$AgentSlug/azure-client-id" --value $appId -o none 2>$null | Out-Null
        Write-Host "[ok] Azure client id stored in Key Vault" -ForegroundColor Green
    }

    & (Join-Path $RepoRoot 'Scripts\provision_agent_identity.ps1') -AgentSlug $AgentSlug -VaultName $LickVaultName -SkipMtls

    Write-Host "`nRegistering Azure Bot Service + Teams channel..." -ForegroundColor Yellow
    & (Join-Path $RepoRoot 'Scripts\Register-AzureBotFleetChannels.ps1') -Agents $AgentSlug
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Azure Bot registration failed for $AgentSlug — run Register-AzureBotFleetChannels.ps1 locally with MFA" -ForegroundColor Yellow
    }
}

Write-Host "`nProvision complete for $AgentSlug (appId=$appId)" -ForegroundColor Cyan
Write-Host "Next: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent $AgentSlug -EnableInTenant" -ForegroundColor Gray
Write-Host "If bot chat fails: pwsh -File Scripts/Register-AzureBotFleetChannels.ps1 -Agents $AgentSlug" -ForegroundColor Gray
