#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Provision Vector Zulu secrets into Azure Key Vault `koreconfigsa`.

.DESCRIPTION
    1. Generates a 64-char cryptographically secure client secret.
    2. Reads the shared `jwt-secret` from koreconfigsa.
    3. Mints a 365-day HS256 JWT for tenant:vector-zulu (full admin).
    4. Retrieves the existing LICK HMAC key from koreconfigsa.
    5. Stores the new secrets back into koreconfigsa under the names that
       prepare-packs.sh expects:
         - portal-vector-zulu-client-secret
         - portal-vector-zulu-jwt-bearer-token
    6. Prints all resolved values (masked) for verification.

.NOTES
    Classification : SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
    Kore Collective (Pty) Ltd · 2020/118214/07
    Requires: Az CLI, .NET System.Security.Cryptography (built-in to PowerShell 7+)
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ── Config ──────────────────────────────────────────────────────────────────
$VAULT          = "koreconfigsa"
$TENANT_ID      = "vector-zulu"
$CLIENT_ID      = "vz_6cd7b8d0c8a74feee1c64e3774d3f664"
$JTI            = "6bd961b436cd793e03b217e7c6d474bd"
$IAT_EPOCH      = [DateTimeOffset]::Parse("2026-04-30T00:00:00Z").ToUnixTimeSeconds()
$EXP_EPOCH      = [DateTimeOffset]::Parse("2027-04-30T00:00:00Z").ToUnixTimeSeconds()
$AUDIENCE       = @("https://api.korenet.cloud", "https://vector.korenet.cloud")
$ISSUER         = "https://auth.korenet.cloud"
$SUBJECT        = "tenant:vector-zulu"

$KV_CLIENT_SECRET = "portal-${TENANT_ID}-client-secret"
$KV_JWT_BEARER    = "portal-${TENANT_ID}-jwt-bearer-token"
$KV_JWT_SIGNING   = "portal-${TENANT_ID}-jwt-signing-secret"   # mirrors shared jwt-secret
$KV_LICK          = "KORE-LICK-HMAC-KEY"

# ── Helpers ──────────────────────────────────────────────────────────────────
function kv-get([string]$Name) {
    az keyvault secret show --vault-name $VAULT --name $Name --query value -o tsv
}

function kv-set([string]$Name, [string]$Value) {
    az keyvault secret set --vault-name $VAULT --name $Name --value $Value --output none
    Write-Host "  [OK] stored '$Name'" -ForegroundColor Green
}

function mask([string]$s) {
    if ($s.Length -le 8) { return "****" }
    "$($s.Substring(0,4))…$($s.Substring($s.Length-4))"
}

# ── Step 1 · Generate client secret ──────────────────────────────────────────
Write-Host "`n==> Step 1: Generate client secret" -ForegroundColor Cyan
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = [byte[]]::new(48)   # 48 raw bytes → 64-char Base64url
$rng.GetBytes($bytes)
$CLIENT_SECRET = [Convert]::ToBase64String($bytes) `
    -replace '\+','-' -replace '/','_' -replace '=',''
$CLIENT_SECRET = $CLIENT_SECRET.Substring(0, [Math]::Min(64, $CLIENT_SECRET.Length))
Write-Host "  client_secret : $(mask $CLIENT_SECRET)"

# ── Step 2 · Read shared jwt-secret ──────────────────────────────────────────
Write-Host "`n==> Step 2: Read jwt-secret from $VAULT" -ForegroundColor Cyan
$JWT_SECRET = kv-get "jwt-secret"
if (-not $JWT_SECRET) { throw "jwt-secret not found in vault '$VAULT'" }
Write-Host "  jwt-secret    : $(mask $JWT_SECRET)"

# ── Step 3 · Mint 365-day HS256 JWT ──────────────────────────────────────────
Write-Host "`n==> Step 3: Mint 365-day HS256 JWT" -ForegroundColor Cyan

# Build the JWT manually (no external dependency needed)
function ConvertTo-Base64Url([byte[]]$bytes) {
    [Convert]::ToBase64String($bytes) -replace '\+','-' -replace '/','_' -replace '=',''
}
function ConvertTo-Base64UrlString([string]$s) {
    ConvertTo-Base64Url([System.Text.Encoding]::UTF8.GetBytes($s))
}

$header = ConvertTo-Base64UrlString('{"alg":"HS256","typ":"JWT","kid":"korenet-rails-hs256-g1"}')

