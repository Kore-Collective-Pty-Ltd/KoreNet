#Requires -Version 7.0
# Fast-path deploy: portals/dashboards/modules first, then API.
$ErrorActionPreference = 'Stop'
$Tag = 'full-deploy-20260608'
$Reg = 'korenetsacr'
$Ns = 'default'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

$fastBuilds = @(
    @{ Image = 'admin-portal'; File = 'services/admin-portal/Dockerfile.acr' },
    @{ Image = 'banking-portal'; File = 'services/banking-portal/Dockerfile' },
    @{ Image = 'crm-portal'; File = 'services/crm-portal/Dockerfile.acr' },
    @{ Image = 'treasury'; File = 'Treasury.Module/Dockerfile' },
    @{ Image = 'koresettlement'; File = 'KoreSettlement.Module/Dockerfile' },
    @{ Image = 'bank-dashboard'; File = 'services/bank-dashboard/Dockerfile' },
    @{ Image = 'treasury-dashboard'; File = 'services/treasury-dashboard/Dockerfile' },
    @{ Image = 'settlements-dashboard'; File = 'services/settlements-dashboard/Dockerfile' },
    @{ Image = 'korenet/korenet-infrastructure-fastapi'; File = 'korenet_infrastructure/api/Dockerfile' }
)

foreach ($b in $fastBuilds) {
    Write-Host "`n=== ACR build $($b.Image):$Tag ===" -ForegroundColor Cyan
    az acr build --registry $Reg --image "$($b.Image):$Tag" --file $b.File .
    if ($LASTEXITCODE -ne 0) { throw "ACR build failed: $($b.Image)" }
}

Write-Host "`n=== Cluster patches ===" -ForegroundColor Cyan
kubectl create configmap korenet-admin-portal-config `
    --from-file=config.json=_cluster_patches/admin-portal-config.json `
    -n $Ns --dry-run=client -o yaml | kubectl apply -f -
kubectl patch deployment bank-dashboard -n $Ns --type=json --patch-file '_cluster_patches/bank-dashboard-m365-env.json' 2>$null
kubectl patch deployment settlement-module-settlement -n $Ns --type=json --patch-file '_cluster_patches/settlement-module-servicebus-env.json' 2>$null

$rollouts = @(
    @{ Dep = 'korenet-admin-portal'; Container = 'admin-portal'; Image = "korenetsacr.azurecr.io/admin-portal:$Tag" },
    @{ Dep = 'korenet-banking'; Container = 'banking'; Image = "korenetsacr.azurecr.io/banking-portal:$Tag" },
    @{ Dep = 'crm-portal'; Container = 'crm-portal'; Image = "korenetsacr.azurecr.io/crm-portal:$Tag" },
    @{ Dep = 'treasury'; Container = 'treasury'; Image = "korenetsacr.azurecr.io/treasury:$Tag" },
    @{ Dep = 'koresettlement'; Container = 'koresettlement'; Image = "korenetsacr.azurecr.io/koresettlement:$Tag" },
    @{ Dep = 'bank-dashboard'; Container = 'bank-dashboard'; Image = "korenetsacr.azurecr.io/bank-dashboard:$Tag" },
    @{ Dep = 'treasury-dashboard'; Container = 'treasury-dashboard'; Image = "korenetsacr.azurecr.io/treasury-dashboard:$Tag" },
    @{ Dep = 'settlements-dashboard'; Container = 'settlements-dashboard'; Image = "korenetsacr.azurecr.io/settlements-dashboard:$Tag" },
    @{ Dep = 'korenet-infrastructure-fastapi'; Container = 'korenet-infrastructure-fastapi'; Image = "korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:$Tag" }
)

Write-Host "`n=== Rollouts (fast path) ===" -ForegroundColor Cyan
foreach ($r in $rollouts) {
    kubectl set image "deployment/$($r.Dep)" "$($r.Container)=$($r.Image)" -n $Ns
}
foreach ($r in $rollouts) {
    kubectl rollout status "deployment/$($r.Dep)" -n $Ns --timeout=600s
}

Write-Host "`n=== ACR build korenet-api + korenet/api:$Tag ===" -ForegroundColor Cyan
az acr build --registry $Reg --image "korenet-api:$Tag" --file KoreNet.API/Dockerfile .
if ($LASTEXITCODE -ne 0) { throw 'korenet-api build failed' }
az acr build --registry $Reg --image "korenet/api:$Tag" --file KoreNet.API/Dockerfile .
if ($LASTEXITCODE -ne 0) { throw 'korenet/api build failed' }

$apiRollouts = @(
    @{ Dep = 'korenet-api'; Container = 'korenet-api'; Image = "korenetsacr.azurecr.io/korenet-api:$Tag" },
    @{ Dep = 'settlement-module-settlement'; Container = 'settlement-module'; Image = "korenetsacr.azurecr.io/korenet/api:$Tag" }
)
foreach ($r in $apiRollouts) {
    kubectl set image "deployment/$($r.Dep)" "$($r.Container)=$($r.Image)" -n $Ns
}
foreach ($r in $apiRollouts) {
    kubectl rollout status "deployment/$($r.Dep)" -n $Ns --timeout=600s
}

Write-Host "`n=== Health checks ===" -ForegroundColor Cyan
@(
    'https://api.korenet.cloud/health',
    'https://adminportal.korenet.cloud/health',
    'https://banking.korenet.cloud/health',
    'https://crm.korenet.cloud/health',
    'https://payments.korenet.cloud/health',
    'https://treasury.korenet.cloud/health',
    'https://settlements.korenet.cloud/health'
) | ForEach-Object {
    try { $c = (Invoke-WebRequest -Uri $_ -UseBasicParsing -TimeoutSec 30).StatusCode } catch { $c = $_.Exception.Response.StatusCode.value__ }
    Write-Host "$_ -> $c"
}
Write-Host "`nFast-path deploy complete: $Tag" -ForegroundColor Green
