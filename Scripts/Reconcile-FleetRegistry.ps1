#Requires -Version 7.0
<#
.SYNOPSIS
  Reconcile live cluster fleet registry with infra/agent-registry/agents.yaml.

.DESCRIPTION
  1. Regenerates FleetRegistry.cs, fleet-registry.json, and botAgents helm fragment.
  2. Sets Fleet__ExpectedAgentCount on korenet-api deployments to match registry.
  3. Injects BotAgents__N__AppId env vars on msteams-notification for heartbeat coverage.
  4. Syncs manifest tarball into the API pod and re-runs fleet readiness assessment.

.EXAMPLE
  .\Scripts\Reconcile-FleetRegistry.ps1
#>
[CmdletBinding()]
param(
    [string]$Namespace = 'default',
    [string]$ApiDeployment = 'korenet-api',
    [string]$TeamsDeployment = 'msteams-notification',
    [switch]$SkipAssess,
    [switch]$SkipManifestSync
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

if (Get-Command python -ErrorAction SilentlyContinue) {
    $python = 'python'
} elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
    $python = 'python3'
} else {
    throw 'python or python3 not found on PATH'
}

Write-Host "`n=== Regenerate fleet artifacts ===" -ForegroundColor Cyan
& $python Scripts/generate_agent_registry.py
if ($LASTEXITCODE -ne 0) { throw 'generate_agent_registry.py failed' }
& $python Scripts/generate_teams_botagents_from_registry.py
if ($LASTEXITCODE -ne 0) { throw 'generate_teams_botagents_from_registry.py failed' }

$registryJson = Join-Path $root 'MSTeamsNotification.Module/fleet-registry.json'
$expectedCount = (Get-Content $registryJson -Raw | ConvertFrom-Json).agentCount
Write-Host "Canonical production fleet count: $expectedCount" -ForegroundColor Green

Write-Host "`n=== Patch API expected agent count ===" -ForegroundColor Cyan
foreach ($dep in @($ApiDeployment, 'korenet-korenet-api')) {
    $exists = kubectl get deploy $dep -n $Namespace -o name 2>$null
    if (-not $exists) { continue }
    kubectl set env "deployment/$dep" -n $Namespace "Fleet__ExpectedAgentCount=$expectedCount" | Out-Null
    kubectl rollout status "deployment/$dep" -n $Namespace --timeout=300s
}

Write-Host "`n=== Inject BotAgents AppIds on Teams deployment ===" -ForegroundColor Cyan
$patchFile = & $python (Join-Path $PSScriptRoot 'emit_teams_botagents_patch.py') $root $Namespace $TeamsDeployment
if ($LASTEXITCODE -ne 0) { throw 'emit_teams_botagents_patch.py failed' }
kubectl patch "deployment/$TeamsDeployment" -n $Namespace --type=strategic --patch-file $patchFile | Out-Null
kubectl rollout status "deployment/$TeamsDeployment" -n $Namespace --timeout=300s

Write-Host "`n=== Sync fleet manifests into API pod ===" -ForegroundColor Cyan
if ($SkipManifestSync) {
    Write-Host "Skipped manifest sync (-SkipManifestSync)." -ForegroundColor Yellow
} else {
    & (Join-Path $PSScriptRoot 'Sync-FleetAgentManifestsToCluster.ps1') -Namespace $Namespace -AppLabel $ApiDeployment
}

if (-not $SkipAssess) {
    Write-Host "`n=== Fleet readiness assessment ===" -ForegroundColor Cyan
    Start-Sleep -Seconds 20
    & (Join-Path $PSScriptRoot 'Assess-FleetReadiness.ps1') -ExecuteDryRun
}

Write-Host "`nFleet registry reconciliation complete (expected=$expectedCount)." -ForegroundColor Green
