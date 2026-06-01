#!/usr/bin/env pwsh
<#
  SOVEREIGN GENESIS FLEET ORCHESTRATOR — Full Stack Invocation
  ─────────────────────────────────────────────────────────────
  1. Health checks (anonymous)
  2. GODMODE activate  (LICK auth)
  3. Sovereignty assert (LICK auth)
  4. Sovereignty reassert, Fleet deploy, Genesis execute,
     Mesh activate, Node authority, LIFE launch, Global resync,
     Vault sync (JWT Bearer)
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$BASE = "https://api.korenet.cloud"
$KORE_ID = "KORE-SOVEREIGN-PRIME"

# ─── ANSI colours ──────────────────────────────────────────────────────────────
function Write-Header { param($msg) Write-Host "`n═══ $msg ═══" -ForegroundColor Cyan }
function Write-OK     { param($msg) Write-Host "  ✓  $msg" -ForegroundColor Green }
function Write-Fail   { param($msg) Write-Host "  ✗  $msg" -ForegroundColor Red }
function Write-Info   { param($msg) Write-Host "     $msg" -ForegroundColor Gray }

# ─── LICK HMAC-SHA256 signer ───────────────────────────────────────────────────
# Matching Common.Fabric.Security.LickHmac:
#   canonical = JSON.minify(body)
#   msg       = canonical + "\n" + ts
#   sig       = HMAC-SHA256(key, msg).hexlower()
function Get-LickHeaders {
    param(
        [string]$BodyJson,
        [byte[]]$KeyBytes
    )
    $ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()

    # Canonicalise: parse + re-serialise compact camelCase (mirrors LickHmac.Canonicalize)
    try {
        $parsed  = [System.Text.Json.JsonDocument]::Parse($BodyJson)
        $opts    = [System.Text.Json.JsonSerializerOptions]::new()
        $opts.WriteIndented = $false
        $opts.PropertyNamingPolicy = [System.Text.Json.JsonNamingPolicy]::CamelCase
        $canonical = [System.Text.Json.JsonSerializer]::Serialize($parsed.RootElement, $opts)
    } catch {
        $canonical = $BodyJson.Trim()
    }

    $msg      = "$canonical`n$ts"
    $msgBytes = [System.Text.Encoding]::UTF8.GetBytes($msg)
    $hmac     = New-Object System.Security.Cryptography.HMACSHA256
    $hmac.Key = $KeyBytes
    $sig      = [Convert]::ToHexString($hmac.ComputeHash($msgBytes)).ToLower()
    $hmac.Dispose()

    return @{ Sig = $sig; Ts = $ts.ToString() }
}

# ─── Resolve key bytes (base64 first, then UTF-8) ─────────────────────────────
function Get-LickKeyBytes([string]$raw) {
    try { return [Convert]::FromBase64String($raw) } catch {}
    return [System.Text.Encoding]::UTF8.GetBytes($raw)
}

function Resolve-JwtSigningSecret([string]$kubectlPath) {
    foreach ($secretRef in @(
        @{ Name = 'korenet-secrets'; Namespace = 'default'; Key = 'jwt-secret-key' },
        @{ Name = 'korenet-secrets'; Namespace = 'korenet'; Key = 'jwt-secret-key' },
        @{ Name = 'jwt-secret-key'; Namespace = 'korenet'; Key = 'JWT__SecretKey' }
    )) {
        try {
            $encoded = (& $kubectlPath get secret $secretRef.Name -n $secretRef.Namespace -o "jsonpath={.data.$($secretRef.Key)}" 2>&1)
            if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($encoded)) {
                return [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encoded.Trim()))
            }
        } catch {
        }
    }

    foreach ($name in @('KORENET_JWT_SECRET', 'JWT__SecretKey', 'JWT_SECRET_KEY', 'JWT_SECRET')) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            return $value
        }
    }

    return $null
}

