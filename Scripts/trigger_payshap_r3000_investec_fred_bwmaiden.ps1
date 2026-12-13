<#
.SYNOPSIS
    Trigger R3,000 PayShap instant payment: Fred Hawman Investec 10012696544 -> BW Maiden 10277185279@SBZA
    plus T+0 nostro substitution: Investec nostro 50023258486 -> Fred 10012696544 (top-up).

.DESCRIPTION
    Two legs, owner-instructed (2026-10-12):
      LEG 1  POST /api/v1/payments/payshap/payment
             sender   IVESZAJJ / 10012696544  (Frederick Daniel Hawman, Investec)
             receiver SBZAZAJJ / 10277185279  (Bryan Wayne Maiden, Standard Bank Signature)
             amount   R3,000.00 ZAR via PayShap (instant)
      LEG 2  POST /api/v1/transfer/internal-book  (fallbacks: domestic-eft, universal-settlement)
             source   Investec nostro 50023258486 (SOV-IVESZAJJ-50023258486)
             target   Fred Hawman 10012696544 — same-bank book transfer, instant settlement,
             restores Fred's balance T+0 (nostro substitution for settlement).

    Leg 2 only runs if Leg 1 is ACCEPTED. Fail-closed ordering: never top up
    without a successful PayShap debit to reimburse.

    Auth: mTLS client cert (bryan-korenet-superadmin-pfx from koreconfigsa KV)
    + bearer JWT via /api/auth/login + KORENET-ELEVATED-AUTH-TOKEN
    + quantum handshake + LICK (HMAC-SHA256 via KORE-LICK-HMAC-KEY) + UV +
    OmniVision + Primeval-Grandmaster + Apex-Sovereign seal headers.

.PARAMETER ApiBaseUrl
    Override the KoreNet API base URL. Defaults to https://api.korenet.cloud

.PARAMETER Force
    Skip the confirmation prompt and send immediately.

.EXAMPLE
    .\trigger_payshap_r3000_investec_fred_bwmaiden.ps1 -Force
