#Requires -Version 7.0
param(
    [string]$Registry = 'korenetsacr',
    [string]$Tag = '77.7.7',
    [string]$Namespace = 'default',
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root
$image = "$Registry.azurecr.io/sentinel-enforce:$Tag"

if (-not $SkipBuild) {
    az acr build --registry $Registry --image "sentinel-enforce:$Tag" --file src/KoreNet.SentinelEnforce/Dockerfile .
    if ($LASTEXITCODE -ne 0) { throw "ACR build failed: $image" }
}

kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-default-deployment.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-service.yaml')
kubectl scale deployment/korenet-sentinel-enforce -n $Namespace --replicas=1
kubectl rollout status deployment/korenet-sentinel-enforce -n $Namespace --timeout=300s
Write-Host "Rollout complete: $image" -ForegroundColor Green
