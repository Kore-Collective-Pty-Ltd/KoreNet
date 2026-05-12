# SOVEREIGN GENESIS FLEET ORCHESTRATOR -- Full Stack Invocation
# ---
# 1. Health checks (anonymous)
# 2. GODMODE activate  (LICK auth)
# 3. Sovereignty assert (LICK auth)
# 4. Sovereignty reassert, Fleet deploy, Genesis execute,
#    Mesh activate, Node authority, LIFE launch, Global resync,
#    Vault sync (JWT Bearer)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$BASE    = "https://api.korenet.cloud"
$KORE_ID = "KORE-SOVEREIGN-PRIME"

function Write-Header { param($msg) Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Write-OK     { param($msg) Write-Host "  [OK]  $msg" -ForegroundColor Green }
function Write-Fail   { param($msg) Write-Host "  [FAIL] $msg" -ForegroundColor Red }
function Write-Info   { param($msg) Write-Host "        $msg" -ForegroundColor Gray }

# LICK HMAC-SHA256 signer matching Common.Fabric.Security.LickHmac:
#   canonical = JSON.minify(body)
#   msg       = canonical + "\n" + ts  (ts = unix seconds as long)
#   sig       = HMAC-SHA256(key, msg).hexlower()
function Get-LickHeaders {
    param([string]$BodyJson, [byte[]]$KeyBytes)
    $ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    try {
        $parsed = [System.Text.Json.JsonDocument]::Parse($BodyJson)
        $opts   = New-Object System.Text.Json.JsonSerializerOptions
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

function Get-LickKeyBytes { param([string]$raw)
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
            $encoded = (& $kubectlPath get secret $secretRef.Name -n $secretRef.Namespace -o "jsonpath={.data.$($secretRef.Key)}" 2>&1) | Out-String
            $encoded = $encoded.Trim()
            if ($LASTEXITCODE -eq 0 -and $encoded -ne "") {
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
    $keyBytes = [System.Text.Encoding]::UTF8.GetBytes($secret)
    $now      = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $exp      = $now + 7200
    $header   = '{"alg":"HS256","typ":"JWT"}'
    $payload  = "{`"iss`":`"korenet.cloud`",`"aud`":`"api.korenet.cloud`",`"iat`":$now,`"nbf`":$now,`"exp`":$exp,`"sub`":`"bryan@korenet.cloud`",`"email`":`"bryan@korenet.cloud`",`"name`":`"Bryan Maiden`",`"preferred_username`":`"bryan@korenet.cloud`",`"purpose`":`"session`",`"auth_time`":`"$now`",`"mfa_verified`":`"true`",`"role`":`"superadmin`",`"roles`":`"superadmin,transfers.read,transfers.write,vault.read,vault.write,accounts.read,accounts.write,monitoring.read,orchestration.read,blockchain:production`",`"permissions`":`"transfer:execute,vault:read,vault:update,admin:all`"}"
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

function Invoke-Sovereign {
    param([string]$Method = "GET", [string]$Path, [string]$Body = $null, [hashtable]$Headers = @{})
    $url = "$BASE/$Path"
    try {
        $params = @{ Method = $Method; Uri = $url; Headers = $Headers }
        if ($Body) {
            $params.Body        = $Body
            $params.ContentType = "application/json"
        }
        $response = Invoke-RestMethod @params
        return @{ Ok = $true; Data = $response }
    } catch {
        $status = $null
        try { $status = [int]$_.Exception.Response.StatusCode } catch {}
        $detail = ""
        try { $detail = $_.ErrorDetails.Message } catch {}
        return @{ Ok = $false; Status = $status; Error = $_.Exception.Message; Detail = $detail }
    }
}

# ========================================================================
# STEP 0 -- Fetch credentials from Kubernetes
# ========================================================================
Write-Header "STEP 0: Fetching credentials from Kubernetes"

$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"

$jwtSigningSecret = Resolve-JwtSigningSecret $kubectl
if (-not [string]::IsNullOrWhiteSpace($jwtSigningSecret)) {
    $JWT = New-KoreNetJwt $jwtSigningSecret
    Write-OK "Fresh JWT generated from current signing secret"
}

if ([string]::IsNullOrWhiteSpace($JWT)) {
    $jwtB64 = (& $kubectl get secret korenet-jwt-secrets -n default -o "jsonpath={.data.korenet-prod-token}" 2>&1) | Out-String
    $jwtB64 = $jwtB64.Trim()
    if ($LASTEXITCODE -eq 0 -and $jwtB64 -ne "") {
        try {
            $JWT = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($jwtB64))
            Write-Info "Using pre-issued JWT token fallback"
        } catch {
            Write-Fail "JWT base64 decode error: $_"
            $JWT = $env:KORENET_PROD_TOKEN
        }
    } else {
        Write-Fail "kubectl korenet-jwt-secrets failed (exit=$LASTEXITCODE). Trying env var."
        $JWT = $env:KORENET_PROD_TOKEN
    }
}
if ([string]::IsNullOrWhiteSpace($JWT)) {
    Write-Fail "JWT token NOT available -- JWT endpoints will be skipped"
} else {
    Write-OK "JWT ready (starts: $($JWT.Substring(0,[Math]::Min(30,$JWT.Length)))...)"
}

$lickB64 = (& $kubectl get secret koreconfigsa-secrets -n korenet -o "jsonpath={.data.KORE-LICK-HMAC-KEY}" 2>&1) | Out-String
$lickB64 = $lickB64.Trim()
if ($LASTEXITCODE -eq 0 -and $lickB64 -ne "") {
    try {
        $LICK_RAW = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($lickB64))
        Write-OK "LICK key retrieved ($($LICK_RAW.Length) chars)"
    } catch {
        Write-Fail "LICK base64 decode error: $_"
        $LICK_RAW = $env:KORE_LICK_HMAC_KEY
    }
} else {
    Write-Fail "kubectl koreconfigsa-secrets failed (exit=$LASTEXITCODE). Trying env var."
    $LICK_RAW = $env:KORE_LICK_HMAC_KEY
}

if ([string]::IsNullOrWhiteSpace($LICK_RAW)) {
    Write-Fail "LICK key NOT available -- LICK endpoints will be skipped"
    $LICK_KEY_BYTES = $null
} else {
    $LICK_KEY_BYTES = Get-LickKeyBytes $LICK_RAW
    Write-OK "LICK key bytes ready ($($LICK_KEY_BYTES.Length) bytes)"
}

# ========================================================================
# STEP 1 -- Anonymous health checks
# ========================================================================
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
        Write-OK "$ep  => service=$($r.Data.service)  status=$($r.Data.status)  version=$($r.Data.version)"
    } else {
        Write-Fail "$ep  => HTTP $($r.Status)  $($r.Error)"
        if ($r.Detail) { Write-Info $r.Detail }
    }
}

# ========================================================================
# STEP 2 -- GODMODE Activate (LICK auth, AllowAnonymous)
# ========================================================================
Write-Header "STEP 2: GODMODE Activate (LICK)"

if ($null -ne $LICK_KEY_BYTES) {
    $body    = '{"koreId":"' + $KORE_ID + '","godmode":true,"sovereignOverride":true}'
    $lick    = Get-LickHeaders -BodyJson $body -KeyBytes $LICK_KEY_BYTES
    $headers = @{ "x-lick-sig" = $lick.Sig; "x-lick-ts" = $lick.Ts }
    $r       = Invoke-Sovereign -Method POST -Path "api/v1/godmode/activate" -Body $body -Headers $headers
    if ($r.Ok) {
        Write-OK "GODMODE activated"
        Write-Info ($r.Data | ConvertTo-Json -Depth 4 -Compress)
    } else {
        Write-Fail "GODMODE activate => HTTP $($r.Status)  $($r.Error)"
        if ($r.Detail) { Write-Info $r.Detail }
    }
} else {
    Write-Fail "Skipped -- LICK key unavailable"
}

# ========================================================================
# STEP 3 -- Sovereignty Assert (LICK auth, AllowAnonymous)
# ========================================================================
Write-Header "STEP 3: Sovereignty Assert (LICK)"

if ($null -ne $LICK_KEY_BYTES) {
    $body    = '{"koreId":"' + $KORE_ID + '","mode":"FULL","godmode":true,"sovereignOverride":true}'
    $lick    = Get-LickHeaders -BodyJson $body -KeyBytes $LICK_KEY_BYTES
    $headers = @{ "x-lick-sig" = $lick.Sig; "x-lick-ts" = $lick.Ts }
    $r       = Invoke-Sovereign -Method POST -Path "api/v1/sovereignty/assert" -Body $body -Headers $headers
    if ($r.Ok) {
        Write-OK "Sovereignty ASSERTED"
        Write-Info ($r.Data | ConvertTo-Json -Depth 4 -Compress)
    } else {
        Write-Fail "Sovereignty assert => HTTP $($r.Status)  $($r.Error)"
        if ($r.Detail) { Write-Info $r.Detail }
    }
} else {
    Write-Fail "Skipped -- LICK key unavailable"
}

# ========================================================================
# JWT-authenticated helper
# ========================================================================
function Invoke-JwtPost {
    param([string]$Path, [string]$Body, [string]$Label)
    Write-Info "  -> $Label"
    if ([string]::IsNullOrWhiteSpace($JWT)) {
        Write-Fail "$Label -- Skipped (JWT unavailable)"
        return
    }
    $headers = @{ "Authorization" = "Bearer $JWT" }
    $r       = Invoke-Sovereign -Method POST -Path $Path -Body $Body -Headers $headers
    if ($r.Ok) {
        Write-OK "$Label"
        Write-Info ($r.Data | ConvertTo-Json -Depth 4 -Compress)
    } else {
        Write-Fail "$Label => HTTP $($r.Status)  $($r.Error)"
        if ($r.Detail) { Write-Info $r.Detail }
    }
}

# ========================================================================
# STEP 4 -- Full JWT sovereign stack
# ========================================================================
Write-Header "STEP 4: Full Sovereign Stack (JWT Bearer)"

# 4.1 Sovereignty Reassert
Invoke-JwtPost -Label "4.1 Sovereignty Reassert" `
    -Path "api/v1/sovereignty/reassert" `
    -Body '{"mode":"FULL","godmode":true,"sovereignOverride":true,"superadminOverride":true}'

# 4.2 Fleet Deploy
Invoke-JwtPost -Label "4.2 Fleet Deploy" `
    -Path "api/v1/fleet/deploy" `
    -Body '{"fleetSize":100,"sentinelArmed":true,"gbccArmed":true,"korsArmed":true,"godmode":true}'

# 4.3 Genesis Execute
Invoke-JwtPost -Label "4.3 Genesis Execute" `
    -Path "api/v1/genesis/execute" `
    -Body '{"seal":"KORE_GENESIS_SEAL","godmode":true,"sovereignOverride":true}'

# 4.4 Mesh Activate
Invoke-JwtPost -Label "4.4 Mesh Activate" `
    -Path "api/v1/mesh/activate" `
    -Body '{"meshType":"Global","godmode":true,"sovereignOverride":true}'

# 4.5 Node Authority
Invoke-JwtPost -Label "4.5 Node Authority" `
    -Path "api/v1/node/authority" `
    -Body '{"nodeType":"ALL","godmode":true,"sovereignOverride":true}'

# 4.6 LIFE Launch
Invoke-JwtPost -Label "4.6 LIFE Launch" `
    -Path "api/v1/life/launch" `
    -Body '{"globalScope":true,"godmode":true,"sovereignOverride":true}'

# 4.7 Global Resync
Invoke-JwtPost -Label "4.7 Global Resync" `
    -Path "api/v1/resync/global" `
    -Body '{"convertSimulations":true,"godmode":true,"sovereignOverride":true}'

# 4.8 Vault Sync
Invoke-JwtPost -Label "4.8 Vault Sync" `
    -Path "api/v1/vault/sync" `
    -Body '{"global":true,"godmode":true}'

# 4.9 KoreISON SupaPak Activate
Invoke-JwtPost -Label "4.9 KoreISON SupaPak Activate" `
    -Path "api/v1/koreisonsupapak/activate" `
    -Body '{"godmode":true}'

Write-Header "SOVEREIGN GENESIS FLEET STACK -- COMPLETE"
