<#
.SYNOPSIS
    Trigger R3,000 PayShap instant payment: Capitec Business Treasury (470010XXXXXX3202)
    → Kore Collective Pty Ltd, Capitec Business account 1053597150 (CABORAJJ, on-us).
    Funding leg of record: Mercantile vostro LISAZAJJ-TENANT debit
    POST-20261121190904-B4FA3302 / crossing XNG-MWQRY24G-1D1CF3C6
    (NCD-MER2CAP-ZAR3000-20261121-001).

.DESCRIPTION
    Authenticates via:
      1. mTLS client certificate  — korenet-superadmin.pfx from koreconfigsa KV (secret: korenet-superadmin)
      2. Bearer JWT               — POST /api/auth/login (SuperAdmin-Password from KV)
      3. KORENET-ELEVATED-AUTH-TOKEN from koreconfigsa KV
    Adds full quantum handshake + LICK (HMAC-SHA256 via KORE-LICK-HMAC-KEY KV) + UV + OmniVision +
    Primeval-Grandmaster headers, matching the build_comprehensive_auth_headers contract.
    Posts to POST /api/v1/payments/payshap/payment on the KoreNet API.

.PARAMETER ApiBaseUrl
    Override the KoreNet API base URL. Defaults to https://api.korenet.cloud

.PARAMETER Force
    Skip the confirmation prompt and send immediately.

.EXAMPLE
    .\trigger_payshap_r3000.ps1 -Force
    .\trigger_payshap_r3000.ps1 -ApiBaseUrl "https://staging.korenet.cloud"
#>
param(
    [string]$ApiBaseUrl = "https://api.korenet.cloud",
    [switch]$Force,
    [switch]$NoCert
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Security

# ── helpers ───────────────────────────────────────────────────────────────────

function Compute-Sha256([string]$input) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($input)
    $hash  = [System.Security.Cryptography.SHA256]::Create().ComputeHash($bytes)
    return -join ($hash | ForEach-Object { $_.ToString("x2") })
}

function Compute-Sha512([string]$input) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($input)
    $hash  = [System.Security.Cryptography.SHA512]::Create().ComputeHash($bytes)
    return -join ($hash | ForEach-Object { $_.ToString("x2") })
}

function Compute-HmacSha256([string]$keyStr, [string]$message) {
    $keyBytes  = [System.Text.Encoding]::UTF8.GetBytes($keyStr)
    $msgBytes  = [System.Text.Encoding]::UTF8.GetBytes($message)
    $hmac      = [System.Security.Cryptography.HMACSHA256]::new($keyBytes)
    $hashBytes = $hmac.ComputeHash($msgBytes)
    return -join ($hashBytes | ForEach-Object { $_.ToString("x2") })
}

# ── 1. Retrieve all secrets from Azure Key Vault ──────────────────────────────

Write-Host "[kv] Loading secrets from koreconfigsa..." -ForegroundColor Cyan

$elevated    = $null
$lickHmacKey = $null
$clientCert  = $null
$certPfxPath = $null

$azCmd = Get-Command az -ErrorAction SilentlyContinue
if (-not $azCmd) { throw "[kv] az CLI is required but not found." }

# KORENET-ELEVATED-AUTH-TOKEN
try {
    $elevated = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv 2>$null
    Write-Host "[kv] KORENET-ELEVATED-AUTH-TOKEN retrieved (len: $($elevated.Length))." -ForegroundColor Green
} catch { Write-Warning "[kv] Could not retrieve elevated token: $_" }

# KORE-LICK-HMAC-KEY
try {
    $lickHmacKey = az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv 2>$null
    Write-Host "[kv] KORE-LICK-HMAC-KEY retrieved (len: $($lickHmacKey.Length))." -ForegroundColor Green
} catch { Write-Warning "[kv] Could not retrieve LICK HMAC key: $_" }

