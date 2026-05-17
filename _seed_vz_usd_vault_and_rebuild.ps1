#!/usr/bin/env pwsh
# _seed_vz_usd_vault_and_rebuild.ps1
#
# Two-phase live fix for INTERNAL_ERROR from PrepareReservationAsync on VZ-USD-VAULT:
#   Phase 1: Seed VZ-USD-VAULT into korenet_fabric Vaults + VaultBalances RIGHT NOW
#            using psql so the reservation service unblocks immediately without
#            waiting for a new image rollout.
#   Phase 2: Build korenet/api:77.7.14 (contains improved SeedVaultBalanceIfAbsentAsync
#            diagnostic logging), push to ACR, then roll the korenet-api deployment.

$ErrorActionPreference = "Stop"

$Registry    = "korenetsacr"
$ImageTag    = "77.7.14"
$Image       = "korenet/api:$ImageTag"
$Deployment  = "korenet-api"
$Container   = "korenet-api"
$Namespace   = "default"

$PgHost      = "korenetprog.postgres.database.azure.com"
$PgDb        = "korenet_fabric"
$PgUser      = "bryanadmin"
$PgPassword  = 'S!exy!@#12345'

# ─────────────────────────────────────────────────────────────────────────────
# Phase 1 — Seed VZ-USD-VAULT directly into FabricDb
# ─────────────────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Phase 1: Seeding VZ-USD-VAULT into FabricDb ===" -ForegroundColor Cyan

$seedSql = @'
BEGIN;

-- 1. Insert VZ-USD-VAULT into Vaults (no-op if already present)
INSERT INTO "Vaults" (
    "Id", "OwnerId", "Balance", "EncryptedOwnerId",
    "VaultType", "OrganizationType", "IsPayLockXVault",
    "MultiSigThreshold", "AuthorizedSigners",
    "WeeklyLimit", "DailyLimit", "PerTxLimit",
    "CallableInsuranceBondId", "RegulatoryComplianceLevel",
    "EnableInfinityFeatures", "EnableDrawdownManagement",
    "EnableImmediateSettlement", "Custodian",
    "IntegrationTags", "CreatedAt", "LastModified",
    "IsLocked", "Currency", "VaultName",
    "PairedWallets", "IssuedCards"
)
VALUES (
    'VZ-USD-VAULT', 'vector-zulu', 50000000000, '',
    1, 0, FALSE,
    1, '{}',
    1000000, 200000, 100000,
    '', '',
    FALSE, FALSE,
    FALSE, '',
    '{}', NOW(), NOW(),
    FALSE, 'USD', 'Vector Zulu USD Vault',
    '{}', '{}'
)
ON CONFLICT ("Id") DO NOTHING;

-- 2. Seed VaultBalances from the Vaults row we just inserted
INSERT INTO "VaultBalances" ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT "Id",
       "Currency",
       GREATEST(CAST("Balance" AS numeric(18,2)), 0),
       0,
       NOW()
FROM "Vaults"
WHERE "Id" = 'VZ-USD-VAULT'
ON CONFLICT ("VaultId") DO NOTHING;

COMMIT;

-- Verify
SELECT 'Vaults' AS tbl, "Id", "Currency", "Balance"
FROM "Vaults" WHERE "Id" = 'VZ-USD-VAULT'
UNION ALL
SELECT 'VaultBalances', "VaultId", "Currency", CAST("AvailableBalance" AS float)
FROM "VaultBalances" WHERE "VaultId" = 'VZ-USD-VAULT';
'@

$env:PGPASSWORD = $PgPassword
$psqlArgs = @(
    "--host=$PgHost",
    "--port=5432",
    "--dbname=$PgDb",
    "--username=$PgUser",
    "--command=$seedSql"
)

Write-Host "Connecting to $PgHost/$PgDb as $PgUser ..."
psql @psqlArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] psql seed failed (exit $LASTEXITCODE). Aborting." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] VZ-USD-VAULT seeded. Reservation service will unblock on next call." -ForegroundColor Green

# ─────────────────────────────────────────────────────────────────────────────
# Phase 2 — Build updated API image and roll the deployment
# ─────────────────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Phase 2: Building $Image ===" -ForegroundColor Cyan

az acr build `
    --registry $Registry `
    --image $Image `
    --file KoreNet.API/Dockerfile `
    . 2>&1

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] ACR build failed (exit $LASTEXITCODE)." -ForegroundColor Red
    Write-Host "Phase 1 seed is still applied — the fix is live. Investigate the build separately."
    exit 1
}
Write-Host "[OK] $Image built and pushed to ACR." -ForegroundColor Green

# ── Set image on deployment ──────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Rolling $Deployment to $Image ===" -ForegroundColor Cyan

kubectl set image deployment/$Deployment `
    ${Container}=korenetsacr.azurecr.io/$Image `
    --namespace $Namespace

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] kubectl set image failed (exit $LASTEXITCODE)." -ForegroundColor Red
    exit 1
}

# ── Wait for rollout ─────────────────────────────────────────────────────────
Write-Host "Waiting for rollout to complete ..."
kubectl rollout status deployment/$Deployment --namespace $Namespace --timeout=300s

if ($LASTEXITCODE -ne 0) {
    Write-Host "[WARN] Rollout did not complete within timeout. Check pods manually:" -ForegroundColor Yellow
    kubectl get pods --namespace $Namespace -l app=$Deployment
    exit 1
}

Write-Host ""
Write-Host "=== Done ===" -ForegroundColor Green
Write-Host "  VZ-USD-VAULT: seeded in korenet_fabric Vaults + VaultBalances"
Write-Host "  API image:    korenetsacr.azurecr.io/$Image"
Write-Host "  Deployment:   $Deployment rolled successfully"
Write-Host ""
Write-Host "To verify: kubectl logs -l app=$Deployment --namespace $Namespace --tail=50 | Select-String 'VZ-USD-VAULT|VAULT_NOT_FOUND|PREPARE'"
