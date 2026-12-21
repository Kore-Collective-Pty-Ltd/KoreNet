# Execute PayShap Payment via ULL Broadcast
# Date: 2026-03-16
# Amount: R3,000 ZAR to phone 0607430003

$ErrorActionPreference = "Stop"

Write-Host "`n╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║  ULL BROADCAST - PAYSHAP INSTANT PAYMENT                  ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan

#---config------------------------------------------------------------------------------
$API_BASE = "https://api.korenet.cloud"
$VAULT_ID = "KORE-VLT-2C6CF526-AE94"
$PHONE = "0607430003"
$AMOUNT = 3000.0
$CURRENCY = "ZAR"

# Generate IDs
$KORE_ID = "KORE-PAYSHAP-ULL-$(Get-Date -Format 'yyyyMMddHHmmss')"
$UETR = ((New-Guid).ToString("N") + "0000").Substring(0,36)  # 36 chars UETR

Write-Host "`nPayment Details:" -ForegroundColor Yellow
Write-Host "  Kore ID: $KORE_ID"
Write-Host "  Phone: $PHONE"
Write-Host "  Amount: R$AMOUNT $CURRENCY"
Write-Host "  Rail: PAYSHAP (INSTANT)"
Write-Host "  UETR: $UETR"

#---get tokens--------------------------------------------------------------------------
Write-Host "`nRetrieving auth tokens..." -ForegroundColor Gray
$JWT = az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv
$ELEVATED = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv

if (-not $JWT -or -not $ELEVATED) {
    Write-Host "✗ Failed to retrieve tokens" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Tokens retrieved" -ForegroundColor Green

#---payload-----------------------------------------------------------------------------
$payloadObject = @{
    operation = "PAYSHAP_INSTANT_PAYMENT"
    kore_id = $KORE_ID
    uetr = $UETR
    payment_reference = "PAYSHAP-R3K-INSTANT"
    amount = $AMOUNT
    currency = $CURRENCY
    rail = "PAYSHAP"
    source_bic = "SBZAZAJJ"  # Standard Bank
    destination_bic = "FIRNZAJJ"  # FNB
    source_vault_id = $VAULT_ID
    beneficiary_name = "Bryan Wayne Maiden"
    beneficiary_phone = $PHONE
    payshap_proxy_id = $PHONE
    settlement_type = "INSTANT"
    target = "PAYSHAP"
    target_systems = @("KoreNetwork", "KorePulse", "KoreRouter", "KoreSettlement", "PayShap")
    ledger_types = @("TRANSACTION_LEDGER", "SETTLEMENT_LEDGER")
    timestamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
}

# Generate payload for API call (pretty formatted for debugging)
$payload = $payloadObject | ConvertTo-Json -Depth 10

# Generate canonical payload for LICK signature (compressed, no whitespace)
$canonicalPayload = $payloadObject | ConvertTo-Json -Depth 10 -Compress

# C# JsonSerializer escapes these characters by default - we must match
# Using literal strings for Unicode escapes
$canonicalPayload = $canonicalPayload -replace '\+', '\\u002B'
$canonicalPayload = $canonicalPayload -replace '<', '\\u003C'
$canonicalPayload = $canonicalPayload -replace '>', '\\u003E'
$canonicalPayload = $canonicalPayload -replace '&', '\\u0026'
$canonicalPayload = $canonicalPayload -replace "'", '\\u0027'

Write-Host "`nDEBUG - Full Canonical JSON:" -ForegroundColor Magenta
Write-Host $canonicalPayload -ForegroundColor Gray

#---headers-----------------------------------------------------------------------------
$timestamp = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds().ToString()
$lickKey = az keyvault secret show --vault-name koreconfigsa --name bryan-maiden-lick-key --query value -o tsv

# Generate LICK signature (matches C# LickHmac implementation)
# Message format: canonical_json + "\n" + timestamp
# Signature format: HMAC-SHA256 in hex (lowercase)

Write-Host "`nDEBUG - Canonical JSON (first 200 chars):" -ForegroundColor Yellow
Write-Host $canonicalPayload.Substring(0, [Math]::Min(200, $canonicalPayload.Length)) -ForegroundColor Gray
Write-Host "`nDEBUG - Timestamp: $timestamp" -ForegroundColor Yellow
Write-Host "DEBUG - LICK Key length: $($lickKey.Length)" -ForegroundColor Yellow

$message = "$canonicalPayload`n$timestamp"

$hmac = New-Object System.Security.Cryptography.HMACSHA256
$hmac.Key = [System.Text.Encoding]::UTF8.GetBytes($lickKey)
$signatureBytes = $hmac.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($message))
# Convert to hex (lowercase)
$lickSignature = ($signatureBytes | ForEach-Object { $_.ToString("x2") }) -join ''

Write-Host "DEBUG - LICK Signature: $lickSignature" -ForegroundColor Yellow

$headers = @{
    "Authorization" = "Bearer $JWT"
    "x-kore-elevated-auth" = $ELEVATED
    "x-lick-ts" = $timestamp
    "x-lick-sig" = $lickSignature
    "x-ull-broadcast" = "true"
    "x-sentinel-trace" = [guid]::NewGuid().ToString()
    "Content-Type" = "application/json"
}

#---execute-----------------------------------------------------------------------------
Write-Host "`nExecuting ULL Broadcast..." -ForegroundColor Cyan
Write-Host "Endpoint: /api/v1/ull/broadcast" -ForegroundColor Gray

try {
    $response = Invoke-RestMethod -Uri "$API_BASE/api/v1/ull/broadcast" `
        -Method Post `
        -Headers $headers `
        -Body $payload `
        -TimeoutSec 40

    Write-Host "`n✓ SUCCESS!" -ForegroundColor Green
    Write-Host "`nResponse:" -ForegroundColor Cyan
    $response | ConvertTo-Json -Depth 5
    
    # Save response
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $filename = "ull_broadcast_payshap_$timestamp.json"
    $response | ConvertTo-Json -Depth 10 | Out-File $filename
    Write-Host "`nSaved: $filename" -ForegroundColor Gray
    
    # Check status
    if ($response.status -eq 'DELIVERED') {
        Write-Host "`n🎉 PayShap payment broadcast delivered!" -ForegroundColor Green
    } elseif ($response.broadcasted) {
        Write-Host "`n✓ Broadcast confirmed" -ForegroundColor Green
    } else {
        Write-Host "`n⚠ Status: $($response.status)" -ForegroundColor Yellow
    }
    
    Write-Host "`nChecking vault balance..." -ForegroundColor Cyan
    Start-Sleep -Seconds 2
    
    $vaultResponse = Invoke-RestMethod -Uri "$API_BASE/api/Vault/$VAULT_ID" -Headers @{
        "Authorization" = "Bearer $JWT"
        "x-kore-elevated-auth" = $ELEVATED
    }
    
    Write-Host "Vault Balance: R$($vaultResponse.balance) ZAR" -ForegroundColor Yellow
    
} catch {
    Write-Host "`n✗ FAILED" -ForegroundColor Red
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.ErrorDetails.Message) {
        Write-Host "Details:" -ForegroundColor Yellow
        $_.ErrorDetails.Message
    }
    exit 1
}

Write-Host "`n═══════════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host "ULL Broadcast PayShap Payment Complete" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════════════════════`n" -ForegroundColor Cyan
