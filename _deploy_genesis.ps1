# KoreNation Genesis Module — ACR Build + AKS Deploy
# Image: korenetsacr.azurecr.io/korenet/genesis:7.7.7
# Namespace: korenet
# Deploys: korenet-genesis Deployment + Service

$ErrorActionPreference = "Stop"
$Registry  = "korenetsacr"
$Image     = "korenet/genesis"
$Tag       = "7.7.7"
$Namespace = "korenet"

# Ensure Azure CLI is on PATH
$azCliWbin = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin"
if ($env:PATH -notlike "*$azCliWbin*") {
    $env:PATH = "$azCliWbin;$env:PATH"
}

Write-Host "===========================================================] " -ForegroundColor Cyan
Write-Host "  KORENET GENESIS - ACR BUILD + AKS DEPLOY" -ForegroundColor Cyan
Write-Host "  Image : $Registry.azurecr.io/$Image`:$Tag" -ForegroundColor Cyan
Write-Host "===========================================================" -ForegroundColor Cyan

# ── 1. ACR Build ─────────────────────────────────────────────────────────────
Write-Host "`n[1/4] Building image via ACR..." -ForegroundColor Yellow
az acr build `
    --registry $Registry `
    --image "$Image`:$Tag" `
    --file "KoreNation.Genesis.Module/Dockerfile" `
    . 2>&1

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] ACR build failed (exit $LASTEXITCODE)" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] ACR build complete: $Registry.azurecr.io/$Image`:$Tag" -ForegroundColor Green

# ── 2. Ensure namespace exists ────────────────────────────────────────────────
Write-Host "`n[2/4] Ensuring namespace '$Namespace' exists..." -ForegroundColor Yellow
kubectl get namespace $Namespace 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    kubectl create namespace $Namespace
}
Write-Host "[OK] Namespace: $Namespace" -ForegroundColor Green

# ── 3. Apply manifests ────────────────────────────────────────────────────────
Write-Host "`n[3/4] Applying Kubernetes manifests..." -ForegroundColor Yellow

kubectl apply -f k8s/korenet-genesis-deployment.yaml
if ($LASTEXITCODE -ne 0) { Write-Host "[ERROR] Deployment apply failed" -ForegroundColor Red; exit 1 }

kubectl apply -f k8s/korenet-genesis-service.yaml
if ($LASTEXITCODE -ne 0) { Write-Host "[ERROR] Service apply failed" -ForegroundColor Red; exit 1 }

Write-Host "[OK] Manifests applied" -ForegroundColor Green

# ── 4. Rollout status ─────────────────────────────────────────────────────────
Write-Host "`n[4/4] Waiting for rollout..." -ForegroundColor Yellow
kubectl rollout status deployment/korenet-genesis -n $Namespace --timeout=120s
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Rollout did not complete within timeout" -ForegroundColor Red
    Write-Host "Pods:" -ForegroundColor Yellow
    kubectl get pods -n $Namespace -l app=korenet-genesis
    Write-Host "Events:" -ForegroundColor Yellow
    kubectl describe deployment korenet-genesis -n $Namespace | Select-String -Pattern "Warning|Error|Failed" | Select-Object -Last 20
    exit 1
}

Write-Host "`n===========================================================" -ForegroundColor Green
Write-Host "  GENESIS DEPLOYED OK" -ForegroundColor Green
Write-Host "  $Registry.azurecr.io/$Image`:$Tag" -ForegroundColor Green
Write-Host "===========================================================" -ForegroundColor Green

kubectl get pods -n $Namespace -l app=korenet-genesis
