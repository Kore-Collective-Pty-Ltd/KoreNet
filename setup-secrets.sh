#!/bin/bash

# KoreNet Secrets Setup Script
# This script helps configure all the missing secrets and environment variables

echo "🔐 KoreNet Secrets Setup Script"
echo "================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check if .env file exists
if [ -f ".env" ]; then
    echo -e "${YELLOW}⚠️  .env file already exists. Creating backup...${NC}"
    cp .env .env.backup.$(date +%Y%m%d_%H%M%S)
    echo -e "${GREEN}✅ Backup created${NC}"
else
    echo -e "${BLUE}📝 Creating new .env file from template...${NC}"
    cp .env.template .env
fi

echo ""
echo -e "${BLUE}🔍 Checking for missing secrets...${NC}"

# Function to check if a secret is set
check_secret() {
    local key=$1
    local description=$2
    local required=${3:-true}
    
    if grep -q "^${key}=" .env; then
        local value=$(grep "^${key}=" .env | cut -d'=' -f2-)
        if [[ -z "$value" || "$value" == "your-"* || "$value" == "sk_test_"* ]]; then
            if [ "$required" = true ]; then
                echo -e "${RED}❌ MISSING: ${key} - ${description}${NC}"
                return 1
            else
                echo -e "${YELLOW}⚠️  OPTIONAL: ${key} - ${description}${NC}"
                return 2
            fi
        else
            echo -e "${GREEN}✅ SET: ${key}${NC}"
            return 0
        fi
    else
        if [ "$required" = true ]; then
            echo -e "${RED}❌ MISSING: ${key} - ${description}${NC}"
            return 1
        else
            echo -e "${YELLOW}⚠️  OPTIONAL: ${key} - ${description}${NC}"
            return 2
        fi
    fi
}

# Critical secrets that must be configured
echo -e "${BLUE}🔴 Critical Secrets (Required):${NC}"
check_secret "JWT_SECRET_KEY" "JWT signing key for authentication"
check_secret "FABRIC_DB_CONNECTION_STRING" "Main database connection"
check_secret "STRIPE_API_KEY" "Stripe payment processing"
check_secret "TRON_API_KEY" "Tron blockchain API access"
check_secret "ETHEREUM_PRIVATE_KEY" "Ethereum wallet private key"
check_secret "BITCOIN_PRIVATE_KEY" "Bitcoin wallet private key"

echo ""
echo -e "${BLUE}🟡 Important Secrets (Recommended):${NC}"
check_secret "OPENAI_API_KEY" "OpenAI API for AI features" false
check_secret "AZURE_STORAGE_CONNECTION_STRING" "Azure blob storage" false
check_secret "WISE_API_TOKEN" "Wise business payments" false
check_secret "BINANCE_API_KEY" "Binance exchange API" false
check_secret "OVEX_JWT_TOKEN" "Ovex exchange integration" false

echo ""
echo -e "${BLUE}🟢 Optional Secrets (Nice to have):${NC}"
check_secret "ANTHROPIC_API_KEY" "Claude AI integration" false
check_secret "GOOGLE_AI_API_KEY" "Google AI services" false
check_secret "AWS_ACCESS_KEY_ID" "AWS services" false
check_secret "SETTLEMENT_RELAY_TOKEN" "Settlement services" false

echo ""
echo -e "${BLUE}📋 Setup Instructions:${NC}"
echo "1. Edit the .env file with your actual secret values:"
echo "   nano .env"
echo ""
echo "2. For development, you can use test/sandbox keys where available"
echo ""
echo "3. For production, ensure all critical secrets are properly configured"
echo ""
echo "4. Never commit .env files to version control"
echo ""
echo "5. Use Azure Key Vault or similar for production secret management"

echo ""
echo -e "${BLUE}🔧 Quick Setup Commands:${NC}"
echo ""
echo "# Generate a secure JWT secret:"
echo "openssl rand -base64 64"
echo ""
echo "# Generate a secure encryption key:"
echo "openssl rand -hex 32"
echo ""
echo "# Test database connection:"
echo "dotnet ef database update --project KoreNet.API"
echo ""
echo "# Verify secrets are loaded:"
echo "dotnet run --project KoreNet.API --environment Development"

echo ""
echo -e "${BLUE}🐳 Docker Setup (Alternative):${NC}"
echo "If you prefer using Docker for local development:"
echo ""
echo "# Start required services:"
echo "docker-compose up -d postgres redis rabbitmq"
echo ""
echo "# Update connection strings in .env to use Docker containers"

echo ""
echo -e "${BLUE}☁️  Kubernetes Secrets:${NC}"
echo "For Kubernetes deployment, create secrets:"
echo ""
echo "kubectl create secret generic korenet-secrets \\"
echo "  --from-env-file=.env \\"
echo "  --namespace=korenet"
echo ""
echo "kubectl create secret generic korenet-db \\"
echo "  --from-literal=connection-string=\"\$FABRIC_DB_CONNECTION_STRING\" \\"
echo "  --namespace=korenet"

echo ""
echo -e "${GREEN}🎉 Setup script completed!${NC}"
echo -e "${YELLOW}⚠️  Remember to configure your actual secret values in .env${NC}"