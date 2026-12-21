# =============================================================
# SOVEREIGN GENESIS FLEET ORCHESTRATOR - STACK v3
# Fixed credentials:
#   JWT : KoreNet-JWT-Secret-Key-2025-Production (UTF-8 bytes)
#   LICK: LICK__HmacKey resolved from env/Key Vault at runtime (W26 scrub)
# =============================================================
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$BASE_URL = "https://api.korenet.cloud"

function Resolve-JwtSigningSecret([string]$kubectlPath = "kubectl") {
    foreach ($secretRef in @(
        @{ Name = 'korenet-secrets'; Namespace = 'default'; Key = 'jwt-secret-key' },
        @{ Name = 'korenet-secrets'; Namespace = 'korenet'; Key = 'jwt-secret-key' },
        @{ Name = 'jwt-secret-key'; Namespace = 'korenet'; Key = 'JWT__SecretKey' }
    )) {
        try {
            $encoded = (& $kubectlPath get secret $secretRef.Name -n $secretRef.Namespace -o "jsonpath={.data.$($secretRef.Key)}" 2>&1) | Out-String
            $encoded = $encoded.Trim()
            if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($encoded)) {
                return [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encoded))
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
    $jwtKeyBytes = [System.Text.Encoding]::UTF8.GetBytes($secret)
    $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $exp = $now + 7200

    $jwtHeaderJson = '{"alg":"HS256","typ":"JWT"}'
    $jwtHeaderB64  = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($jwtHeaderJson)).TrimEnd('=').Replace('+','-').Replace('/','_')
    $jwtPayloadJson = "{`"iss`":`"korenet.cloud`",`"aud`":`"api.korenet.cloud`",`"iat`":$now,`"nbf`":$now,`"exp`":$exp,`"sub`":`"bryan@korenet.cloud`",`"email`":`"bryan@korenet.cloud`",`"name`":`"Bryan Maiden`",`"preferred_username`":`"bryan@korenet.cloud`",`"purpose`":`"session`",`"auth_time`":`"$now`",`"mfa_verified`":`"true`",`"role`":`"superadmin`",`"roles`":`"superadmin,transfers.read,transfers.write,vault.read,vault.write,accounts.read,accounts.write,monitoring.read,orchestration.read,blockchain:production`",`"permissions`":`"transfer:execute,vault:read,vault:update,admin:all`"}"
    $jwtPayloadB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($jwtPayloadJson)).TrimEnd('=').Replace('+','-').Replace('/','_')

    $jwtSigInput = "$jwtHeaderB64.$jwtPayloadB64"
    $hmacJwt = New-Object System.Security.Cryptography.HMACSHA256
    $hmacJwt.Key = $jwtKeyBytes
    $jwtSig = [Convert]::ToBase64String($hmacJwt.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($jwtSigInput))).TrimEnd('=').Replace('+','-').Replace('/','_')
    return "$jwtSigInput.$jwtSig"
}

# =========================================================
# STEP 0 : GENERATE CREDENTIALS
# =========================================================
Write-Host "=== STEP 0: GENERATING CREDENTIALS ==="

# --- JWT ----------------------------------------------------
$JWT_SECRET = Resolve-JwtSigningSecret 'C:\Users\BryanMaiden\.kube\kubectl.exe'
if ([string]::IsNullOrWhiteSpace($JWT_SECRET)) {
    # W26: fail closed — no hardcoded JWT fallback.
    throw "JWT signing secret not available from cluster/env (W26 — set KORENET_JWT_SECRET or ensure cluster secret is readable)"
} else {
    Write-Host "  [JWT] Signing secret loaded from cluster/env"
}

$JWT = New-KoreNetJwt $JWT_SECRET
Write-Host "  [JWT] Generated fresh session token, length=$($JWT.Length)"

