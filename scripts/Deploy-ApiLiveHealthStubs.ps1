#Requires -Version 7.0
<#
.SYNOPSIS
  Build and roll out API live-health + FastAPI + sentinel-enforce for fix/api-live-health-stubs.
#>
[CmdletBinding()]
param(
    [string]$ImageTag = '',
    [switch]$SkipBuild,
    [string]$AcrName = 'korenetsacr',
    [string]$Namespace = 'default'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

if (-not $ImageTag) {
    $ImageTag = (git rev-parse --short HEAD).Trim()
}
$Tag = "api-live-health-$ImageTag"

Write-Host "`n=== Deploy tag: $Tag ===" -ForegroundColor Cyan

if (-not $SkipBuild) {
    $builds = @(
        @{ Repo = 'korenet-api'; File = 'KoreNet.API/Dockerfile' },
        @{ Repo = 'korenet/api'; File = 'KoreNet.API/Dockerfile' },
        @{ Repo = 'korenet/korenet-infrastructure-fastapi'; File = 'korenet_infrastructure/api/Dockerfile' },
        @{ Repo = 'sentinel-enforce'; File = 'src/KoreNet.SentinelEnforce/Dockerfile' }
    )
    foreach ($b in $builds) {
        Write-Host "`n=== ACR build $($b.Repo):$Tag ===" -ForegroundColor Cyan
        az acr build --registry $AcrName --image "$($b.Repo):$Tag" --file $b.File .
        if ($LASTEXITCODE -ne 0) { throw "ACR build failed: $($b.Repo)" }
    }
}

$apiImage = "$AcrName.azurecr.io/korenet-api:$Tag"
$fastapiImage = "$AcrName.azurecr.io/korenet/korenet-infrastructure-fastapi:$Tag"
$sentinelImage = "$AcrName.azurecr.io/sentinel-enforce:$Tag"

Write-Host "`n=== Apply sentinel manifests ===" -ForegroundColor Cyan
kubectl apply -f (Join-Path $root 'deploy/k8s/sentinel/sentinel-enforce-service.yaml')
kubectl apply -f (Join-Path $root 'deploy/k8s/sentinel/sentinel-enforce-default-deployment.yaml')
kubectl apply -f (Join-Path $root 'deploy/k8s/sentinel/sentinel-enforce-ingress.yaml')
kubectl apply -f (Join-Path $root 'deploy/k8s/sentinel/sentinel-enforce-endpoints-bridge.yaml')
& (Join-Path $root 'deploy/k8s/sentinel/Sync-SentinelEnforceBridge.ps1')
kubectl set image deployment/korenet-sentinel-enforce sentinel-enforce=$sentinelImage -n $Namespace
kubectl scale deployment/korenet-sentinel-enforce -n $Namespace --replicas=0

Write-Host "`n=== Rollout API ===" -ForegroundColor Cyan
foreach ($dep in @('korenet-api', 'korenet-korenet-api')) {
    if (kubectl get deployment $dep -n $Namespace 2>$null) {
        kubectl set image "deployment/$dep" "*=$apiImage" -n $Namespace
        kubectl rollout status "deployment/$dep" -n $Namespace --timeout=600s
    }
}

Write-Host "`n=== Rollout FastAPI ===" -ForegroundColor Cyan
kubectl set image deployment/korenet-infrastructure-fastapi korenet-infrastructure-fastapi=$fastapiImage -n $Namespace
kubectl rollout status deployment/korenet-infrastructure-fastapi -n $Namespace --timeout=600s

Write-Host "`n=== Ingress pass ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'apply-fleet-ingress-pass.ps1') -Namespace $Namespace

Write-Host "`n=== Sentinel repair + probes ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'repair_and_probe_sentinel_readiness.ps1') -SkipRollout

Write-Host "`nDeploy complete: $Tag" -ForegroundColor Green
