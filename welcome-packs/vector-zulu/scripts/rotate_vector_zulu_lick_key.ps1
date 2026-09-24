#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Generate and rotate the Vector Zulu tenant-scoped LICK HMAC key in koreconfigsa.

.DESCRIPTION
    1. Generates a new 64-byte (512-bit) HMAC-SHA256 key using CSPRNG.
    2. Base64-encodes it for storage in Azure Key Vault / Kubernetes secrets.
    3. Stores it in koreconfigsa under:
         - VECTOR-ZULU-LICK-KEY       (tenant-scoped; primary)
         - VECTOR-ZULU-LOCK-KEY       (vault-withdrawal lock nonce prefix; HMAC-derived)
    4. Prints the full Base64 value for immediate injection into:
         - AKS: kubectl patch secret / az keyvault secret set
         - Helm: --set-string vectorZulu.lickKeyB64=<value>
         - K8s YAML data.vector-zulu-lick-key
    5. Optionally updates the K8s secret `korenet-secrets` in-cluster.

.NOTES
    Classification : SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
    Kore Collective (Pty) Ltd · 2020/118214/07
    Version        : 77.7.7
    Requires       : Az CLI authenticated, kubectl with korenet context, PowerShell 7+
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ── Identity ─────────────────────────────────────────────────────────────────
$VAULT          = "koreconfigsa"
$TENANT_ID      = "vector-zulu"
$VERSION        = "77.7.7"
$KEY_NAMESPACE  = "korenet"
$K8S_SECRET     = "korenet-secrets"

$AKV_LICK_KEY   = "VECTOR-ZULU-LICK-KEY"
$AKV_LOCK_KEY   = "VECTOR-ZULU-LOCK-KEY"
$K8S_LICK_DATA_KEY = "vector-zulu-lick-key"
$K8S_LOCK_DATA_KEY = "vector-zulu-lock-key"

# ── Helpers ───────────────────────────────────────────────────────────────────
function kv-set([string]$Name, [string]$Value) {
    az keyvault secret set `
        --vault-name $VAULT `
        --name $Name `
        --value $Value `
        --output none
    Write-Host "  [AKV] stored '$Name' in $VAULT" -ForegroundColor Green
}

function kv-get([string]$Name) {
    az keyvault secret show --vault-name $VAULT --name $Name --query value -o tsv
}

function mask([string]$s) {
    if ($s.Length -le 8) { return "****" }
    "$($s.Substring(0,4))...$($s.Substring($s.Length-4))"
}

# ── Step 1 · Generate 64-byte LICK key ───────────────────────────────────────
Write-Host "`n==> Step 1: Generate 64-byte (512-bit) LICK HMAC key" -ForegroundColor Cyan

$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$lickBytes = [byte[]]::new(64)
$rng.GetBytes($lickBytes)
$LICK_KEY_B64 = [Convert]::ToBase64String($lickBytes)

Write-Host "  LICK Key (Base64, 88 chars) : $(mask $LICK_KEY_B64)"
Write-Host "  LICK Key (full)             :`n`n  $LICK_KEY_B64`n" -ForegroundColor Yellow

# ── Step 2 · Derive vault withdrawal lock key (HMAC-SHA256 of tenant ID + seed)
Write-Host "`n==> Step 2: Derive vault-withdrawal lock key from LICK key" -ForegroundColor Cyan

$hmac = [System.Security.Cryptography.HMACSHA256]::new($lickBytes)
$lockInput = [System.Text.Encoding]::UTF8.GetBytes("vault-withdrawal:$TENANT_ID:lock")
$lockBytes = $hmac.ComputeHash($lockInput)
$LOCK_KEY_B64 = [Convert]::ToBase64String($lockBytes)

Write-Host "  Lock Key (Base64, 44 chars) : $(mask $LOCK_KEY_B64)"
Write-Host "  Lock Key (full)             :`n`n  $LOCK_KEY_B64`n" -ForegroundColor Yellow

# ── Step 3 · Store in Azure Key Vault (koreconfigsa) ─────────────────────────
Write-Host "`n==> Step 3: Store in Azure Key Vault '$VAULT'" -ForegroundColor Cyan
kv-set $AKV_LICK_KEY $LICK_KEY_B64
kv-set $AKV_LOCK_KEY $LOCK_KEY_B64

# ── Step 4 · Update K8s secret in-cluster ────────────────────────────────────
Write-Host "`n==> Step 4: Patch K8s secret '$K8S_SECRET' in namespace '$KEY_NAMESPACE'" -ForegroundColor Cyan

$lickB64K8s   = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($LICK_KEY_B64))
$lockB64K8s   = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($LOCK_KEY_B64))

$patchJson = @"
{"data":{"$K8S_LICK_DATA_KEY":"$lickB64K8s","$K8S_LOCK_DATA_KEY":"$lockB64K8s"}}
"@

kubectl patch secret $K8S_SECRET `
    --namespace $KEY_NAMESPACE `
    --type merge `
    --patch $patchJson

Write-Host "  [K8s] patched secret '$K8S_SECRET'" -ForegroundColor Green

# ── Step 5 · Print Helm override command ─────────────────────────────────────
Write-Host "`n==> Step 5: Helm override command (copy & paste)" -ForegroundColor Cyan
Write-Host @"

  helm upgrade --install korenet-ops ./infra/helm/korenet-umbrella \
    --namespace $KEY_NAMESPACE \
    --set-string "vectorZulu.lickKeyB64=$LICK_KEY_B64" \
    --set-string "vectorZulu.lockKeyB64=$LOCK_KEY_B64" \
    --set "image.tag=$VERSION"

"@ -ForegroundColor White

# ── Step 6 · Print AKS kubectl create (bootstrap / disaster recovery) ────────
Write-Host "`n==> Step 6: Bootstrap kubectl command (if patching existing secret fails)" -ForegroundColor Cyan
Write-Host @"

  kubectl create secret generic $K8S_SECRET \
    --namespace $KEY_NAMESPACE \
    --from-literal=$K8S_LICK_DATA_KEY="$LICK_KEY_B64" \
    --from-literal=$K8S_LOCK_DATA_KEY="$LOCK_KEY_B64" \
    --dry-run=client -o yaml | kubectl apply -f -

"@ -ForegroundColor White

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host "`n══════════════════════════════════════════════════════════════" -ForegroundColor DarkCyan
Write-Host "  ROTATION COMPLETE — Vector Zulu LICK / Lock Keys" -ForegroundColor Cyan
Write-Host "  Tenant   : $TENANT_ID" -ForegroundColor White
Write-Host "  Version  : $VERSION" -ForegroundColor White
Write-Host "  AKV Lick : $AKV_LICK_KEY  → $(mask $LICK_KEY_B64)" -ForegroundColor White
Write-Host "  AKV Lock : $AKV_LOCK_KEY  → $(mask $LOCK_KEY_B64)" -ForegroundColor White
Write-Host "══════════════════════════════════════════════════════════════`n" -ForegroundColor DarkCyan