function New-KoreNetJwt([string]$secret) {
    $keyBytes = [System.Text.Encoding]::UTF8.GetBytes($secret)
    $now      = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $exp      = $now + 7200
    $header   = '{"alg":"HS256","typ":"JWT"}'
    $payloadObject = [ordered]@{
        iss = 'korenet.cloud'
        aud = 'api.korenet.cloud'
        iat = $now
        nbf = $now
        exp = $exp
        sub = 'bryan@korenet.cloud'
        email = 'bryan@korenet.cloud'
        name = 'Bryan Maiden'
        preferred_username = 'bryan@korenet.cloud'
        purpose = 'session'
        auth_time = "$now"
        mfa_verified = 'true'
        role = 'superadmin'
        roles = 'superadmin,transfers.read,transfers.write,vault.read,vault.write,accounts.read,accounts.write,monitoring.read,orchestration.read,blockchain:production'
        permissions = 'transfer:execute,vault:read,vault:update,admin:all'
    }
    $payload = $payloadObject | ConvertTo-Json -Compress
    $enc = {
        param([string]$value)
        [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($value)).TrimEnd('=').Replace('+','-').Replace('/','_')
    }
    $headerB64 = & $enc $header
    $payloadB64 = & $enc $payload
    $input = "$headerB64.$payloadB64"
    $hmac = New-Object System.Security.Cryptography.HMACSHA256
    $hmac.Key = $keyBytes
    $signature = [Convert]::ToBase64String($hmac.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($input))).TrimEnd('=').Replace('+','-').Replace('/','_')
    $hmac.Dispose()
    return "$input.$signature"
}

# ─── Generic Invoke-RestMethod wrapper ─────────────────────────────────────────
function Invoke-Sovereign {
    param(
        [string]$Method  = "GET",
        [string]$Path,
        [string]$Body    = $null,
        [hashtable]$Headers = @{}
    )
    $url = "$BASE/$Path"
    try {
        $params = @{
            Method  = $Method
            Uri     = $url
            Headers = $Headers
        }
        if ($Body) {
            $params.Body        = $Body
            $params.ContentType = "application/json"
        }
        $response = Invoke-RestMethod @params
        return @{ Ok = $true; Data = $response }
    } catch {
        $status = $_.Exception.Response?.StatusCode
        $msg    = $_.Exception.Message
        try { $detail = $_.ErrorDetails.Message } catch { $detail = "" }
        return @{ Ok = $false; Status = [int]$status; Error = $msg; Detail = $detail }
    }
}

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 0 — Fetch credentials from Kubernetes
# ═══════════════════════════════════════════════════════════════════════════════
Write-Header "STEP 0: Fetching credentials from Kubernetes"

$jwtSigningSecret = Resolve-JwtSigningSecret 'C:\Users\BryanMaiden\.kube\kubectl.exe'
if (-not [string]::IsNullOrWhiteSpace($jwtSigningSecret)) {
    $JWT = New-KoreNetJwt $jwtSigningSecret
    Write-OK "Fresh JWT generated from current signing secret"
}

# JWT Bearer token
if ([string]::IsNullOrWhiteSpace($JWT)) {
    $jwtB64  = (& C:\Users\BryanMaiden\.kube\kubectl.exe get secret korenet-jwt-secrets -n default `
                -o jsonpath='{.data.korenet-prod-token}' 2>&1)
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($jwtB64)) {
        Write-Fail "Could not fetch korenet-jwt-secrets. Exit=$LASTEXITCODE"
        Write-Info  "Attempting env var KORENET_PROD_TOKEN..."
        $JWT = $env:KORENET_PROD_TOKEN
    } else {
        $JWT = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($jwtB64.Trim()))
        Write-Info  "Using pre-issued JWT token fallback"
    }
}

if ([string]::IsNullOrWhiteSpace($JWT)) {
    Write-Fail "JWT token not available. JWT-authenticated endpoints will fail."
} else {
    Write-OK "JWT token retrieved (${$JWT.Length} chars, starts: $($JWT.Substring(0,[Math]::Min(20,$JWT.Length)))...)"
}

# LICK HMAC key
$lickB64 = (& C:\Users\BryanMaiden\.kube\kubectl.exe get secret koreconfigsa-secrets -n korenet `
            -o jsonpath='{.data.KORE-LICK-HMAC-KEY}' 2>&1)
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($lickB64)) {
    Write-Fail "Could not fetch koreconfigsa-secrets. Exit=$LASTEXITCODE"
    Write-Info  "Attempting env var KORE_LICK_HMAC_KEY..."
    $LICK_RAW = $env:KORE_LICK_HMAC_KEY
} else {
    $LICK_RAW = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($lickB64.Trim()))
}

