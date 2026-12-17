#Requires -Version 7.0
<#
.SYNOPSIS
  Wire the entire KoreNet sovereign integration mesh end-to-end.

.DESCRIPTION
  Single orchestrator for:
  1. Secret consolidation (korenet-secrets [byte 0x97] one secret throughout)
  2. EventBus topic + Teams channel catalog sync and provision
  3. MCP bus wireup (module subscriptions)
  4. Teams channel wiring (ConfigMaps + korenet-secrets merge)
  5. Unified Service Bus config (korenet-servicebus-premium)
  6. MCP deployment patches (korenet-secrets)
  7. Sovereign integration mesh (institution registry, two-way comms, BPM)
  8. Global mesh initialization + two-way EventBus hub activation
  9. Validation

.PARAMETER TeamId
  KoreNet Teams team GUID.

.PARAMETER SkipTeamsChannels
  Skip Graph Teams channel creation (use when channels already exist).

.PARAMETER SkipClusterApply
  Skip kubectl apply/patch steps.

.PARAMETER PushKeyVault
  Push consolidated channel map to Key Vault.

.EXAMPLE
  $env:TEAMS_TEAM_ID = 'fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4'
  .\Scripts\Wire-CompleteMesh.ps1 -ApplyKubectl
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$TeamId = $env:TEAMS_TEAM_ID,
    [string]$ApiBaseUrl = 'https://api.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [string]$Namespace = 'korenet-copilot',
    [switch]$SkipTeamsChannels,
    [switch]$SkipMcpWireup,
    [switch]$SkipClusterApply,
    [switch]$PushKeyVault,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'python3' }
$ApplyKubectl = -not $SkipClusterApply

function Invoke-Step {
    param([string]$Label, [scriptblock]$Action)
    Write-Host "`n=== $Label ===" -ForegroundColor Cyan
    if ($DryRun) {
        Write-Host '  [dry-run] skipped' -ForegroundColor Yellow
        return
    }
    & $Action
    if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) {
        throw "Step failed: $Label (exit $LASTEXITCODE)"
    }
}

Write-Host @"

????????????????????????????????????????????????????????????????
?  KoreNet Complete Mesh Wire-Up                               ?
?  Secrets [byte 0xb7] Service Bus [byte 0xb7] Teams [byte 0xb7] Institution [byte 0xb7] Global Mesh   ?
????????????????????????????????????????????????????????????????
"@ -ForegroundColor Cyan

Write-Host "  Root     : $root"
Write-Host "  TeamId   : $(if ($TeamId) { $TeamId } else { '(from catalog)' })"
Write-Host "  Namespace: $Namespace"

# Load SB conn string from Key Vault if not set
if (-not $env:SERVICE_BUS_CONNECTION_STRING -and -not $DryRun) {
    if (Get-Command az -ErrorAction SilentlyContinue) {
        foreach ($secretName in @('ServiceBus-ConnectionString', 'SERVICE-BUS-CONNECTION-STRING')) {
            $val = az keyvault secret show --vault-name koreconfigsa --name $secretName --query value -o tsv 2>$null
            if ($LASTEXITCODE -eq 0 -and $val) {
                $env:SERVICE_BUS_CONNECTION_STRING = $val.Trim()
                Write-Host "  Loaded SERVICE_BUS_CONNECTION_STRING from Key Vault" -ForegroundColor DarkGreen
                break
            }
        }
    }
}

# ?? Phase 1: Single secret consolidation ?????????????????????????????????????
Invoke-Step 'Phase 1 [byte 0x97] Consolidate to korenet-secrets' {
    & (Join-Path $root 'Scripts\Consolidate-KoreNetSecrets.ps1')
}

# ?? Phase 2: Topics + Teams channels ?????????????????????????????????????????
Invoke-Step 'Phase 2 [byte 0x97] Sync EventBus channel catalog' {
    Push-Location $root
    try { & $py (Join-Path $root 'Scripts\sync_eventbus_channel_catalog.py') }
    finally { Pop-Location }
}

Invoke-Step 'Phase 2 [byte 0x97] Provision Service Bus topics (teams-dispatcher)' {
    Push-Location $root
    try { & $py (Join-Path $root 'Scripts\provision_teams_eventbus_topics.py') }
    finally { Pop-Location }
}

if (-not $SkipMcpWireup) {
    Invoke-Step 'Phase 2 [byte 0x97] MCP bus wireup (module subscriptions)' {
        Push-Location $root
        try { & $py (Join-Path $root 'Scripts\provision_mcp_bus_wireup.py') }
        finally { Pop-Location }
    }
}

if (-not $SkipTeamsChannels) {
    $provisionArgs = @{ TeamId = $TeamId }
    Invoke-Step 'Phase 2 [byte 0x97] Create missing Teams channels' {
        & (Join-Path $root 'Scripts\Provision-EventBusTeamsChannels.ps1') @provisionArgs
    }
}

$syncArgs = @{}
if ($ApplyKubectl) { $syncArgs['ApplyKubectl'] = $true }
if ($PushKeyVault) { $syncArgs['PushKeyVault'] = $true }
Invoke-Step 'Phase 2 [byte 0x97] Sync Teams channel wiring ? korenet-secrets' {
    & (Join-Path $root 'Scripts\Sync-EventBusTeamsChannelWiring.ps1') @syncArgs
}

