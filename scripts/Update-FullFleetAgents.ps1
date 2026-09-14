#Requires -Version 7.0
<#
.SYNOPSIS
  Rebuild, provision, publish, enable, and training-attest the full KoreNet agent fleet.

.DESCRIPTION
  1. Regenerate fleet registry + teams-integration botAgents YAML
  2. Build all Copilot manifest ZIPs (training + LICK + voice/file contracts)
  3. Provision LICK keys for any agent missing them
  4. Optionally provision Entra for new agents (-ProvisionNewEntra)
  5. Validate training corpus (Run-FleetTrainingQuorum.ps1)
  6. Publish all production ZIPs to tenant catalog (-Publish)
  7. Add all apps to Global Teams permission policy (-EnablePolicy)

.EXAMPLE
  pwsh -File Scripts/Update-FullFleetAgents.ps1 -ProvisionNewEntra tokoloshe -Publish -EnablePolicy
#>
[CmdletBinding()]
param(
    [string[]]$ProvisionNewEntra = @(),
    [switch]$Publish,
    [switch]$EnablePolicy,
    [switch]$ExecuteAttestation,
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $RepoRoot

Write-Host "`n=== KoreNet Full Fleet Agent Update ===" -ForegroundColor Cyan

Write-Host "`n[1/7] Regenerating fleet registry..." -ForegroundColor Yellow
python (Join-Path $RepoRoot 'Scripts\generate_agent_registry.py')
python (Join-Path $RepoRoot 'Scripts\generate_teams_botagents_from_registry.py')

if (-not $SkipBuild) {
    Write-Host "`n[2/7] Building all agent manifest ZIPs..." -ForegroundColor Yellow
    Push-Location (Join-Path $RepoRoot 'MSTeamsNotification.Module')
    try {
        & (Join-Path $RepoRoot 'MSTeamsNotification.Module\Build-AgentManifests.ps1')
        if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-AgentManifests failed" }
    } finally { Pop-Location }
} else {
    Write-Host "`n[2/7] Skipping manifest build (-SkipBuild)" -ForegroundColor DarkGray
}

Write-Host "`n[3/7] Provisioning LICK identity for all production agents..." -ForegroundColor Yellow
& (Join-Path $RepoRoot 'Scripts\provision_agent_identity.ps1') -VaultName korenet-kv -SkipMtls

foreach ($slug in $ProvisionNewEntra) {
    Write-Host "`n[3b] Entra provision: $slug" -ForegroundColor Yellow
    & (Join-Path $RepoRoot 'Scripts\Provision-RegistryAgent.ps1') -AgentSlug $slug
}

Write-Host "`n[4/7] Training corpus validation..." -ForegroundColor Yellow
$trainingArgs = @()
if ($ExecuteAttestation) { $trainingArgs += '-ExecuteAttestation' }
& (Join-Path $RepoRoot 'Scripts\Run-FleetTrainingQuorum.ps1') @trainingArgs

if ($Publish) {
    Write-Host "`n[5/7] Publishing Copilot production ZIPs to tenant catalog..." -ForegroundColor Yellow
    Write-Host "Graph device sign-in may be required (AppCatalog.ReadWrite.All)." -ForegroundColor Gray
    & (Join-Path $RepoRoot 'Scripts\Deploy-TeamsFleetToTenant.ps1') -SkipBuild -CopilotProduction
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Publish had failures [byte 0x9d] fix Graph auth or RAI wording and re-run -Publish" -ForegroundColor Yellow
    }
} else {
    Write-Host "`n[5/7] Skipping tenant publish (pass -Publish)" -ForegroundColor DarkGray
}

if ($EnablePolicy) {
    Write-Host "`n[6/7] Enabling all fleet apps in Global Teams permission policy..." -ForegroundColor Yellow
    & (Join-Path $RepoRoot 'Scripts\Enable-AllFleetAppsInTenantPolicy.ps1')
} else {
    Write-Host "`n[6/7] Skipping permission policy (pass -EnablePolicy)" -ForegroundColor DarkGray
}

Write-Host "`n[7/7] Fleet manifest health summary" -ForegroundColor Yellow
$registry = Get-Content (Join-Path $RepoRoot 'MSTeamsNotification.Module\fleet-registry.json') -Raw | ConvertFrom-Json
$zipDir = Join-Path $RepoRoot 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'
$zips = @(Get-ChildItem $zipDir -Filter '*-copilot-manifest-v*.zip' -ErrorAction SilentlyContinue)
Write-Host "  Registry agents : $($registry.agentCount)" -ForegroundColor White
Write-Host "  Production ZIPs : $($zips.Count)" -ForegroundColor White
Write-Host "  Training state  : manifest-complete when Run-FleetTrainingQuorum shows Trained = total" -ForegroundColor White

Write-Host "`n=== Full fleet update complete ===" -ForegroundColor Green
