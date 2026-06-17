#---config-----------------------------------------------------------------------------
$API_BASE = "https://api.korenet.cloud"
$AMOUNT = 3000.0
$CURRENCY = "ZAR"
$PHONE = "0607430003"
$VAULT_ID = "KORE-VLT-2C6CF526-AE94"

# Generate unique identifiers
$KORE_ID = "KORE-PAYSHAP-UNIV-$(Get-Date -Format 'yyyyMMddHHmmss')"
$UETR = ([guid]::NewGuid().ToString("N") + "0000").Substring(0, 36)

Write-Host @"

╔════════════════════════════════════════════════════════════╗
║  UNIVERSAL SETTLEMENT - PAYSHAP INSTANT PAYMENT           ║
╚════════════════════════════════════════════════════════════╝

Payment Details:
  Kore ID: $KORE_ID
  Phone: $PHONE
  Amount: R$AMOUNT $CURRENCY
  Rail: PAYSHAP (INSTANT)
  UETR: $UETR

"@

#---auth------ ----------------------------------------------------------------------------------
Write-Host "Retrieving auth tokens..." -ForegroundColor Cyan
$JWT = az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv
$ELEVATED = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv
Write-Host "✓ Tokens retrieved" -ForegroundColor Green

#---payload-----------------------------------------------------------------------------
$payload = @{
    operationType = "PAYSHAP_INSTANT"
    koreId = $KORE_ID
    uetr = $UETR
    paymentReference = "PAYSHAP-R3K-INSTANT"
    amount = $AMOUNT
    currency = $CURRENCY
    rail = "PAYSHAP"
    sourceVaultId = $VAULT_ID
    beneficiary = @{
        accountHolderName = "Bryan Wayne Maiden"
        swiftCode = "FIRNZAJJ"
        bankName = "First National Bank"
        currency = "ZAR"
        contact = @{
            name = "Bryan Wayne Maiden"
            phone = $PHONE
        }
    }
    orderingCustomer = @{
        name = "Kore Treasury Operations"
        account = $VAULT_ID
        bank = "Standard Bank"
        swift = "SBZAZAJJ"
        address = "Standard Bank Treasury Operations"
    }
    settlementType = "INSTANT"
    targetSystems = @("PayShap", "KoreSettlement", "KoreRouter")
} | ConvertTo-Json -Depth 10

#---headers-----------------------------------------------------------------------------
$headers = @{
    "Authorization" = "Bearer $JWT"
    "x-kore-elevated-auth" = $ELEVATED
    "x-kore-router" = "PAYSHAP"
    "x-kore-settlement" = "INSTANT"
    "Content-Type" = "application/json"
}

#---execute-----------------------------------------------------------------------------
Write-Host "`nExecuting Universal Settlement..." -ForegroundColor Cyan
Write-Host "Endpoint: /api/universal/settlement" -ForegroundColor Gray

try {
    $response = Invoke-RestMethod -Uri "$API_BASE/api/universal/settlement" `
        -Method Post `
        -Headers $headers `
        -Body $payload `
        -ErrorAction Stop

    Write-Host "`n✓ SUCCESS!" -ForegroundColor Green
    $response | ConvertTo-Json -Depth 10 | Write-Host -ForegroundColor White

    # Save response
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $response | ConvertTo-Json -Depth 10 | Out-File "payshap_universal_settlement_$timestamp.json"
    Write-Host "`nResponse saved to: payshap_universal_settlement_$timestamp.json" -ForegroundColor Cyan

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
} catch {
    Write-Host "Could not verify vault balance" -ForegroundColor Yellow
}