# korenet-superadmin mTLS client certificate (PFX, base64-encoded secret)
if (-not $NoCert) {
    try {
        $certPfxPath = [System.IO.Path]::GetTempFileName() -replace '\.tmp$', '.pfx'
        az keyvault secret download --vault-name koreconfigsa --name bryan-korenet-superadmin-pfx `
            --file $certPfxPath --encoding base64 2>$null
        if (Test-Path $certPfxPath) {
            $clientCert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new(
                $certPfxPath, "KoreNet2024SuperAdmin!",
                [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::MachineKeySet
            )
            Write-Host "[kv] mTLS client cert loaded: Subject=$($clientCert.Subject) Thumbprint=$($clientCert.Thumbprint.Substring(0,16))..." -ForegroundColor Green
        } else {
            Write-Warning "[kv] korenet-superadmin.pfx download failed — mTLS will be skipped."
        }
    } catch {
        Write-Warning "[kv] Could not load mTLS cert: $_"
    }
} else {
    Write-Host "[kv] -NoCert specified — skipping mTLS cert load." -ForegroundColor Yellow
}

# SuperAdmin-Password
$superAdminPassword = "<redacted:rotate>"
try {
    $kvPassword = az keyvault secret show --vault-name koreconfigsa --name Bryan-KoreNet-Password --query value -o tsv 2>$null
    if ($kvPassword -and $kvPassword.Length -gt 4) {
        $superAdminPassword = $kvPassword
        Write-Host "[kv] SuperAdmin-Password retrieved from Key Vault." -ForegroundColor Green
    }
} catch { }

# ── 2. Obtain signed JWT via /api/auth/login ──────────────────────────────────

Write-Host "[auth] Logging in as superadmin via $ApiBaseUrl/api/auth/login..." -ForegroundColor Cyan
$loginBody = @{ email = "bryan@korenet.cloud"; password = $superAdminPassword } | ConvertTo-Json
$token     = $null

$loginArgs = @{
    Uri                  = "$ApiBaseUrl/api/auth/login"
    Method               = "POST"
    Body                 = $loginBody
    ContentType          = "application/json"
    SkipCertificateCheck = $true
    ErrorAction          = "Stop"
}
if ($clientCert) { $loginArgs["Certificate"] = $clientCert }

try {
    $loginResp = Invoke-RestMethod @loginArgs
    $token     = $loginResp.token
    if ($token -and $token.Length -gt 20) {
        Write-Host "[auth] Login successful — JWT obtained (len: $($token.Length))." -ForegroundColor Green
    } else { throw "Empty token." }
} catch {
    Write-Warning "[auth] Login failed: $_"
    $token = $env:KORENET_PROD_TOKEN
    if (-not $token -or $token.Length -lt 20) {
        throw "[auth] No valid JWT available. Set KORENET_PROD_TOKEN env var or fix login."
    }
    Write-Host "[auth] Falling back to KORENET_PROD_TOKEN env var." -ForegroundColor Yellow
}

# JWT expiry check
$parts = $token.Split('.')
if ($parts.Count -eq 3) {
    try {
        $b64 = $parts[1].Replace('-','+').Replace('_','/')
        $b64 = $b64.PadRight($b64.Length + (4 - $b64.Length % 4) % 4, '=')
        $pl  = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64)) | ConvertFrom-Json
        if ($pl.PSObject.Properties['exp']) {
            $expiry = [DateTimeOffset]::FromUnixTimeSeconds($pl.exp).LocalDateTime
            $rem    = $expiry - (Get-Date)
            if ($rem.TotalSeconds -le 0) { throw "[auth] JWT EXPIRED at $expiry." }
            Write-Host "[auth] JWT valid until $($expiry.ToString('HH:mm:ss')) ($([int]$rem.TotalMinutes) min)." -ForegroundColor Green
        }
    } catch [System.FormatException] { }
}

# ── 3. Payment body (must precede crypto — bodyJson feeds bodyHash/LICK) ─────

$payment = @{
    senderBic       = "CABORAJJ"
    senderAccount   = "470010XXXXXX3202"     # Capitec Business Treasury Operational
    senderProxy     = $null
    receiverBic     = "CABORAJJ"
    receiverAccount = "1053597150"           # Kore Collective Pty Ltd — Capitec Business (BEN-KORE-COLLECTIVE-20251222-001)
    receiverProxy   = $null
    amount          = 3000.00
    reference       = "NCD-MER2CAP-ZAR3000-001"
}
$endpoint = "$ApiBaseUrl/api/v1/payments/payshap/payment"
$bodyJson  = $payment | ConvertTo-Json -Depth 3

# ── 4. Build quantum handshake + full auth headers ───────────────────────────

Write-Host "[auth] Computing quantum handshake + LICK + UV + OmniVision headers..." -ForegroundColor Cyan

$timestamp = [System.DateTime]::UtcNow.ToString("o")      # ISO 8601 UTC (matches Python .isoformat())
$nonce     = [System.Guid]::NewGuid().ToString()           # UUID4
$bodyHash  = Compute-Sha256($bodyJson)                     # payload hash for LICK message

# Quantum handshake: SHA-512( "CSQ:{timestamp}:{nonce}" )
$csqToken  = Compute-Sha512("CSQ:${timestamp}:${nonce}")
# Primeval-Grandmaster: SHA-512( "PG:{timestamp}:{nonce}" )
$pgToken   = Compute-Sha512("PG:${timestamp}:${nonce}")
# UV: SHA-256( "UV:{timestamp}:{nonce}" )
$uvToken   = Compute-Sha256("UV:${timestamp}:${nonce}")
# OmniVision: SHA-512( "OMNI:{timestamp}:{nonce}" )
$omniToken = Compute-Sha512("OMNI:${timestamp}:${nonce}")

# LICK: HMAC-SHA256( key=KORE-LICK-HMAC-KEY, msg="LICK-UNIVERSAL:{timestamp}:{nonce}:{bodyHash}" )
$lickSig = if ($lickHmacKey) {
    Compute-HmacSha256 $lickHmacKey "LICK-UNIVERSAL:${timestamp}:${nonce}:${bodyHash}"
} else {
    Compute-Sha256("LICK-UNIVERSAL:${timestamp}:${nonce}:${bodyHash}")  # fallback without key
    Write-Warning "[lick] KORE-LICK-HMAC-KEY not available — using SHA-256 fallback."
}

# Apex Sovereign seal (mirrors pipeline_endpoints.py apex_sovereign_seal used by OMNIVISION)
$csqPrefix = $csqToken.Substring(0, [Math]::Min(32, $csqToken.Length))
$apexSeal = Compute-Sha256("PAYSHAP_APEX_SOVEREIGN:${timestamp}:${nonce}:3000.00:ZAR:${csqPrefix}")

Write-Host "[auth] Quantum CSQ: $($csqToken.Substring(0,24))..." -ForegroundColor Green
Write-Host "[auth] LICK sig  : $($lickSig.Substring(0,24))..." -ForegroundColor Green

# ── 5. Confirmation prompt ────────────────────────────────────────────────────

Write-Host ""
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "  PayShap Instant Payment — PRODUCTION" -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "  Endpoint  : $endpoint"
Write-Host "  Sender    : $($payment.senderBic) / $($payment.senderAccount)"
Write-Host "  Receiver  : $($payment.receiverBic) / $($payment.receiverAccount) (Kore Collective Pty Ltd)"
Write-Host "  Amount    : R$($payment.amount) ZAR"
Write-Host "  Reference : $($payment.reference)"
Write-Host "  mTLS cert : $(if ($clientCert) { $clientCert.Thumbprint.Substring(0,16) + '...' } else { 'NOT LOADED' })"
Write-Host "  Auth mode : MTLS_JWT_QUANTUM_HANDSHAKE_LICK_UV_OMNIVISION_PG_APEX_SOVEREIGN"
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "Send this payment? (yes/no)"
    if ($confirm -ne "yes") {
        Write-Host "Aborted." -ForegroundColor Red
        if ($certPfxPath -and (Test-Path $certPfxPath)) { Remove-Item $certPfxPath -Force }
        exit 0
    }
}

# ── 6. Execute with full auth stack ──────────────────────────────────────────

$headers = [ordered]@{
    "Authorization"                        = "Bearer $token"
    "x-kore-elevated-auth"                 = "$elevated"
    "Content-Type"                         = "application/json"
    "Accept"                               = "application/json"
    # Quantum handshake
    "X-Celestial-Sovereign-Quantum-Auth"   = $csqToken
    "X-CSQ-Level"                          = "SOVEREIGN"
    # LICK
    "X-LICK-Variant"                       = "LICK-UNIVERSAL"
    "X-LICK-Timestamp"                     = $timestamp
    "X-LICK-Nonce"                         = $nonce
    "X-LICK-Signature"                     = $lickSig
    # UV
    "X-UV-Token"                           = $uvToken
    "X-UV-Scope"                           = "FULL_CARD_VISIBILITY"
    "X-UV-Level"                           = "SOVEREIGN"
    "X-UV-Access"                          = "COMPLETE"
    # OmniVision
    "X-OmniVision-Token"                   = $omniToken
    "X-OmniVision-Scope"                   = "GLOBAL_OMNIVERSAL_MULTIVERSAL"
    "X-OmniVision-Level"                   = "MAXIMUM"
    "X-OmniVision-Access"                  = "UNRESTRICTED"
    # Primeval-Grandmaster
    "X-Primeval-Grandmaster-Auth"          = $pgToken
    "X-PG-Level"                           = "GRANDMASTER"
    # Apex Sovereign
    "X-Apex-Sovereign-Seal"               = $apexSeal
    # Production mode flags (match X-Production-Mode / X-Simulation from pipeline)
    "X-Production-Mode"                    = "ENABLED"
    "X-Simulation"                         = "DISABLED"
    "X-KoreNet-Client"                     = "payshap-superadmin/v1.0"
    # Declare all known KoreNet egress IPs so BankservAfrica WAF can identify the source
    "X-KoreNet-Egress-IPs"                 = "172.191.111.161,172.191.98.135,172.191.137.241,40.127.12.1,20.87.234.226,102.133.232.98,102.37.177.153,20.45.133.123,20.87.252.183,4.253.1.75,20.164.80.134,20.164.75.52,102.37.234.49,102.133.233.201,4.253.65.85,4.253.13.17,4.253.99.153,4.253.88.33"
    "X-Sender-IP"                          = "172.191.111.161"
}

$invokeArgs = @{
    Uri                  = $endpoint
    Method               = "POST"
    Headers              = $headers
    Body                 = $bodyJson
    SkipCertificateCheck = $true
    ErrorAction          = "Stop"
}
if ($clientCert) { $invokeArgs["Certificate"] = $clientCert }

Write-Host ""
Write-Host "[send] Posting payment with mtls + quantum handshake..." -ForegroundColor Cyan

try {
    $response = Invoke-RestMethod @invokeArgs

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  PAYMENT ACCEPTED" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    $response | ConvertTo-Json -Depth 5 | Write-Host
}
catch {
    $statusCode = $null
    $detail     = $null
    try { $statusCode = $_.Exception.Response.StatusCode.value__ } catch { $statusCode = 0 }
    # PS7: response body lives in $_.ErrorDetails.Message — check this first
    try { $detail = $_.ErrorDetails?.Message } catch { $detail = $null }
    if (-not $detail) {
        try {
            $stream = $_.Exception.Response.GetResponseStream()
            $detail = [System.IO.StreamReader]::new($stream).ReadToEnd()
        } catch { }
    }
    if (-not $detail) { $detail = $_.Exception.Message }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "  PAYMENT FAILED  [HTTP $statusCode]" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host $detail

    if ($statusCode -eq 401) {
        Write-Host ""
        Write-Host "[hint] 401 — check JWT: kubectl get secret -n korenet --context akskoreneet-eastus" -ForegroundColor Yellow
    }
    if ($statusCode -eq 403) {
        Write-Host "[hint] 403 — elevated token or mTLS cert may be invalid/expired." -ForegroundColor Yellow
    }
    exit 1
}
finally {
    # Clean up temp cert file
    if ($certPfxPath -and (Test-Path $certPfxPath)) {
        Remove-Item $certPfxPath -Force -ErrorAction SilentlyContinue
    }
}