# --- LICK ---------------------------------------------------
$LICK_B64_ENV   = $env:KORE_LICK_HMAC_KEY
if ([string]::IsNullOrWhiteSpace($LICK_B64_ENV)) { $LICK_B64_ENV = $env:LICK_HMAC_SECRET }
if ([string]::IsNullOrWhiteSpace($LICK_B64_ENV)) {
    throw "KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET env var is required (W26 — no hardcoded fallback)"
}
try {
    $LICK_KEY_BYTES = [Convert]::FromBase64String($LICK_B64_ENV)
    Write-Host "  [LICK] Key loaded, $($LICK_KEY_BYTES.Length) bytes"
} catch {
    Write-Host "  [LICK] base64 decode failed, falling back to UTF-8: $_"
    $LICK_KEY_BYTES = [System.Text.Encoding]::UTF8.GetBytes($LICK_B64_ENV)
}

# LICK sign function (matches LickHmac.ComputeHexHmac + Canonicalize)
# Canonicalize = compact JSON with original property names (JsonElement re-serialize)
# In PS: since bodies are already compact camelCase, we use them as-is
function Get-LickSig([string]$bodyJson, [long]$ts) {
    $canonical = $bodyJson.Trim()
    $msg       = "$canonical`n$ts"
    $hmac      = New-Object System.Security.Cryptography.HMACSHA256
    $hmac.Key  = $LICK_KEY_BYTES
    $hash      = $hmac.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($msg))
    return [BitConverter]::ToString($hash).Replace('-','').ToLower()
}

# =========================================================
# STEP 1 : HEALTH CHECKS
# =========================================================
Write-Host "`n=== STEP 1: HEALTH CHECKS ==="
$healthEndpoints = @(
    "$BASE_URL/api/v1/sovereignty/health",
    "$BASE_URL/api/v1/fleet/health",
    "$BASE_URL/api/v1/genesis/health",
    "$BASE_URL/api/v1/mesh/health",
    "$BASE_URL/api/v1/life/health",
    "$BASE_URL/api/v1/kors/health"
)
foreach ($url in $healthEndpoints) {
    try {
        $r = Invoke-WebRequest -Uri $url -Method GET -UseBasicParsing -TimeoutSec 15
        Write-Host "  [OK $($r.StatusCode)] $url"
    } catch {
        Write-Host "  [FAIL] $url -> $_"
    }
}

# =========================================================
# Helpers
# =========================================================
function Invoke-LickPost([string]$url, [string]$body) {
    $ts  = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $sig = Get-LickSig $body $ts
    $hdr = @{
        "Content-Type" = "application/json"
        "x-lick-sig"   = $sig
        "x-lick-ts"    = "$ts"
    }
    try {
        $r    = Invoke-WebRequest -Uri $url -Method POST -Headers $hdr -Body $body -UseBasicParsing -TimeoutSec 30
        $snip = $r.Content.Substring(0, [Math]::Min(300, $r.Content.Length))
        return "[OK $($r.StatusCode)] $snip"
    } catch {
        $code = try { $_.Exception.Response.StatusCode.value__ } catch { "?" }
        $rbody = try { [System.IO.StreamReader]::new($_.Exception.Response.GetResponseStream()).ReadToEnd() } catch { "" }
        return "[FAIL $code] $rbody"
    }
}

function Invoke-JwtPost([string]$url, [string]$body) {
    $hdr = @{
        "Content-Type"  = "application/json"
        "Authorization" = "Bearer $JWT"
    }
    try {
        $r    = Invoke-WebRequest -Uri $url -Method POST -Headers $hdr -Body $body -UseBasicParsing -TimeoutSec 30
        $snip = $r.Content.Substring(0, [Math]::Min(300, $r.Content.Length))
        return "[OK $($r.StatusCode)] $snip"
    } catch {
        $code = try { $_.Exception.Response.StatusCode.value__ } catch { "?" }
        $rbody = try { [System.IO.StreamReader]::new($_.Exception.Response.GetResponseStream()).ReadToEnd() } catch { "" }
        return "[FAIL $code] $rbody"
    }
}

# =========================================================
# STEP 2 : GODMODE ACTIVATE  (LICK)
# =========================================================
Write-Host "`n=== STEP 2: GODMODE ACTIVATE (LICK) ==="
$r2 = Invoke-LickPost "$BASE_URL/api/v1/godmode/activate" '{"koreId":"KORE-SOVEREIGN-PRIME","godmode":true,"sovereignOverride":true}'
Write-Host "  $r2"

