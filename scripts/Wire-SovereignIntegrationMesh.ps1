#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Wire sovereign integration mesh: institution registry, two-way comms, BPM, Teams channels.
#>
[CmdletBinding()]
param(
    [string]$ApiBaseUrl = 'https://api.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [switch]$SkipClusterApply
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

Write-Host "`n=== Sovereign Integration Mesh ===" -ForegroundColor Cyan

& (Join-Path $PSScriptRoot 'Sync-InstitutionRegistry.ps1')

# 1. Apply Teams EventBus channel map (institution + control-plane channels)
Write-Host "`n[1/4] Applying Teams EventBus channel config..." -ForegroundColor Cyan
$channelsFile = Join-Path $root 'infra/teams/eventbus-channels.json'
if (Test-Path $channelsFile) {
    kubectl create configmap teams-eventbus-channels `
        -n default `
        --from-file=eventbus-channels.json=$channelsFile `
        --dry-run=client -o yaml | kubectl apply -f -
    Write-Host "  Applied teams-eventbus-channels ConfigMap" -ForegroundColor Green
}

# 2. Sync teams bridge (comms plane)
Write-Host "`n[2/4] Syncing teams-integration-bridge..." -ForegroundColor Cyan
& (Join-Path $root 'k8s/Sync-TeamsIntegrationBridge.ps1')

# 3. Wire institution mesh via API
Write-Host "`n[3/4] Wiring institution mesh (two-way comms + BPM)..." -ForegroundColor Cyan
$headers = @{
    'X-Correlation-Id'   = "MESH-WIRE-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    'X-Governance-Probe' = $GovernanceProbeKey
}
try {
    $summary = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/institution-mesh/registry/summary" `
        -Headers $headers -TimeoutSec 30 -SkipCertificateCheck
    Write-Host "  Registry: $($summary.totalCount) institutions, two-way=$($summary.twoWayCommsEnabled)" -ForegroundColor Gray
    $wire = Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/institution-mesh/wire/all" `
        -Headers $headers -TimeoutSec 120 -SkipCertificateCheck
    Write-Host "  Wired: $($wire.wiredCount)/$($wire.totalCount)" -ForegroundColor Green
} catch {
    Write-Host "  [warn] External API wire failed — trying in-cluster..." -ForegroundColor Yellow
    $json = kubectl exec -n default deploy/korenet-korenet-api -- curl -s -X POST `
        -H "X-Governance-Probe: $GovernanceProbeKey" -H "X-Correlation-Id: $($headers['X-Correlation-Id'])" `
        http://127.0.0.1:8080/api/v1/institution-mesh/wire/all 2>$null
    if ($json) { Write-Host "  In-cluster wire: $json" -ForegroundColor Green }
}

# 4. Python-side mesh activation (genesis institutions + bridge handlers)
Write-Host "`n[4/4] Activating Python institution comms bridge..." -ForegroundColor Cyan
python -c @"
from korenet_infrastructure.sovereign.institution_registry import registry_summary, load_all_institutions
from korenet_infrastructure.sovereign.institution_comms_bridge import get_institution_comms_bridge
bridge = get_institution_comms_bridge()
wired = 0
for inst in load_all_institutions():
    r = bridge.publish_inbound(inst['id'], {'eventType': 'MESH_WIREUP', 'action': 'activate_two_way_comms'})
    wired += 1 if r.get('success') else 0
print(f'Python mesh: {wired}/{len(load_all_institutions())} institutions wired')
print(registry_summary())
"@

Write-Host "`n=== Mesh wire complete ===" -ForegroundColor Green
