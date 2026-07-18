#Requires -Version 7.0
<#
.SYNOPSIS
  Build fleet-readiness images in ACR, roll out API + Teams, re-run assessment.
.PARAMETER SkipBuild
  Skip ACR build (use when images already pushed).
.PARAMETER ImageTag
  Tag for korenet/api and msteams-notification images.
.PARAMETER ApiDeployment
  Kubernetes deployment name for the public API (default: korenet-api).
.PARAMETER TeamsDeployment
  Kubernetes deployment for Teams bot heartbeats (default: msteams-notification).
#>
[CmdletBinding()]
param(
    [switch]$SkipBuild,
    [string]$ImageTag = "77.7.39-fleet",
    [string]$ApiDeployment = 'korenet-api',
    [string]$TeamsDeployment = 'msteams-notification',
    [string]$AcrName = 'korenetsacr',
    [string]$Namespace = 'default',
    [switch]$AssessOnly
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

function Invoke-Assess {
    & (Join-Path $PSScriptRoot 'Assess-FleetReadiness.ps1') -ExecuteDryRun
}

if ($AssessOnly) {
    Invoke-Assess
    return
}

if (-not $SkipBuild) {
    Write-Host "`n=== ACR build: KoreNet.API ===" -ForegroundColor Cyan
    az acr build --registry $AcrName --image "korenet-api:$ImageTag" --file KoreNet.API/Dockerfile .
    if ($LASTEXITCODE -ne 0) { throw "API ACR build failed" }

    Write-Host "`n=== ACR build: MSTeamsNotification ===" -ForegroundColor Cyan
    az acr build --registry $AcrName --image "msteams-notification:$ImageTag" --file MSTeamsNotification.Module/Dockerfile .
    if ($LASTEXITCODE -ne 0) { throw "Teams ACR build failed" }
}

$apiImage = "$AcrName.azurecr.io/korenet-api:$ImageTag"
$teamsImage = "$AcrName.azurecr.io/msteams-notification:$ImageTag"

Write-Host "`n=== Rollout API (korenet-korenet-api + korenet-api) ===" -ForegroundColor Cyan
foreach ($deployName in @('korenet-korenet-api', $ApiDeployment)) {
    $exists = kubectl get deploy $deployName -n $Namespace -o name 2>$null
    if (-not $exists) { continue }
    kubectl set image "deployment/$deployName" -n $Namespace "*=$apiImage"
    kubectl set env "deployment/$deployName" -n $Namespace `
        "Fleet__GovernanceProbeKey=sovereign-fleet-readiness" `
        "Fleet__ExpectedAgentCount=43" `
        "Fleet__HeartbeatStaleSeconds=300" `
        "Fleet__TeamsBotHealthUrl=http://msteams-notification.default.svc.cluster.local:8080/health" `
        "Fleet__ApiHealthUrl=http://127.0.0.1:8080/health"
    if ($deployName -eq $ApiDeployment) {
        kubectl scale "deployment/$deployName" -n $Namespace --replicas=1 2>$null
    }
    kubectl rollout status "deployment/$deployName" -n $Namespace --timeout=600s
}

Write-Host "`n=== Rollout Teams ($TeamsDeployment) ===" -ForegroundColor Cyan
kubectl set image "deployment/$TeamsDeployment" -n $Namespace "*=$teamsImage"
kubectl set env "deployment/$TeamsDeployment" -n $Namespace `
    --from=secret/koreconfigsa `
    REDIS_CONNECTION_STRING=REDIS_CONNECTION_STRING `
    ConnectionStrings__Redis=ConnectionStrings__Redis
kubectl set env "deployment/$TeamsDeployment" -n $Namespace `
    "Fleet__ApiBaseUrl=http://korenet-api:8080" `
    "Fleet__HeartbeatReporterEnabled=true" `
    "Fleet__HeartbeatIntervalSeconds=120"
kubectl rollout status "deployment/$TeamsDeployment" -n $Namespace --timeout=600s

Write-Host "`n=== Sync teams.korenet.cloud bridge endpoints ===" -ForegroundColor Cyan
& (Join-Path $root 'k8s/Sync-TeamsIntegrationBridge.ps1')

Write-Host "`n=== Post-deploy assessment ===" -ForegroundColor Cyan
Start-Sleep -Seconds 15
Invoke-Assess
