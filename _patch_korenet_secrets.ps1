#!/usr/bin/env pwsh
# _patch_korenet_secrets.ps1
# Patches korenet-secrets in the default namespace with a stable AES-256 encryption key.
# Run BEFORE restarting fabric-data, korequantum, and benjii.
#
# Usage: .\._patch_korenet_secrets.ps1
# Requirements: kubectl configured against the korenet AKS cluster.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ns = "default"
$secret = "korenet-secrets"

Write-Host "=== Patching $secret in namespace $ns ===" -ForegroundColor Cyan

# ─── 1. Generate stable AES-256 key (32 bytes = 256 bits) ───────────────────
$aes = [System.Security.Cryptography.Aes]::Create()
$aes.KeySize = 256
$aes.GenerateKey()
$keyBytes = $aes.Key
$keyB64 = [Convert]::ToBase64String($keyBytes)
Write-Host "Generated AES-256 key (base64, 44 chars): $($keyB64.Substring(0,8))..." -ForegroundColor Yellow

# Kubernetes secret values must be base64-encoded *again* for the JSON patch.
function ToK8sBase64 ($value) {
    return [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($value))
}

$encKeyK8s     = ToK8sBase64 $keyB64      # encryption-key  (Encryption__Key reads this as base64 string)
$encKeyDblUs   = $encKeyK8s               # Encryption__Key (same value; double-underscore maps to Encryption:Key in .NET config)

Write-Host "Checking for existing 'encryption-key' in $secret ..." -ForegroundColor DarkGray
$existing = kubectl get secret $secret -n $ns -o jsonpath="{.data.encryption-key}" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "kubectl failed — are you authenticated and in the right context?`n$existing"
    exit 1
}

if ([string]::IsNullOrWhiteSpace($existing)) {
    Write-Host "'encryption-key' not present — adding it." -ForegroundColor Green
    $op = "add"
} else {
    Write-Host "'encryption-key' already present — replacing with stable key." -ForegroundColor Yellow
    $op = "replace"
}

# ─── 2. Patch encryption-key ────────────────────────────────────────────────
$patchOps = @(
    @{ op = $op; path = "/data/encryption-key"; value = $encKeyK8s }
)

# Also add/replace Encryption__Key (double-underscore) so .NET config maps it to Encryption:Key
$existingDbl = kubectl get secret $secret -n $ns -o jsonpath="{.data.Encryption__Key}" 2>&1
$dblOp = if ([string]::IsNullOrWhiteSpace($existingDbl)) { "add" } else { "replace" }
$patchOps += @{ op = $dblOp; path = "/data/Encryption__Key"; value = $encKeyDblUs }

$json = $patchOps | ConvertTo-Json -Compress
if ($patchOps.Count -eq 1) {
    # ConvertTo-Json outputs an object, not array, for single item — wrap it
    $json = "[$json]"
}

Write-Host "Applying patch ..." -ForegroundColor DarkGray
kubectl patch secret $secret -n $ns --type='json' -p $json
if ($LASTEXITCODE -ne 0) {
    Write-Error "kubectl patch failed."
    exit 1
}

Write-Host "" 
Write-Host "✅ korenet-secrets patched successfully." -ForegroundColor Green
Write-Host ""
Write-Host "Keys added/updated:" -ForegroundColor Cyan
Write-Host "  encryption-key     (read by fabric-data Encryption__Key env var, optional:true)" -ForegroundColor White
Write-Host "  Encryption__Key    (maps to Encryption:Key in .NET config — read by EncryptionService singleton)" -ForegroundColor White
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. kubectl rollout restart deployment/fabric-data -n $ns" -ForegroundColor White
Write-Host "  2. kubectl rollout restart deployment/korequantum -n $ns" -ForegroundColor White
Write-Host "  3. kubectl apply -f _manifests/benjii.yaml -n $ns" -ForegroundColor White
Write-Host "  4. kubectl rollout restart deployment/kore-orch -n $ns" -ForegroundColor White
Write-Host ""
Write-Host "Then verify settlement activity resumes in kore-orch logs." -ForegroundColor Yellow