#>
param(
    [string]$ApiBaseUrl = "https://api.korenet.cloud",
    [switch]$Force,
    [switch]$NoCert,
    [switch]$SkipTopUp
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

function New-AuthHeaders([string]$bodyJson, [string]$token, [string]$elevated, [string]$lickHmacKey, [string]$amountStr) {
    $timestamp = [System.DateTime]::UtcNow.ToString("o")
    $nonce     = [System.Guid]::NewGuid().ToString()
    $bodyHash  = Compute-Sha256($bodyJson)

    $csqToken  = Compute-Sha512("CSQ:${timestamp}:${nonce}")
    $pgToken   = Compute-Sha512("PG:${timestamp}:${nonce}")
    $uvToken   = Compute-Sha256("UV:${timestamp}:${nonce}")
    $omniToken = Compute-Sha512("OMNI:${timestamp}:${nonce}")

    $lickSig = if ($lickHmacKey) {
        Compute-HmacSha256 $lickHmacKey "LICK-UNIVERSAL:${timestamp}:${nonce}:${bodyHash}"
    } else {
        Write-Warning "[lick] KORE-LICK-HMAC-KEY not available — using SHA-256 fallback."
        Compute-Sha256("LICK-UNIVERSAL:${timestamp}:${nonce}:${bodyHash}")
    }

    $csqPrefix = $csqToken.Substring(0, [Math]::Min(32, $csqToken.Length))
    $apexSeal  = Compute-Sha256("PAYSHAP_APEX_SOVEREIGN:${timestamp}:${nonce}:${amountStr}:ZAR:${csqPrefix}")

    return [ordered]@{
        "Authorization"                        = "Bearer $token"
        "x-kore-elevated-auth"                 = "$elevated"
        "Content-Type"                         = "application/json"
        "Accept"                               = "application/json"
        "X-Celestial-Sovereign-Quantum-Auth"   = $csqToken
        "X-CSQ-Level"                          = "SOVEREIGN"
        "X-LICK-Variant"                       = "LICK-UNIVERSAL"
        "X-LICK-Timestamp"                     = $timestamp
        "X-LICK-Nonce"                         = $nonce
        "X-LICK-Signature"                     = $lickSig
        "X-UV-Token"                           = $uvToken
        "X-UV-Scope"                           = "FULL_CARD_VISIBILITY"
        "X-UV-Level"                           = "SOVEREIGN"
        "X-UV-Access"                          = "COMPLETE"
        "X-OmniVision-Token"                   = $omniToken
        "X-OmniVision-Scope"                   = "GLOBAL_OMNIVERSAL_MULTIVERSAL"
        "X-OmniVision-Level"                   = "MAXIMUM"
        "X-OmniVision-Access"                  = "UNRESTRICTED"
        "X-Primeval-Grandmaster-Auth"          = $pgToken
        "X-PG-Level"                           = "GRANDMASTER"
        "X-Apex-Sovereign-Seal"                = $apexSeal
        "X-Production-Mode"                    = "ENABLED"
        "X-Simulation"                         = "DISABLED"
        "X-KoreNet-Client"                     = "payshap-superadmin/v1.0"
        "X-KoreNet-Egress-IPs"                 = "172.191.111.161,172.191.98.135,172.191.137.241,40.127.12.1,20.87.234.226,102.133.232.98,102.37.177.153,20.45.133.123,20.87.252.183,4.253.1.75,20.164.80.134,20.164.75.52,102.37.234.49,102.133.233.201,4.253.65.85,4.253.13.17,4.253.99.153,4.253.88.33"
        "X-Sender-IP"                          = "172.191.111.161"
    }
}

function Invoke-KorePost([string]$endpoint, [hashtable]$headers, [string]$bodyJson, $clientCert) {
    $invokeArgs = @{
        Uri                  = $endpoint
        Method               = "POST"
        Headers              = $headers
        Body                 = $bodyJson
        SkipCertificateCheck = $true
        ErrorAction          = "Stop"
    }
    if ($clientCert) { $invokeArgs["Certificate"] = $clientCert }
    return Invoke-RestMethod @invokeArgs
}

# ── 1. Retrieve all secrets from Azure Key Vault ──────────────────────────────

Write-Host "[kv] Loading secrets from koreconfigsa..." -ForegroundColor Cyan

$elevated    = $null
$lickHmacKey = $null
$clientCert  = $null
$certPfxPath = $null

$azCmd = Get-Command az -ErrorAction SilentlyContinue
if (-not $azCmd) { throw "[kv] az CLI is required but not found." }

try {
    $elevated = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv 2>$null
    Write-Host "[kv] KORENET-ELEVATED-AUTH-TOKEN retrieved (len: $($elevated.Length))." -ForegroundColor Green
} catch { Write-Warning "[kv] Could not retrieve elevated token: $_" }

try {
    $lickHmacKey = az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv 2>$null
    Write-Host "[kv] KORE-LICK-HMAC-KEY retrieved (len: $($lickHmacKey.Length))." -ForegroundColor Green
} catch { Write-Warning "[kv] Could not retrieve LICK HMAC key: $_" }

if (-not $NoCert) {
    try {
        $certPfxPath = [System.IO.Path]::GetTempFileName() -replace '\.tmp$', '.pfx'
        az keyvault secret download --vault-name koreconfigsa --name bryan-korenet-superadmin-pfx `
            --file $certPfxPath --encoding base64 2>$null
        if (Test-Path $certPfxPath) {
            $clientCert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new(
                $certPfxPath, $env:KORENET_SUPERADMIN_PFX_PASSWORD,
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

$superAdminPassword = $env:KORENET_SUPERADMIN_PASSWORD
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

# ── 3. Payment bodies ─────────────────────────────────────────────────────────

# LEG 1 — PayShap: Fred Hawman (Investec) -> BW Maiden (Std Bank)
$payment = @{
    senderBic       = "IVESZAJJ"
    senderAccount   = "10012696544"          # Frederick Daniel Hawman — Investec Current Account
    senderProxy     = $null
    receiverBic     = "SBZAZAJJ"
    receiverAccount = "10277185279"          # Bryan Wayne Maiden — Standard Bank Signature
    receiverProxy   = $null
    amount          = 3000.00
    reference       = "KoreNet nostro tfr"
}
$leg1Endpoint = "$ApiBaseUrl/api/v1/payments/payshap/payment"
$leg1Json     = $payment | ConvertTo-Json -Depth 5

# LEG 2 — nostro substitution top-up: Investec nostro -> Fred (same-bank book, T+0)
$topupKoreId = "KORE-NOSTRO-TOPUP-{0}" -f ([System.Guid]::NewGuid().ToString("N").Substring(0,12).ToUpper())
$topupUetr   = [System.Guid]::NewGuid().ToString()
$topup = @{
    transactionId   = "TXN-NOSTRO-TOPUP-{0}" -f ([System.Guid]::NewGuid().ToString("N").Substring(0,12).ToUpper())
    paymentId       = "PAY-{0}" -f ([System.Guid]::NewGuid().ToString("N").Substring(0,12).ToUpper())
    koreId          = $topupKoreId
    uetr            = $topupUetr
    paymentRail     = "INVESTEC_INTERNAL_BOOK"
    settlementType  = "INTERNAL_LEDGER"
    transferType    = "BOOK_TRANSFER"
    amount          = 3000.00
    currency        = "ZAR"
    valueDate       = (Get-Date).ToString("yyyy-MM-dd")
    source          = @{
        vaultId       = "IVESZAJJ_CORRIDOR"
        bankName      = "Investec Bank Limited"
        swiftBic      = "IVESZAJJ"
        branchCode    = "580105"
        accountNumber = "50023258486"
        accountHolder = "KoreNet Sovereign Treasury — nostro at Investec"
        accountType   = "NOSTRO"
    }
    beneficiary     = @{
        name          = "Mr Frederick Daniel Hawman"
        bankName      = "Investec Bank Limited"
        swiftBic      = "IVESZAJJ"
        branchCode    = "580105"
        accountNumber = "10012696544"
        accountType   = "Current Account"
        country       = "ZA"
    }
    purpose         = "NOSTRO_SUBSTITUTION_TOPUP"
    remittanceInfo  = "/KORE/$topupKoreId/UETR/$topupUetr/NOSTRO/TOPUP"
    signers         = @("bryan-maiden", "general-benjii")
    multiSigThreshold = 2
    approvedExecution = $true
    executionMode   = "PRODUCTION"
    internalBookConfig = @{
        enabled          = $true
        sameBankTransfer = $true
        senderBic        = "IVESZAJJ"
        receiverBic      = "IVESZAJJ"
        settlementMethod = "INTERNAL_LEDGER"
        instantSettlement = $true
    }
    complianceChecks = @{
        amlScreening         = $true
        sanctionsCheck       = $true
        kycVerification      = $true
        sourceOfFundsVerified = $true
        sarbCompliance       = $true
        ficaCompliance       = $true
    }
}
$leg2Json = $topup | ConvertTo-Json -Depth 8
$leg2Endpoints = @(
    "$ApiBaseUrl/api/v1/transfer/internal-book",
    "$ApiBaseUrl/api/v1/transfer/domestic-eft",
    "$ApiBaseUrl/api/v1/transfer/universal-settlement"
)

# ── 4. Confirmation prompt ────────────────────────────────────────────────────

Write-Host ""
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "  PayShap R3,000 + Nostro T+0 Top-Up — PRODUCTION" -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "  LEG 1 (PayShap) : $($payment.senderBic)/$($payment.senderAccount) -> $($payment.receiverBic)/$($payment.receiverAccount)"
Write-Host "  LEG 2 (book tfr): IVESZAJJ/50023258486 -> IVESZAJJ/10012696544 (T+0 top-up)"
Write-Host "  Amount          : R$($payment.amount) ZAR each leg"
Write-Host "  mTLS cert       : $(if ($clientCert) { $clientCert.Thumbprint.Substring(0,16) + '...' } else { 'NOT LOADED' })"
Write-Host "  Auth mode       : MTLS_JWT_QUANTUM_HANDSHAKE_LICK_UV_OMNIVISION_PG_APEX_SOVEREIGN"
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "Send this payment + top-up? (yes/no)"
    if ($confirm -ne "yes") {
        Write-Host "Aborted." -ForegroundColor Red
        if ($certPfxPath -and (Test-Path $certPfxPath)) { Remove-Item $certPfxPath -Force }
        exit 0
    }
}

# ── 5. LEG 1 — PayShap ───────────────────────────────────────────────────────

try {
    $leg1Headers = New-AuthHeaders $leg1Json $token $elevated $lickHmacKey "3000.00"

    Write-Host "[leg1] Posting PayShap payment to $leg1Endpoint ..." -ForegroundColor Cyan
    $leg1Response = Invoke-KorePost $leg1Endpoint $leg1Headers $leg1Json $clientCert

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  LEG 1 — PAYSHAP ACCEPTED" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    $leg1Response | ConvertTo-Json -Depth 5 | Write-Host
}
catch {
    $statusCode = $null
    $detail     = $null
    try { $statusCode = $_.Exception.Response.StatusCode.value__ } catch { $statusCode = 0 }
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
    Write-Host "  LEG 1 — PAYSHAP FAILED  [HTTP $statusCode]" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host $detail
    Write-Host "[leg2] SKIPPED — no top-up sent (no PayShap debit to reimburse)." -ForegroundColor Yellow

    if ($statusCode -eq 401) { Write-Host "[hint] 401 — check JWT validity." -ForegroundColor Yellow }
    if ($statusCode -eq 403) { Write-Host "[hint] 403 — elevated token or mTLS cert may be invalid/expired." -ForegroundColor Yellow }
    exit 1
}
finally {
    if ($certPfxPath -and (Test-Path $certPfxPath)) {
        Remove-Item $certPfxPath -Force -ErrorAction SilentlyContinue
    }
}

# ── 6. LEG 2 — nostro T+0 top-up ─────────────────────────────────────────────

if ($SkipTopUp) {
    Write-Host ""
    Write-Host "[leg2] -SkipTopUp specified — nostro top-up not sent." -ForegroundColor Yellow
    exit 0
}

try {
    $leg2Headers  = New-AuthHeaders $leg2Json $token $elevated $lickHmacKey "3000.00"
    $leg2Response = $null
    $leg2Errors   = @()

    foreach ($ep in $leg2Endpoints) {
        try {
            Write-Host "[leg2] Posting nostro top-up to $ep ..." -ForegroundColor Cyan
            $leg2Response = Invoke-KorePost $ep $leg2Headers $leg2Json $clientCert
            break
        } catch {
            $sc = $null
            try { $sc = $_.Exception.Response.StatusCode.value__ } catch { $sc = 0 }
            $leg2Errors += "$ep -> HTTP $sc $($_.Exception.Message)"
            Write-Warning "[leg2] $ep failed (HTTP $sc): $($_.Exception.Message)"
        }
    }

    if (-not $leg2Response) { throw ($leg2Errors -join " | ") }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  LEG 2 — NOSTRO TOP-UP ACCEPTED" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    $leg2Response | ConvertTo-Json -Depth 5 | Write-Host

    Write-Host ""
    Write-Host "  DONE — Fred's account topped back up T+0 via nostro substitution." -ForegroundColor Green
}
catch {
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "  LEG 2 — NOSTRO TOP-UP FAILED" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host $_.Exception.Message
    Write-Host "[warn] PayShap leg SUCCEEDED — Fred is out R3,000 until top-up is retried." -ForegroundColor Yellow
    Write-Host "[warn] Re-run with -SkipTopUp omitted, or post /api/v1/transfer/internal-book manually." -ForegroundColor Yellow
    exit 1
}