Invoke-Step 'Phase 2 [byte 0x97] Unified Service Bus ? korenet-secrets' {
    if ($ApplyKubectl) {
        & (Join-Path $root 'Scripts\Sync-UnifiedServiceBusConfig.ps1')
    }
}

# ?? Phase 3: MCP deployment mesh wiring ??????????????????????????????????????
Invoke-Step 'Phase 3 [byte 0x97] Patch MCP deployments (korenet-secrets)' {
    if ($ApplyKubectl) {
        & (Join-Path $root 'Scripts\patch-mcp-deployments.ps1')
    }
}

# Apply sovereign integration mesh helm values overlay (ConfigMap refs)
Invoke-Step 'Phase 3 [byte 0x97] Apply sovereign integration mesh ConfigMaps' {
    if (-not $ApplyKubectl) { return }
    $channelsFile = Join-Path $root 'infra\teams\eventbus-channels.json'
    $deployedMap = Join-Path $root 'deploy\k8s\configmaps\teams-eventbus-channels.yaml'
    if (Test-Path $channelsFile) {
        kubectl create configmap teams-eventbus-channels `
            -n $Namespace `
            --from-file=eventbus-channels.json=$channelsFile `
            --dry-run=client -o yaml | kubectl apply -f -
    }
    if (Test-Path $deployedMap) { kubectl apply -f $deployedMap }
    $korenetMap = Join-Path $root 'deploy\k8s\configmaps\teams-eventbus-channels-korenet.yaml'
    if (Test-Path $korenetMap) { kubectl apply -f $korenetMap }
    Write-Host '  Applied teams-eventbus-channels ConfigMaps' -ForegroundColor Green
}

# ?? Phase 4: Institution + sovereign mesh ????????????????????????????????????
Invoke-Step 'Phase 4 [byte 0x97] Sync institution registry' {
    & (Join-Path $root 'Scripts\Sync-InstitutionRegistry.ps1')
}

Invoke-Step 'Phase 4 [byte 0x97] Sync Teams integration bridge' {
    if ($ApplyKubectl) {
        & (Join-Path $root 'k8s\Sync-TeamsIntegrationBridge.ps1')
    }
}

Invoke-Step 'Phase 4 [byte 0x97] Wire institution mesh via API' {
    $headers = @{
        'X-Correlation-Id'   = "MESH-WIRE-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        'X-Governance-Probe' = $GovernanceProbeKey
    }
    try {
        $summary = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/institution-mesh/registry/summary" `
            -Headers $headers -TimeoutSec 30 -SkipCertificateCheck
        Write-Host "  Registry: $($summary.totalCount) institutions" -ForegroundColor Gray
        $wire = Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/institution-mesh/wire/all" `
            -Headers $headers -TimeoutSec 120 -SkipCertificateCheck
        Write-Host "  Wired: $($wire.wiredCount)/$($wire.totalCount)" -ForegroundColor Green
        $vaultWire = Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/institution-mesh/wire/vaults" `
            -Headers $headers -TimeoutSec 120 -SkipCertificateCheck
        Write-Host "  Vault tiers: $($vaultWire.wiredCount) planes" -ForegroundColor Green
    }
    catch {
        Write-Host "  [warn] External API unavailable [byte 0x97] continuing with Python mesh wire" -ForegroundColor Yellow
    }
}

Invoke-Step 'Phase 4 [byte 0x97] Activate complete mesh (Python two-way hub + global mesh)' {
    Push-Location $root
    try { & $py (Join-Path $root 'Scripts\wire_complete_mesh.py') }
    finally { Pop-Location }
}

# ?? Phase 5: Restart mesh consumers ??????????????????????????????????????????
Invoke-Step 'Phase 5 [byte 0x97] Restart mesh consumer deployments' {
    if (-not $ApplyKubectl) { return }
    foreach ($dep in @(
            'mcp-eventbus', 'mcp-korenet', 'mcp-control-plane', 'mcp-graph',
            'teams-integration', 'korenet-akskoreneet-teams-teams-integration'
        )) {
        foreach ($ns in @('korenet-copilot', 'korenet')) {
            kubectl rollout restart "deploy/$dep" -n $ns 2>$null | Out-Null
        }
    }
    kubectl rollout restart deploy/korenet-akskoreneet-korenet-api -n korenet 2>$null | Out-Null
    Write-Host '  Rollout restart issued for mesh consumers' -ForegroundColor Green
}

# ?? Phase 6: Validation ??????????????????????????????????????????????????????
Invoke-Step 'Phase 6 [byte 0x97] Validate mesh wiring' {
    $testScript = Join-Path $root 'Scripts\Test-EventBusTeamsChannelWiring.ps1'
    if (Test-Path $testScript) {
        & $testScript
    }
    $statusScript = Join-Path $root 'Scripts\verify_mesh_status.py'
    if (Test-Path $statusScript) {
        & $py $statusScript
    }
}

Write-Host @"

????????????????????????????????????????????????????????????????
?  Complete mesh wire-up finished                              ?
?  Secret: korenet-secrets | Bus: korenet-servicebus-premium           ?
?  Report: output/complete_mesh_wire_report.json               ?
????????????????????????????????????????????????????????????????
"@ -ForegroundColor Green
