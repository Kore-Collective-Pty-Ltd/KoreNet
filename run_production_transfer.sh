#!/bin/bash
# Execute 100M USD Citibank production transfer with AKS secrets

# Set authentication from environment
export JWT_SECRET="${JWT_SECRET}"
export KORE_LICK_HMAC_KEY="kore-lick-hmac-production-key-2024"
export KORENET_MOCK_MODE=false
export KORENET_API_URL="https://api.korenet.cloud/api/v1"

echo "🔐 Authentication configured from environment"
echo "🚀 Executing production 100M USD Citibank transfer..."

python3 execute_100m_usd_citibank_comprehensive_t0.py

echo "✅ Production transfer execution completed"
