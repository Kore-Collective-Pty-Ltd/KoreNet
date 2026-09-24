$JWT = az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv
$ELEVATED = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv

Write-Host "`nChecking vault balance..." -ForegroundColor Cyan

try {
    $response = Invoke-RestMethod -Uri "https://api.korenet.cloud/api/Vault/list" -Method Get -Headers @{
        "Authorization" = "Bearer $JWT"
        "x-kore-elevated-auth" = $ELEVATED
    }
    
    $vault = $response | Where-Object {$_.vaultId -eq "KORE-VLT-2C6CF526-AE94"} | Select-Object -First 1
    
    Write-Host "`n=== STANDARD BANK TREASURY VAULT ===" -ForegroundColor White
    Write-Host "Vault ID: KORE-VLT-2C6CF526-AE94" -ForegroundColor Gray
    Write-Host "Name: $($vault.displayName)" -ForegroundColor Gray
    Write-Host "`nCurrent Balance: R$($vault.currentBalance) ZAR" -ForegroundColor Yellow
    Write-Host "Expected if settled: R999,922,000" -ForegroundColor Gray
    
    if ($vault.currentBalance -eq 999925000) {
        Write-Host "`n❌ NO SETTLEMENT - Balance unchanged from R999,925,000" -ForegroundColor Red
        Write-Host "The R3,000 PayShap payment DID NOT settle." -ForegroundColor Red
    } elseif ($vault.currentBalance -eq 999922000) {
        Write-Host "`n✓ PAYMENT SETTLED!" -ForegroundColor Green
        Write-Host "R3,000 has been debited from the vault." -ForegroundColor Green
    } else {
        Write-Host "`n⚠ UNEXPECTED BALANCE" -ForegroundColor Magenta
        Write-Host "Balance changed but not by R3,000" -ForegroundColor Magenta
    }
    
} catch {
    Write-Host "`n❌ ERROR checking vault" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Yellow
}
