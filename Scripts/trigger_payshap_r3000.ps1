<#
.SYNOPSIS
    Trigger R3,000 PayShap instant payment: Capitec Business Treasury → 0607430003@FNB

.DESCRIPTION
    Authenticates via POST /api/auth/login to obtain a signed JWT bearer token.
    Also retrieves KORENET-ELEVATED-AUTH-TOKEN from Azure Key Vault (koreconfigsa).
    Falls back to KORENET_PROD_TOKEN env var if login fails.
    Posts to POST /api/v1/payments/payshap/payment on the KoreNet API.

.PARAMETER ApiBaseUrl
    Override the KoreNet API base URL. Defaults to https://api.korenet.cloud

.PARAMETER Force
    Skip the confirmation prompt and send immediately.

.EXAMPLE
    .\trigger_payshap_r3000.ps1
    .\trigger_payshap_r3000.ps1 -Force
    .\trigger_payshap_r3000.ps1 -ApiBaseUrl "https://staging.korenet.cloud"
#>
param(
    [string]$ApiBaseUrl = "https://api.korenet.cloud",
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ── 1. Token retrieval ────────────────────────────────────────────────────────

function Get-KoreSecrets {
    # Returns [bearerToken, elevatedToken]
    # bearer  = signed JWT from POST /api/auth/login (bryan@korenet.cloud)
    # elevated = KORENET-ELEVATED-AUTH-TOKEN from koreconfigsa KV
    $azCmd = Get-Command az -ErrorAction SilentlyContinue
    $elevated = $null

    if ($azCmd) {
        Write-Host "[auth] Retrieving elevated token from koreconfigsa..." -ForegroundColor Cyan
        try {
            $elevated = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv 2>$null
            if ($elevated -and $elevated.Length -gt 20) {
                Write-Host "[auth] KORENET-ELEVATED-AUTH-TOKEN retrieved (length: $($elevated.Length))." -ForegroundColor Green
            }
        }
        catch {
            Write-Warning "[auth] Key Vault retrieval failed for elevated token: $_"
        }
    }
    else {
        Write-Warning "[auth] az CLI not found; skipping Key Vault lookup."
    }

    # Obtain a signed JWT via /api/auth/login — JWT-API-KEY is a raw key, not a Bearer token
    Write-Host "[auth] Obtaining signed JWT via $ApiBaseUrl/api/auth/login..." -ForegroundColor Cyan

    $superAdminPassword = "KoreOne2024!"
    # Optionally override password from KV if available
    if ($azCmd) {
        try {
            $kvPassword = az keyvault secret show --vault-name koreconfigsa --name SuperAdmin-Password --query value -o tsv 2>$null
            if ($kvPassword -and $kvPassword.Length -gt 4) {
                $superAdminPassword = $kvPassword
                Write-Host "[auth] Using SuperAdmin-Password from Key Vault." -ForegroundColor Green
            }
        }
        catch { }
    }

    $loginBody = @{ email = "bryan@korenet.cloud"; password = $superAdminPassword } | ConvertTo-Json
    try {
        $loginResp = Invoke-RestMethod `
            -Uri                  "$ApiBaseUrl/api/auth/login" `
            -Method               POST `
            -Body                 $loginBody `
            -ContentType          "application/json" `
            -SkipCertificateCheck `
            -ErrorAction          Stop
        $bearer = $loginResp.token
        if ($bearer -and $bearer.Length -gt 20) {
            Write-Host "[auth] Login successful — signed JWT obtained (length: $($bearer.Length))." -ForegroundColor Green
            return @($bearer, $elevated)
        }
        throw "Login endpoint returned an empty token."
    }
    catch {
        Write-Warning "[auth] Login failed: $_"
    }

    # Final fallback: env var (must be a valid JWT, not a raw API key)
    $envBearer   = $env:KORENET_PROD_TOKEN
    $envElevated = if ($elevated) { $elevated } else { $env:KORENET_ELEVATED_TOKEN }
    if ($envBearer -and $envBearer.Length -gt 20) {
        Write-Host "[auth] Using JWT from KORENET_PROD_TOKEN environment variable." -ForegroundColor Yellow
        return @($envBearer, $envElevated)
    }

    throw "[auth] Could not obtain a valid JWT. Ensure the API is reachable and credentials are correct."
}

# ── 2. Secrets retrieval + token check ──────────────────────────────────────

$secrets  = Get-KoreSecrets
$token    = $secrets[0]
$elevated = $secrets[1]

# JWT expiry check — only applies if token is a 3-part JWT; raw API keys skip this
$parts = $token.Split('.')
if ($parts.Count -ne 3) {
    Write-Host "[auth] Token is a raw API key (length: $($token.Length)) — skipping JWT expiry check." -ForegroundColor Cyan
}
else {
    # Decode payload to check expiry
    try {
        $payloadBase64 = $parts[1].Replace('-', '+').Replace('_', '/')
        $padding = (4 - $payloadBase64.Length % 4) % 4
        $payloadBase64 = $payloadBase64.PadRight($payloadBase64.Length + $padding, '=')
        $payloadJson = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($payloadBase64))
        $payload = $payloadJson | ConvertFrom-Json

        if ($payload.PSObject.Properties['exp']) {
            $expiry = [DateTimeOffset]::FromUnixTimeSeconds($payload.exp).LocalDateTime
            $remaining = $expiry - (Get-Date)
            if ($remaining.TotalSeconds -le 0) {
                throw "[auth] JWT is EXPIRED (expired at $expiry). Fetch a fresh token from koreconfigsa."
            }
            Write-Host "[auth] JWT valid — expires $($expiry.ToString('yyyy-MM-dd HH:mm:ss')) ($([int]$remaining.TotalMinutes) min remaining)." -ForegroundColor Green
        }
        else {
            Write-Warning "[auth] JWT payload has no 'exp' claim; cannot verify expiry."
        }
    }
    catch [System.FormatException] {
        Write-Warning "[auth] Could not base64-decode JWT payload for expiry check."
    }
}