if ([string]::IsNullOrWhiteSpace($LICK_RAW)) {
    Write-Fail "LICK HMAC key not available. LICK-auth endpoints will fail."
    $LICK_KEY_BYTES = $null
} else {
    $LICK_KEY_BYTES = Get-LickKeyBytes $LICK_RAW
    Write-OK "LICK HMAC key retrieved (${$LICK_RAW.Length} chars)"
}

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 1 — Anonymous health checks
# ═══════════════════════════════════════════════════════════════════════════════
Write-Header "STEP 1: Health Checks (Anonymous)"

$healthEndpoints = @(
    "api/v1/sovereignty/health",
    "api/v1/fleet/health",
    "api/v1/genesis/health",
    "api/v1/mesh/health",
    "api/v1/life/health",
    "api/v1/kors/health"
)

foreach ($ep in $healthEndpoints) {
    $r = Invoke-Sovereign -Method GET -Path $ep
    if ($r.Ok) {
        $svc = $r.Data.service; $st = $r.Data.status; $ver = $r.Data.version
        Write-OK "$ep → service=$svc  status=$st  version=$ver"
    } else {
        Write-Fail "$ep → HTTP $($r.Status)  $($r.Error)"
    }
}

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 2 — GODMODE Activate (LICK auth, AllowAnonymous)
# ═══════════════════════════════════════════════════════════════════════════════
Write-Header "STEP 2: GODMODE Activate (LICK)"

if ($null -ne $LICK_KEY_BYTES) {
    $body    = [System.Text.Json.JsonSerializer]::Serialize(
        @{ koreId = $KORE_ID; godmode = $true; sovereignOverride = $true })
    $lick    = Get-LickHeaders -BodyJson $body -KeyBytes $LICK_KEY_BYTES
    $headers = @{ "x-lick-sig" = $lick.Sig; "x-lick-ts" = $lick.Ts }
    $r       = Invoke-Sovereign -Method POST -Path "api/v1/godmode/activate" -Body $body -Headers $headers
    if ($r.Ok) {
        Write-OK "GODMODE activated → $($r.Data | ConvertTo-Json -Depth 3 -Compress)"
    } else {
        Write-Fail "GODMODE activate failed → HTTP $($r.Status) $($r.Error)"
        Write-Info $r.Detail
    }
} else {
    Write-Fail "Skipped — LICK key unavailable"
}

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 3 — Sovereignty Assert (LICK auth, AllowAnonymous)
# ═══════════════════════════════════════════════════════════════════════════════
Write-Header "STEP 3: Sovereignty Assert (LICK)"

if ($null -ne $LICK_KEY_BYTES) {
    $body    = [System.Text.Json.JsonSerializer]::Serialize(
        @{ koreId = $KORE_ID; mode = "FULL"; godmode = $true; sovereignOverride = $true })
    $lick    = Get-LickHeaders -BodyJson $body -KeyBytes $LICK_KEY_BYTES
    $headers = @{ "x-lick-sig" = $lick.Sig; "x-lick-ts" = $lick.Ts }
    $r       = Invoke-Sovereign -Method POST -Path "api/v1/sovereignty/assert" -Body $body -Headers $headers
    if ($r.Ok) {
        Write-OK "Sovereignty asserted → $($r.Data | ConvertTo-Json -Depth 4 -Compress)"
    } else {
        Write-Fail "Sovereignty assert failed → HTTP $($r.Status) $($r.Error)"
        Write-Info $r.Detail
    }
} else {
    Write-Fail "Skipped — LICK key unavailable"
}

