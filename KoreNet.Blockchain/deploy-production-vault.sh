#!/bin/bash
# KoreNet Production Vault Deployment Script
# Central Bank Ghana Vault with ABSA Ghana 10% Split
# Date: September 24, 2025

echo "🏛️ KoreNet Production Vault Deployment"
echo "======================================="
echo ""
echo "⚠️  PRODUCTION DEPLOYMENT WARNING ⚠️"
echo "This will deploy to Ethereum Mainnet"
echo "Ensure you have:"
echo "1. At least 1 ETH for gas fees"
echo "2. Production private key configured"
echo "3. Valid Ethereum RPC endpoint"
echo ""

# Check if environment file exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    echo "Please copy .env.production to .env and configure with real values"
    exit 1
fi

# Load environment variables
source .env

# Validate required environment variables
if [ -z "$ETHEREUM_RPC_URL" ] || [ -z "$PRIVATE_KEY" ]; then
    echo "❌ Missing required environment variables!"
    echo "Please configure ETHEREUM_RPC_URL and PRIVATE_KEY in .env"
    exit 1
fi

echo "📡 Network: Ethereum Mainnet"
echo "🔑 RPC: ${ETHEREUM_RPC_URL:0:30}..."
echo "💼 Key: ${PRIVATE_KEY:0:10}..."
echo ""

read -p "🚀 Continue with production deployment? (y/N): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "❌ Deployment cancelled"
    exit 0
fi

echo ""
echo "🚀 Starting production deployment..."
echo ""

# Deploy Central Bank Ghana Vault to Ethereum Mainnet
npx hardhat run scripts/deploy-central-bank-ghana-vault.js --network ethereum

if [ $? -eq 0 ]; then
    echo ""
    echo "🎉 Production deployment completed successfully!"
    echo ""
    echo "📋 Next Steps:"
    echo "1. Verify contracts on Etherscan"
    echo "2. Transfer ownership to multisig"
    echo "3. Configure production recipient addresses"
    echo "4. Test payment splitting functionality"
    echo "5. Register vault with Bank of Ghana"
    echo ""
    echo "✅ Central Bank Ghana vault is live on Ethereum mainnet!"
else
    echo ""
    echo "❌ Production deployment failed!"
    echo "Please check the error messages above"
    exit 1
fi