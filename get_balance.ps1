$JWT = az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv
$ELEVATED = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv

$vaults = Invoke-RestMethod -Uri "https://api.korenet.cloud/api/Vault/list" -Method Get -Headers @{
    "Authorization" = "Bearer $JWT"
    "x-kore-elevated-auth" = $ELEVATED
}

$vault = $vaults | Where-Object {$_.vaultId -eq "KORE-VLT-2C6CF526-AE94"}

$result = @{
    vaultId = $vault.vaultId
    displayName = $vault.displayName
    currentBalance = $vault.currentBalance
    timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
}

$result | ConvertTo-Json | Out-File -FilePath "vault_balance_result.json" -Encoding UTF8
Write-Host "Current Balance: R$($vault.currentBalance)" -ForegroundColor Yellow