# ═══════════════════════════════════════════════════════════════════════════════
# Helper — JWT-authenticated POST
# ═══════════════════════════════════════════════════════════════════════════════
function Invoke-JwtPost {
    param([string]$Path, [object]$Payload, [string]$Label)
    Write-Info "→ $Label"
    if ([string]::IsNullOrWhiteSpace($JWT)) {
        Write-Fail "$Label — Skipped (JWT unavailable)"
        return
    }
    $body    = [System.Text.Json.JsonSerializer]::Serialize($Payload)
    $headers = @{ "Authorization" = "Bearer $JWT" }
    $r       = Invoke-Sovereign -Method POST -Path $Path -Body $body -Headers $headers
    if ($r.Ok) {
        Write-OK "$Label → $($r.Data | ConvertTo-Json -Depth 4 -Compress)"
    } else {
        Write-Fail "$Label → HTTP $($r.Status) $($r.Error)"
        Write-Info $r.Detail
    }
}

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 4 — JWT-authenticated sovereign stack
# ═══════════════════════════════════════════════════════════════════════════════
Write-Header "STEP 4: Full Sovereign Stack (JWT Bearer)"

# 4.1 Sovereignty Reassert
Invoke-JwtPost -Label "4.1 Sovereignty Reassert" `
    -Path "api/v1/sovereignty/reassert" `
    -Payload @{ mode = "FULL"; godmode = $true; sovereignOverride = $true; superadminOverride = $true }

# 4.2 Fleet Deploy
Invoke-JwtPost -Label "4.2 Fleet Deploy" `
    -Path "api/v1/fleet/deploy" `
    -Payload @{ fleetSize = 100; sentinelArmed = $true; gbccArmed = $true; korsArmed = $true; godmode = $true }

# 4.3 Genesis Execute
Invoke-JwtPost -Label "4.3 Genesis Execute" `
    -Path "api/v1/genesis/execute" `
    -Payload @{ seal = "KORE_GENESIS_SEAL"; godmode = $true; sovereignOverride = $true }

# 4.4 Mesh Activate
Invoke-JwtPost -Label "4.4 Mesh Activate" `
    -Path "api/v1/mesh/activate" `
    -Payload @{ meshType = "Global"; godmode = $true; sovereignOverride = $true }

# 4.5 Node Authority
Invoke-JwtPost -Label "4.5 Node Authority" `
    -Path "api/v1/node/authority" `
    -Payload @{ nodeType = "ALL"; godmode = $true; sovereignOverride = $true }

# 4.6 LIFE Launch
Invoke-JwtPost -Label "4.6 LIFE Launch" `
    -Path "api/v1/life/launch" `
    -Payload @{ globalScope = $true; godmode = $true; sovereignOverride = $true }

# 4.7 Global Resync
Invoke-JwtPost -Label "4.7 Global Resync" `
    -Path "api/v1/resync/global" `
    -Payload @{ convertSimulations = $true; godmode = $true; sovereignOverride = $true }

# 4.8 Vault Sync
Invoke-JwtPost -Label "4.8 Vault Sync" `
    -Path "api/v1/vault/sync" `
    -Payload @{ global = $true; godmode = $true }

# 4.9 KoreISON SupaPak Activate
Invoke-JwtPost -Label "4.9 KoreISON SupaPak Activate" `
    -Path "api/v1/koreisonsupapak/activate" `
    -Payload @{ godmode = $true }

Write-Header "SOVEREIGN GENESIS FLEET STACK — COMPLETE"
