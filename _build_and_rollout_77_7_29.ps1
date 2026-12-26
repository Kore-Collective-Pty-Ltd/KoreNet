#!/usr/bin/env pwsh
# _build_and_rollout_77_7_29.ps1
# Builds korenetsacr.azurecr.io/korenet-api:77.7.29 via ACR, then rolls it out to all affected deployments.
#
# Changes included in 77.7.29:
#   1. EncryptionService: AddScoped → AddSingleton (fixes PCEL key-churn on every Service Bus cycle)
#   2. LICK auth bypass for /api/v1/korechain/rails/* (fixes HTTP 401 on internal rails calls)
#
# Usage: .\._build_and_rollout_77_7_29.ps1
# Requirements: az CLI authenticated, kubectl configured against korenet AKS cluster.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$tag      = "77.7.29"
$registry = "korenetsacr"
$image    = "korenetsacr.azurecr.io/korenet-api"
$ns       = "default"

Write-Host "=== Building $registry.azurecr.io/$image`:$tag ===" -ForegroundColor Cyan
Write-Host "Changes in this build:" -ForegroundColor Yellow
Write-Host "  * Common.Fabric/DependencyInjection.cs: EncryptionService AddScoped→AddSingleton" -ForegroundColor White
Write-Host "  * KoreNet.API/Program.cs: LICK bypass for /api/v1/korechain/rails/*" -ForegroundColor White
Write-Host ""

# ─── 1. ACR build ────────────────────────────────────────────────────────────
Write-Host "[1/4] Starting ACR build (this takes ~10-15 min)..." -ForegroundColor DarkCyan
$buildLog = "_acr_build_77_7_29.txt"
az acr build `
    --registry $registry `
    --image "$image`:$tag" `
    --image "$image`:latest" `
    -f KoreNet.API/Dockerfile `
    . `
    2>&1 | Tee-Object -FilePath $buildLog

if ($LASTEXITCODE -ne 0) {
    Write-Error "ACR build failed. Check $buildLog for details."
    exit 1
}
Write-Host "✅ Build succeeded — $registry.azurecr.io/$image`:$tag" -ForegroundColor Green
Write-Host ""

# ─── 2. Patch korenet-secrets (encryption key) ───────────────────────────────
Write-Host "[2/4] Patching korenet-secrets with stable encryption key..." -ForegroundColor DarkCyan
& ".\._patch_korenet_secrets.ps1"
Write-Host ""

# ─── 3. Roll out new image to cluster ────────────────────────────────────────
Write-Host "[3/4] Rolling out $image`:$tag to cluster..." -ForegroundColor DarkCyan
$fullImage = "$registry.azurecr.io/$image`:$tag"

# Update the korenet-api deployment (main API)
$deployments = @(
    "korenet-api",
    "kore-orch",
    "fabric-data"
)

foreach ($d in $deployments) {
    Write-Host "  Checking deployment $d ..." -ForegroundColor DarkGray
    $exists = kubectl get deployment $d -n $ns --ignore-not-found -o name 2>&1
    if ($exists) {
        Write-Host "  Rolling out $d → $fullImage" -ForegroundColor Yellow
        kubectl set image deployment/$d "*=$fullImage" -n $ns
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "  kubectl set image failed for $d — skipping"
        }
    } else {
        Write-Host "  Deployment $d not found in $ns — skipping" -ForegroundColor DarkGray
    }
}

# Apply updated benjii manifest (RabbitMQ → ServiceBus fix)
Write-Host "  Applying updated benjii manifest..." -ForegroundColor Yellow
kubectl apply -f _manifests/benjii.yaml -n $ns
if ($LASTEXITCODE -ne 0) {
    Write-Warning "  kubectl apply benjii.yaml failed — check manifest"
}

Write-Host ""

# ─── 4. Wait for rollouts ────────────────────────────────────────────────────
Write-Host "[4/4] Waiting for rollouts to complete (timeout 5m each)..." -ForegroundColor DarkCyan
foreach ($d in $deployments) {
    $exists = kubectl get deployment $d -n $ns --ignore-not-found -o name 2>&1
    if ($exists) {
        Write-Host "  Waiting on $d ..." -ForegroundColor DarkGray
        kubectl rollout status deployment/$d -n $ns --timeout=300s
    }
}

Write-Host ""
Write-Host "=== Rollout complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Post-rollout checks:" -ForegroundColor Cyan
Write-Host "  kubectl get pods -n $ns -l app=korenet-api" -ForegroundColor White
Write-Host "  kubectl get pods -n $ns -l app=kore-orch" -ForegroundColor White
Write-Host "  kubectl get pods -n $ns -l app=fabric-data" -ForegroundColor White
Write-Host "  kubectl get pods -n $ns -l app.kubernetes.io/name=benjii" -ForegroundColor White
Write-Host ""
Write-Host "Watch kore-orch for settlement activity resuming:" -ForegroundColor Cyan
Write-Host "  kubectl logs -f deployment/kore-orch -n $ns --tail=50" -ForegroundColor White