# =========================================================
# STEP 3 : SOVEREIGNTY ASSERT  (LICK)
# =========================================================
Write-Host "`n=== STEP 3: SOVEREIGNTY ASSERT (LICK) ==="
$r3 = Invoke-LickPost "$BASE_URL/api/v1/sovereignty/assert" '{"koreId":"KORE-SOVEREIGN-PRIME","mode":"FULL","godmode":true,"sovereignOverride":true}'
Write-Host "  $r3"

# =========================================================
# STEP 4 : SOVEREIGNTY FLEET GENESIS (JWT Bearer)
# =========================================================
Write-Host "`n=== STEP 4: SOVEREIGNTY FLEET GENESIS (JWT Bearer) ==="

Write-Host "  [4.1] Sovereignty Reassert"
$r41 = Invoke-JwtPost "$BASE_URL/api/v1/sovereignty/reassert" '{"mode":"FULL","godmode":true,"sovereignOverride":true,"superadminOverride":true}'
Write-Host "    $r41"

Write-Host "  [4.2] Fleet Deploy"
$r42 = Invoke-JwtPost "$BASE_URL/api/v1/fleet/deploy" '{"fleetSize":100,"sentinelArmed":true,"gbccArmed":true,"korsArmed":true,"godmode":true}'
Write-Host "    $r42"

Write-Host "  [4.3] Genesis Execute"
$r43 = Invoke-JwtPost "$BASE_URL/api/v1/genesis/execute" '{"seal":"KORE_GENESIS_SEAL","godmode":true,"sovereignOverride":true}'
Write-Host "    $r43"

Write-Host "  [4.4] Mesh Activate"
$r44 = Invoke-JwtPost "$BASE_URL/api/v1/mesh/activate" '{"meshType":"Global","godmode":true,"sovereignOverride":true}'
Write-Host "    $r44"

Write-Host "  [4.5] Node Authority"
$r45 = Invoke-JwtPost "$BASE_URL/api/v1/node/authority" '{"nodeType":"ALL","godmode":true,"sovereignOverride":true}'
Write-Host "    $r45"

Write-Host "  [4.6] LIFE Launch"
$r46 = Invoke-JwtPost "$BASE_URL/api/v1/life/launch" '{"globalScope":true,"godmode":true,"sovereignOverride":true}'
Write-Host "    $r46"

Write-Host "  [4.7] Global Resync"
$r47 = Invoke-JwtPost "$BASE_URL/api/v1/resync/global" '{"convertSimulations":true,"godmode":true,"sovereignOverride":true}'
Write-Host "    $r47"

Write-Host "  [4.8] Vault Sync"
$r48 = Invoke-JwtPost "$BASE_URL/api/v1/vault/sync" '{"global":true,"godmode":true}'
Write-Host "    $r48"

Write-Host "  [4.9] KoreISON SupaPak Activate (AllowAnonymous)"
try {
    $r49 = Invoke-WebRequest -Uri "$BASE_URL/api/v1/koreisonsupapak/activate" -Method POST `
        -Headers @{"Content-Type"="application/json"} -Body '{"godmode":true}' -UseBasicParsing -TimeoutSec 30
    Write-Host "    [OK $($r49.StatusCode)] $($r49.Content.Substring(0,[Math]::Min(300,$r49.Content.Length)))"
} catch {
    Write-Host "    [FAIL] $_"
}

# =========================================================
# STEP 5 : ORCHESTRATION RESYNC  (LICK)
# =========================================================
Write-Host "`n=== STEP 5: ORCHESTRATION RESYNC (LICK) ==="
$r5 = Invoke-LickPost "$BASE_URL/api/v1/orchestration/resync" '{"scope":"GLOBAL","godmode":true,"sovereignOverride":true}'
Write-Host "  $r5"

# =========================================================
# STEP 6 : NOSTRO HYDRATE  (LICK)
# =========================================================
Write-Host "`n=== STEP 6: NOSTRO HYDRATE (LICK) ==="
$r6 = Invoke-LickPost "$BASE_URL/api/v1/nostro/hydrate" '{"scope":"GLOBAL","godmode":true,"sovereignOverride":true}'
Write-Host "  $r6"

Write-Host "`n=== SOVEREIGN GENESIS FLEET ORCHESTRATOR v3 COMPLETE ==="
