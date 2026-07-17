#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
$Tag = 'full-deploy-20260608'
$Reg = 'korenetsacr'
$Ns = 'default'
$Branch = 'wip/post-pr4990-followup-20260603'
$GitSrc = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git#$Branch"

$builds = @(
    @{ Image = 'admin-portal'; File = 'services/admin-portal/Dockerfile.acr' },
    @{ Image = 'banking-portal'; File = 'services/banking-portal/Dockerfile' },
    @{ Image = 'crm-portal'; File = 'services/crm-portal/Dockerfile.acr' },
    @{ Image = 'treasury'; File = 'Treasury.Module/Dockerfile' },
    @{ Image = 'koresettlement'; File = 'KoreSettlement.Module/Dockerfile' },
    @{ Image = 'bank-dashboard'; File = 'services/bank-dashboard/Dockerfile' },
    @{ Image = 'treasury-dashboard'; File = 'services/treasury-dashboard/Dockerfile' },
    @{ Image = 'settlements-dashboard'; File = 'services/settlements-dashboard/Dockerfile' },
    @{ Image = 'korenet/korenet-infrastructure-fastapi'; File = 'korenet_infrastructure/api/Dockerfile' },
    @{ Image = 'korenet-api'; File = 'KoreNet.API/Dockerfile' },
    @{ Image = 'korenet/api'; File = 'KoreNet.API/Dockerfile' }
)

foreach ($b in $builds) {
    Write-Host "`n=== ACR build $($b.Image):$Tag (git) ===" -ForegroundColor Cyan
    az acr build --registry $Reg --image "$($b.Image):$Tag" --file $b.File $GitSrc
    if ($LASTEXITCODE -ne 0) { throw "Build failed: $($b.Image)" }
}

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

kubectl create configmap korenet-admin-portal-config `
    --from-file=config.json=_cluster_patches/admin-portal-config.json `
    -n $Ns --dry-run=client -o yaml | kubectl apply -f -
kubectl patch deployment bank-dashboard -n $Ns --type=json --patch-file '_cluster_patches/bank-dashboard-m365-env.json' 2>$null
kubectl patch deployment settlement-module-settlement -n $Ns --type=json --patch-file '_cluster_patches/settlement-module-servicebus-env.json' 2>$null

$rollouts = @(
    @{ Dep = 'korenet-api'; Container = 'korenet-api'; Image = "korenetsacr.azurecr.io/korenet-api:$Tag" },
    @{ Dep = 'korenet-admin-portal'; Container = 'admin-portal'; Image = "korenetsacr.azurecr.io/admin-portal:$Tag" },
    @{ Dep = 'korenet-banking'; Container = 'banking'; Image = "korenetsacr.azurecr.io/banking-portal:$Tag" },
    @{ Dep = 'crm-portal'; Container = 'crm-portal'; Image = "korenetsacr.azurecr.io/crm-portal:$Tag" },
    @{ Dep = 'treasury'; Container = 'treasury'; Image = "korenetsacr.azurecr.io/treasury:$Tag" },
    @{ Dep = 'koresettlement'; Container = 'koresettlement'; Image = "korenetsacr.azurecr.io/koresettlement:$Tag" },
    @{ Dep = 'bank-dashboard'; Container = 'bank-dashboard'; Image = "korenetsacr.azurecr.io/bank-dashboard:$Tag" },
    @{ Dep = 'treasury-dashboard'; Container = 'treasury-dashboard'; Image = "korenetsacr.azurecr.io/treasury-dashboard:$Tag" },
    @{ Dep = 'settlements-dashboard'; Container = 'settlements-dashboard'; Image = "korenetsacr.azurecr.io/settlements-dashboard:$Tag" },
    @{ Dep = 'korenet-infrastructure-fastapi'; Container = 'korenet-infrastructure-fastapi'; Image = "korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:$Tag" },
    @{ Dep = 'settlement-module-settlement'; Container = 'settlement-module'; Image = "korenetsacr.azurecr.io/korenet/api:$Tag" }
)

foreach ($r in $rollouts) {
    kubectl set image "deployment/$($r.Dep)" "$($r.Container)=$($r.Image)" -n $Ns
}
foreach ($r in $rollouts) {
    kubectl rollout status "deployment/$($r.Dep)" -n $Ns --timeout=600s
}

Write-Host "`nDeploy complete: $Tag" -ForegroundColor Green
