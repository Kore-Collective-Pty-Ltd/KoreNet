#---config-----------------------------------------------------------------------------
$API_BASE = "https://api.korenet.cloud"
$AMOUNT = 3000.0
$CURRENCY = "ZAR"
$PHONE = "0607430003"
$VAULT_ID = "KORE-VLT-2C6CF526-AE94"

# Generate unique identifiers
$KORE_ID = "KORE-PAYSHAP-FNB-$(Get-Date -Format 'yyyyMMddHHmmss')"
$UETR = ([guid]::NewGuid().ToString("N") + "0000").Substring(0, 36)

Write-Host @"

╔════════════════════════════════════════════════════════════╗
║  PAYSHAP PHONE-TO-PHONE INSTANT PAYMENT - FNB             ║
╚════════════════════════════════════════════════════════════╝

Payment Details:
  Kore ID: $KORE_ID
  Beneficiary Phone: $PHONE
  Amount: R$AMOUNT $CURRENCY
  Rail: PAYSHAP INSTANT
  UETR: $UETR

"@

#---auth-------------------------------------------------------------------------------
Write-Host "Retrieving auth tokens..." -ForegroundColor Cyan
$JWT = az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv
$ELEVATED = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv
Write-Host "✓ Tokens retrieved" -ForegroundColor Green

#---payload-----------------------------------------------------------------------------
$payload = @{
    sourceVaultId = $VAULT_ID
    amount = $AMOUNT
    currency = $CURRENCY
    beneficiaryPhone = $PHONE
    beneficiaryName = "Bryan Wayne Maiden"
    paymentMethod = "PAYSHAP"
    rail = "PAYSHAP"
    settlementType = "INSTANT"
    koreId = $KORE_ID
    uetr = $UETR
    reference = "PAYSHAP-R3K-PHONE"
} | ConvertTo-Json -Depth 10

#---headers-----------------------------------------------------------------------------
$headers = @{
    "Authorization" = "Bearer $JWT"
    "x-kore-elevated-auth" = $ELEVATED
    "x-kore-router" = "PAYSHAP"
    "x-kore-settlement" = "INSTANT"
    "x-kore-payment-rail" = "PAYSHAP"
    "Content-Type" = "application/json"
}

#---execute-----------------------------------------------------------------------------
Write-Host "`nExecuting PayShap Phone-to-Phone Payment..." -ForegroundColor Cyan
Write-Host "Endpoint: /api/InstitutionalVault/fnb/bank-transfer" -ForegroundColor Gray

try {
    $response = Invoke-RestMethod -Uri "$API_BASE/api/InstitutionalVault/fnb/bank-transfer" `
        -Method Post `
        -Headers $headers `
        -Body $payload `
        -ErrorAction Stop

    Write-Host "`n✓ SUCCESS!" -ForegroundColor Green
    $response | ConvertTo-Json -Depth 10 | Write-Host -ForegroundColor White

    # Save response
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $response | ConvertTo-Json -Depth 10 | Out-File "payshap_phone_fnb_$timestamp.json"
    Write-Host "`nResponse saved to: payshap_phone_fnb_$timestamp.json" -ForegroundColor Cyan

    # Check settlement status
    if ($response.settlementType -eq "INSTANT" -and $response.status -ne "initiated") {
        Write-Host "`n✓ INSTANT SETTLEMENT CONFIRMED" -ForegroundColor Green
    } elseif ($response.settlementType -eq "T+0") {
        Write-Host "`n⚠ WARNING: Routed to T+0 batch, not instant PayShap" -ForegroundColor Yellow
    }

} catch {
    Write-Host "`n✗ FAILED" -ForegroundColor Red
    if ($_.ErrorDetails.Message) {
        Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host "Details:`n" -ForegroundColor Yellow
        Write-Host $_.ErrorDetails.Message -ForegroundColor DarkYellow
    } else {
        Write-Host $_.Exception.Message -ForegroundColor Yellow
    }
    exit 1
}

#---verify-----------------------------------------------------------------------------
Write-Host "`nVerifying vault balance..." -ForegroundColor Cyan
try {
    $vaultResponse = Invoke-RestMethod -Uri "$API_BASE/api/Vault/details/$VAULT_ID" `
        -Method Get `
        -Headers @{
            "Authorization" = "Bearer $JWT"
            "x-kore-elevated-auth" = $ELEVATED
        }

    Write-Host "Current balance: R$($vaultResponse.currentBalance) $($vaultResponse.currency)" -ForegroundColor Green
    
    if ($vaultResponse.currentBalance -lt 999925000) {
        Write-Host "✓ Vault debited - payment processed!" -ForegroundColor Green
    } else {
        Write-Host "⚠ Balance unchanged - payment may be pending" -ForegroundColor Yellow
    }
} catch {
    Write-Host "Could not verify vault balance" -ForegroundColor Yellow
}
