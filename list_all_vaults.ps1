$JWT = az keyvault secret show --vault-name koreconfigsa --name JWT-API-KEY --query value -o tsv
$ELEVATED = az keyvault secret show --vault-name koreconfigsa --name KORENET-ELEVATED-AUTH-TOKEN --query value -o tsv

try {
    $response = Invoke-RestMethod -Uri "https://api.korenet.cloud/api/Vault/list" -Method Get -Headers @{
        "Authorization" = "Bearer $JWT"
        "x-kore-elevated-auth" = $ELEVATED
    }
    
    Write-Host "Total vaults returned: $($response.Count)" -ForegroundColor Cyan
    Write-Host "`nAll Vaults:" -ForegroundColor Green
    $response | ForEach-Object {
        Write-Host "  - $($_.vaultId): $($_.displayName) - R$($_.currentBalance)" -ForegroundColor Yellow
    }
    
    $response | ConvertTo-Json -Depth 5 | Out-File -FilePath "all_vaults.json" -Encoding UTF8
    
} catch {
    Write-Host "ERROR: $_" -ForegroundColor Red
    $_.Exception | Out-File -FilePath "vault_error.txt"
}
