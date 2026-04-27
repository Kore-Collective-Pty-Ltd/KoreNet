# ACR Build + Import Script — Run this when network/DNS resolves
# Builds: uv:77.7.7, korenet/global-sync:77.7.7, korenet/ledger:77.7.7
# Imports: api:77.7.7, korenet-api:77.7.7, watchdog:77.7.7 (aliases)

$ErrorActionPreference = "Continue"
$Registry = "korenetsacr"

Write-Host "[ACR] Starting builds and imports..."

# ── 1. Build uv:77.7.7 ────────────────────────────────────────────────────────
Write-Host "[BUILD] uv:77.7.7"
az acr build --registry $Registry --image "uv:77.7.7" `
    -f korenet_infrastructure/uv/Dockerfile `
    korenet_infrastructure/uv/ 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] uv:77.7.7 build failed (exit $LASTEXITCODE)"
} else {
    Write-Host "[OK] uv:77.7.7 built"
}

# ── 2. Build korenet/global-sync:77.7.7 ──────────────────────────────────────
Write-Host "[BUILD] korenet/global-sync:77.7.7"
az acr build --registry $Registry --image "korenet/global-sync:77.7.7" `
    -f korenet_infrastructure/global_sync/Dockerfile `
    korenet_infrastructure/global_sync/ 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] korenet/global-sync:77.7.7 build failed (exit $LASTEXITCODE)"
} else {
    Write-Host "[OK] korenet/global-sync:77.7.7 built"
}

# ── 3. Build korenet/ledger:77.7.7 ───────────────────────────────────────────
Write-Host "[BUILD] korenet/ledger:77.7.7 (KoreLedger.Service)"
az acr build --registry $Registry --image "korenet/ledger:77.7.7" `
    -f KoreEcoSystem/repos/KoreLedger/src/KoreLedger.Service/Dockerfile `
    . 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] korenet/ledger:77.7.7 build failed (exit $LASTEXITCODE)"
} else {
    Write-Host "[OK] korenet/ledger:77.7.7 built"
}

# ── 4. Import alias: api:77.7.7 ──────────────────────────────────────────────
Write-Host "[IMPORT] api:77.7.7 from korenet/api:77.7.7"
az acr import --name $Registry `
    --source "korenetsacr.azurecr.io/korenet/api:77.7.7" `
    --image "api:77.7.7" --force 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] api:77.7.7 import failed"
} else {
    Write-Host "[OK] api:77.7.7 imported"
}

# ── 5. Import alias: korenet-api:77.7.7 ──────────────────────────────────────
Write-Host "[IMPORT] korenet-api:77.7.7 from korenet/api:77.7.7"
az acr import --name $Registry `
    --source "korenetsacr.azurecr.io/korenet/api:77.7.7" `
    --image "korenet-api:77.7.7" --force 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] korenet-api:77.7.7 import failed"
} else {
    Write-Host "[OK] korenet-api:77.7.7 imported"
}

# ── 6. Import alias: watchdog:77.7.7 ─────────────────────────────────────────
Write-Host "[IMPORT] watchdog:77.7.7 from korenet/watchdog:77.7.7"
az acr import --name $Registry `
    --source "korenetsacr.azurecr.io/korenet/watchdog:77.7.7" `
    --image "watchdog:77.7.7" --force 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] watchdog:77.7.7 import failed"
} else {
    Write-Host "[OK] watchdog:77.7.7 imported"
}

# ── 7. Import alias: ledger-truth:77.7.7 ─────────────────────────────────────
Write-Host "[IMPORT] ledger-truth:77.7.7 from korenet-ledgertruth:77.7.7"
az acr import --name $Registry `
    --source "korenetsacr.azurecr.io/korenet-ledgertruth:77.7.7" `
    --image "ledger-truth:77.7.7" --force 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] ledger-truth:77.7.7 import failed"
} else {
    Write-Host "[OK] ledger-truth:77.7.7 imported"
}

Write-Host ""
Write-Host "[ACR] All done. Now update deployments:"
Write-Host "  kubectl -n korenet set image deployment/korenet-akskoreneet-uv uv=korenetsacr.azurecr.io/uv:77.7.7"
Write-Host "  kubectl -n korenet set image deployment/korenet-akskoreneet-watchdog watchdog=korenetsacr.azurecr.io/watchdog:77.7.7"
Write-Host "  kubectl -n korenet set image deployment/korenet-akskoreneet-ledger-truth ledger-truth=korenetsacr.azurecr.io/ledger-truth:77.7.7"
Write-Host "  kubectl -n korenet apply -f korenet_infrastructure/global_sync/k8s-deployment.yaml"
Write-Host "  kubectl -n korenet set image deployment/korenet-akskoreneet-ledger-layers ledger-layers=korenetsacr.azurecr.io/korenet/ledger-layers:77.7.7"
