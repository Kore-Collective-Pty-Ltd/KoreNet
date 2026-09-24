#Requires -Version 7.0
<#
.SYNOPSIS
  Full fleet sovereign stack: build API, deploy cluster, sync manifests, cross-integrate, validate, seed heartbeats, publish Teams agents.
.PARAMETER ImageTag
  ACR tag for korenet-api image.
.PARAMETER SkipBuild
  Skip ACR build when image already exists.
.PARAMETER SkipTeamsPublish
  Skip Graph Teams catalog publish (requires interactive MFA).
#>
[CmdletBinding()]
param(
    [string]$ImageTag = "fleet-sovereign-$(Get-Date -Format 'yyyyMMdd')",
    [switch]$SkipBuild,
    [switch]$SkipTeamsPublish,
    [string]$ApiDeployment = 'korenet-korenet-api',
    [string]$AcrName = 'korenetsacr',
    [string]$Namespace = 'default',
    [string]$ApiBaseUrl = 'https://api.korenet.cloud'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

function Invoke-FleetApi($Method, $Path, $Body = $null) {
    $uri = "$ApiBaseUrl$Path"
    $headers = @{
        'X-Correlation-Id'   = "FLEET-SOV-DEPLOY-$(Get-Date -Format 'yyyyMMddHHmmss')"
        'X-Governance-Probe' = 'sovereign-fleet-readiness'
    }
    if ($Body) {
        return Invoke-RestMethod -Method $Method -Uri $uri -Headers $headers -Body ($Body | ConvertTo-Json) -ContentType 'application/json' -TimeoutSec 120
    }
    return Invoke-RestMethod -Method $Method -Uri $uri -Headers $headers -TimeoutSec 120
}

Write-Host "`n=== 1. Build & deploy KoreNet.API ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'Deploy-FleetReadiness.ps1') -ImageTag $ImageTag -SkipBuild:$SkipBuild -ApiDeployment $ApiDeployment

Write-Host "`n=== 2. Sync fleet manifests + registry to cluster ===" -ForegroundColor Cyan
$syncScript = Join-Path $PSScriptRoot 'Sync-FleetAgentManifestsToCluster.ps1'
if (Test-Path $syncScript) {
    & $syncScript
} else {
    Write-Warning "Sync-FleetAgentManifestsToCluster.ps1 not found [byte 0x97] skipping manifest sync"
}

Write-Host "`n=== 3. Sovereign stack monitor (live probes) ===" -ForegroundColor Cyan
try {
    $monitor = Invoke-FleetApi GET '/api/v1/fleet/sovereign/monitor'
    Write-Host "  Status: $($monitor.overallStatus) | Agents: $($monitor.registeredAgents) | Heartbeats: $($monitor.heartbeatSeenAgents)" -ForegroundColor Green
} catch {
    Write-Warning "Monitor probe failed (API may still be rolling out): $($_.Exception.Message)"
}

Write-Host "`n=== 4. Sovereign stack deploy (authenticated) ===" -ForegroundColor Cyan
$bearer = $null
if (Get-Command az -ErrorAction SilentlyContinue) {
    $bearer = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv 2>$null
    if (-not $bearer) {
        $bearer = az keyvault secret show --vault-name koreconfigsa --name SENTINEL-BEARER --query value -o tsv 2>$null
    }
}
$deployHeaders = @{
    'X-Correlation-Id'   = "FLEET-SOV-DEPLOY-$(Get-Date -Format 'yyyyMMddHHmmss')"
    'X-Governance-Probe' = 'sovereign-fleet-readiness'
    'Content-Type'       = 'application/json'
}
if ($bearer) { $deployHeaders['Authorization'] = "Bearer $bearer" }
try {
    $deployBody = @{
        entityId                  = 'fleet-sovereign-global'
        includeOmegaOrchestration = $true
        includeControlPlanes      = $true
        includeCopilotAgents      = $true
        failClosed                = $false
    }
    $deploy = Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/fleet/sovereign/deploy" -Headers $deployHeaders -Body ($deployBody | ConvertTo-Json) -TimeoutSec 180
    Write-Host "  Deploy: success=$($deploy.success) operation=$($deploy.operation) targets=$($deploy.targetsSucceeded)/$($deploy.targetsProcessed)" -ForegroundColor Green
} catch {
    Write-Warning "Sovereign deploy POST failed: $($_.Exception.Message)"
}

Write-Host "`n=== 5. Seed fleet heartbeats ===" -ForegroundColor Cyan
$seedScript = Join-Path $PSScriptRoot 'Seed-FleetHeartbeats.ps1'
if (Test-Path $seedScript) {
    & $seedScript
}

if (-not $SkipTeamsPublish) {
    Write-Host "`n=== 6. Publish Teams / Copilot agents ===" -ForegroundColor Cyan
    $pubScript = Join-Path $PSScriptRoot 'Publish-AndEnable-FleetAgents.ps1'
    if (Test-Path $pubScript) {
        & $pubScript
    }
}

Write-Host "`n=== 7. Final readiness assessment ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'Assess-FleetReadiness.ps1') -ExecuteDryRun

Write-Host "`nDone. Image tag: $ImageTag | API deployment: $ApiDeployment" -ForegroundColor Green