# ── 3. Payment details ────────────────────────────────────────────────────────

$payment = @{
    senderBic       = "CABORAJJ"
    senderAccount   = "4700101203143202"     # Capitec Business Treasury Operational
    senderProxy     = $null
    receiverBic     = "FIRNZAJJ"
    receiverAccount = ""                     # resolved via proxy registry
    receiverProxy   = "0607430003"           # @FNB — proxyType MOBILE
    amount          = 3000.00
    reference       = "Infinity funds transfer"
}

$endpoint = "$ApiBaseUrl/api/v1/payments/payshap/payment"
$bodyJson  = $payment | ConvertTo-Json -Depth 3

# ── 4. Confirmation prompt ────────────────────────────────────────────────────

Write-Host ""
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "  PayShap Instant Payment — PRODUCTION" -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host "  Endpoint  : $endpoint"
Write-Host "  Sender    : $($payment.senderBic) / $($payment.senderAccount)"
Write-Host "  Receiver  : proxy $($payment.receiverProxy) ($($payment.receiverBic))"
Write-Host "  Amount    : R$($payment.amount) ZAR"
Write-Host "  Reference : $($payment.reference)"
Write-Host "============================================================" -ForegroundColor Yellow
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "Send this payment? (yes/no)"
    if ($confirm -ne "yes") {
        Write-Host "Aborted." -ForegroundColor Red
        exit 0
    }
}

# ── 5. Execute ────────────────────────────────────────────────────────────────

$headers = @{
    "Authorization"       = "Bearer $token"
    "x-kore-elevated-auth"= $elevated
    "Content-Type"        = "application/json"
    "Accept"              = "application/json"
}

Write-Host ""
Write-Host "[send] Posting payment..." -ForegroundColor Cyan

try {
    $response = Invoke-RestMethod `
        -Uri                  $endpoint `
        -Method               POST `
        -Headers              $headers `
        -Body                 $bodyJson `
        -SkipCertificateCheck `
        -ErrorAction          Stop

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  PAYMENT ACCEPTED" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    $response | ConvertTo-Json -Depth 5 | Write-Host
}
catch {
    $statusCode = $null
    $detail     = $null
    try {
        $statusCode = $_.Exception.Response.StatusCode.value__
        $stream     = $_.Exception.Response.GetResponseStream()
        $reader     = [System.IO.StreamReader]::new($stream)
        $detail     = $reader.ReadToEnd()
    }
    catch { }
    if (-not $detail) { $detail = $_.Exception.Message }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "  PAYMENT FAILED  [HTTP $statusCode]" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host $detail

    if ($statusCode -eq 401) {
        Write-Host ""
        Write-Host "[hint] 401 Unauthorized — JWT may be invalid or the API's JWT secret may differ." -ForegroundColor Yellow
        Write-Host "       Verify the API is healthy: curl https://api.korenet.cloud/api/auth/health" -ForegroundColor Yellow
        Write-Host "       Check API JWT secret: kubectl get secret -n korenet --context akskoreneet-eastus" -ForegroundColor Yellow
    }
    exit 1
}