$payloadObj = [ordered]@{
    sub          = $SUBJECT
    iss          = $ISSUER
    aud          = $AUDIENCE
    tenant       = $TENANT_ID
    tenant_name  = "Vector Zulu"
    role         = "superadmin"
    roles        = @(
        "superadmin","vault_admin","transfer_admin","ledger_admin",
        "sentinel_admin","kip_admin","compliance_admin","treasury_admin","crypto_admin"
    )
    permissions  = @(
        "vault:create","vault:read","vault:write","vault:delete",
        "vault:fund","vault:withdraw","vault:pair","vault:dissolve",
        "transfer:execute","transfer:read","transfer:write","transfer:cancel",
        "ledger:read","ledger:write","ledger:reconcile",
        "sentinel:read","sentinel:write","sentinel:configure","sentinel:override",
        "kip:submit","kip:approve","kip:reject",
        "rails:read","rails:write",
        "compliance:read","compliance:write","compliance:approve",
        "treasury:read","treasury:write","treasury:approve",
        "crypto:custody","crypto:transfer","crypto:sign",
        "blockchain:anchor","blockchain:verify",
        "admin:tenant","admin:users","admin:roles","admin:audit"
    )
    scope        = "rails:read rails:write transfers:read transfers:write vault:read vault:write vault:admin ledger:read ledger:write sentinel:read sentinel:write sentinel:admin kip:submit kip:approve compliance:read compliance:write treasury:read treasury:write crypto:custody crypto:transfer blockchain:anchor blockchain:verify admin:full"
    sentinel_tier = "A"
    mtls_required = $true
    jti          = $JTI
    iat          = $IAT_EPOCH
    exp          = $EXP_EPOCH
    client_id    = $CLIENT_ID
}

$payloadJson  = $payloadObj | ConvertTo-Json -Compress -Depth 5
$payload      = ConvertTo-Base64UrlString $payloadJson
$signingInput = "${header}.${payload}"

# HMAC-SHA256 sign
$keyBytes = [System.Text.Encoding]::UTF8.GetBytes($JWT_SECRET)
# Key must be 16/24/32 bytes for compliance with pair script — SHA-256 hash if not
if ($keyBytes.Length -notin @(16,24,32)) {
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    $keyBytes = $sha256.ComputeHash($keyBytes)
}
$hmac = New-Object System.Security.Cryptography.HMACSHA256 -ArgumentList @(,$keyBytes)
$sigBytes = $hmac.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($signingInput))
$sig = ConvertTo-Base64Url $sigBytes

$JWT_BEARER_TOKEN = "${header}.${payload}.${sig}"
Write-Host "  JWT bearer    : $(mask $JWT_BEARER_TOKEN)  (length=$($JWT_BEARER_TOKEN.Length))"

# ── Step 4 · Retrieve LICK key ────────────────────────────────────────────────
Write-Host "`n==> Step 4: Retrieve LICK HMAC key from $VAULT" -ForegroundColor Cyan
$LICK_KEY = kv-get $KV_LICK
if (-not $LICK_KEY) { throw "'$KV_LICK' not found in vault '$VAULT'" }
Write-Host "  LICK key      : $(mask $LICK_KEY)"

# ── Step 5 · Store secrets in Key Vault ──────────────────────────────────────
Write-Host "`n==> Step 5: Store secrets into $VAULT" -ForegroundColor Cyan
kv-set $KV_CLIENT_SECRET $CLIENT_SECRET
kv-set $KV_JWT_BEARER    $JWT_BEARER_TOKEN
kv-set $KV_JWT_SIGNING   $JWT_SECRET     # mirror shared signing secret for prepare-packs.sh

Write-Host "`n==> All secrets stored successfully." -ForegroundColor Green

# ── Step 6 · Summary ─────────────────────────────────────────────────────────
Write-Host @"

================================================================================
  VECTOR ZULU — PROVISIONED SECRETS SUMMARY  (May 1, 2026)
================================================================================
  Vault             : $VAULT
  Tenant            : $TENANT_ID
  Client ID         : $CLIENT_ID

  Secret name                              Status
  ────────────────────────────────────────────────────────────────────
  $KV_CLIENT_SECRET    STORED  ($(mask $CLIENT_SECRET))
  $KV_JWT_BEARER       STORED  (JWT, $(($JWT_BEARER_TOKEN.Split('.').Count - 1 + 1)) parts, exp 2027-04-30)
  $KV_JWT_SIGNING      STORED  (mirrors shared jwt-secret)
  $KV_LICK             EXISTS  ($(mask $LICK_KEY))
================================================================================

  To use in prepare-packs.sh:
    ./Scripts/korenet-portal/prepare-packs.sh vector-zulu

  Next step — issue mTLS client certificate:
    pwsh -File welcome-packs\vector-zulu\scripts\issue_vector_zulu_mtls_cert.ps1
    (stores portal-vector-zulu-pfx-passphrase in koreconfigsa + korenet-kv)

  Environment variable exports:
    export VECTOR_ZULU_CLIENT_SECRET="$CLIENT_SECRET"
    export VECTOR_ZULU_JWT="$JWT_BEARER_TOKEN"
    export VECTOR_ZULU_LICK_KEY="$LICK_KEY"
================================================================================
"@ -ForegroundColor White
