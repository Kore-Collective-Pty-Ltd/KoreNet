# KoreNet Production Vault Deployment Script (PowerShell)
# Central Bank Ghana Vault with ABSA Ghana 10% Split
# Date: September 24, 2025

Write-Host "🏛️ KoreNet Production Vault Deployment" -ForegroundColor Yellow
Write-Host "======================================="
Write-Host ""
Write-Host "⚠️  PRODUCTION DEPLOYMENT WARNING ⚠️" -ForegroundColor Red
Write-Host "This will deploy to Ethereum Mainnet"
Write-Host "Ensure you have:"
Write-Host "1. At least 1 ETH for gas fees"
Write-Host "2. Production private key configured"
Write-Host "3. Valid Ethereum RPC endpoint"
Write-Host ""

# Check if environment file exists
if (-not (Test-Path ".env")) {
    Write-Host "❌ .env file not found!" -ForegroundColor Red
    Write-Host "Please copy .env.production to .env and configure with real values"
    exit 1
}

# Load environment variables (basic check)
$envContent = Get-Content ".env" | Where-Object { $_ -like "*ETHEREUM_RPC_URL*" -or $_ -like "*PRIVATE_KEY*" }

if ($envContent.Count -lt 2) {
    Write-Host "❌ Missing required environment variables!" -ForegroundColor Red
    Write-Host "Please configure ETHEREUM_RPC_URL and PRIVATE_KEY in .env"
    exit 1
}

Write-Host "📡 Network: Ethereum Mainnet" -ForegroundColor Green
Write-Host "🔑 Environment file configured" -ForegroundColor Green
Write-Host ""

$confirmation = Read-Host "🚀 Continue with production deployment? (y/N)"
if ($confirmation -ne "y" -and $confirmation -ne "Y") {
    Write-Host "❌ Deployment cancelled" -ForegroundColor Yellow
    exit 0
}

Write-Host ""
Write-Host "🚀 Starting production deployment..." -ForegroundColor Green
Write-Host ""

# Deploy Central Bank Ghana Vault to Ethereum Mainnet
$deployResult = & npx hardhat run scripts/deploy-central-bank-ghana-vault.js --network ethereum

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "🎉 Production deployment completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "📋 Next Steps:" -ForegroundColor Yellow
    Write-Host "1. Verify contracts on Etherscan"
    Write-Host "2. Transfer ownership to multisig"
    Write-Host "3. Configure production recipient addresses"
    Write-Host "4. Test payment splitting functionality"
    Write-Host "5. Register vault with Bank of Ghana"
    Write-Host ""
    Write-Host "✅ Central Bank Ghana vault is live on Ethereum mainnet!" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "❌ Production deployment failed!" -ForegroundColor Red
    Write-Host "Please check the error messages above"
    exit 1
}