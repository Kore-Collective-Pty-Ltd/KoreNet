#!/bin/bash

echo "💾 Saving JWT Token and Secret to All Locations"
echo "=" * 80

# Read the generated token and secret
JWT_TOKEN=$(cat superadmin_jwt_token.txt)
JWT_SECRET=$(cat jwt_secret_from_cert.txt)

echo "📋 JWT Token: ${JWT_TOKEN:0:50}..."
echo "📋 JWT Secret: ${JWT_SECRET:0:40}..."
echo ""

# 1. Save to Azure Key Vault koreconfigsa
echo "🔐 Step 1: Saving to Azure Key Vault (koreconfigsa)..."
az keyvault secret set --vault-name koreconfigsa --name JWT-API-KEY --value "$JWT_SECRET" --output none
az keyvault secret set --vault-name koreconfigsa --name JWT-SECRET-KEY --value "$JWT_SECRET" --output none
az keyvault secret set --vault-name koreconfigsa --name jwt-secret --value "$JWT_SECRET" --output none
az keyvault secret set --vault-name koreconfigsa --name KORENET-PROD-TOKEN --value "$JWT_TOKEN" --output none
az keyvault secret set --vault-name koreconfigsa --name SUPERADMIN-JWT-TOKEN --value "$JWT_TOKEN" --output none
echo "  ✅ Saved to koreconfigsa Key Vault"
echo ""

# 2. Save to AKS cluster secrets
echo "🔐 Step 2: Saving to AKS cluster (akskoreneet)..."

# Get AKS credentials
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing --output none 2>/dev/null

# Create/update Kubernetes secret in korenet namespace
kubectl create namespace korenet --dry-run=client -o yaml | kubectl apply -f - 2>/dev/null

kubectl create secret generic korenet-jwt-secrets \
  --from-literal=jwt-secret-key="$JWT_SECRET" \
  --from-literal=jwt-api-key="$JWT_SECRET" \
  --from-literal=korenet-prod-token="$JWT_TOKEN" \
  --from-literal=superadmin-jwt-token="$JWT_TOKEN" \
  --namespace=korenet \
  --dry-run=client -o yaml | kubectl apply -f -

echo "  ✅ Saved to AKS cluster korenet namespace"
echo ""

# Also save to default namespace
kubectl create secret generic korenet-jwt-secrets \
  --from-literal=jwt-secret-key="$JWT_SECRET" \
  --from-literal=jwt-api-key="$JWT_SECRET" \
  --from-literal=korenet-prod-token="$JWT_TOKEN" \
  --from-literal=superadmin-jwt-token="$JWT_TOKEN" \
  --namespace=default \
  --dry-run=client -o yaml | kubectl apply -f -

echo "  ✅ Saved to AKS cluster default namespace"
echo ""

# 3. Save to local environment files
echo "🔐 Step 3: Saving to local environment files..."
cat > .env.production << ENVEOF
# KoreNet Production JWT Authentication
# Generated from korenet-client-mtls certificate
# Date: $(date -u +"%Y-%m-%d %H:%M:%S UTC")

JWT_SECRET_KEY=$JWT_SECRET
JWT_API_KEY=$JWT_SECRET
KORENET_PROD_TOKEN=$JWT_TOKEN
SUPERADMIN_JWT_TOKEN=$JWT_TOKEN

# Certificate-based authentication
CERT_BASED_AUTH=true
CERT_PATH=korenet-client-cert.pem
KEY_PATH=korenet-client-key.pem

# API Configuration
API_BASE_URL=https://api.korenet.cloud/api
KORENET_API_URL=https://api.korenet.cloud/api/v1

# LICK Authentication
LICK_SIGNER_ID=bryan-maiden
UNIVERSAL_LICK_ENABLED=true
ENVEOF

echo "  ✅ Saved to .env.production"
echo ""

# 4. Create verification script
cat > verify_jwt_auth.sh << 'VERIFYEOF'
#!/bin/bash
echo "🔍 Verifying JWT Authentication..."
echo ""

# Load environment
source .env.production

# Test API with JWT token
echo "Testing vault-to-vault endpoint..."
curl -s -X POST https://api.korenet.cloud/api/transfer/vault-to-vault \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "fromVaultId": "TEST",
    "toVaultId": "TEST",
    "amount": 1,
    "signers": ["bryan-maiden"]
  }' | jq -r '.message // .error // .'

echo ""
echo "✅ Verification complete"
VERIFYEOF

chmod +x verify_jwt_auth.sh

echo "  ✅ Created verify_jwt_auth.sh"
echo ""

echo "=" * 80
echo "✅ JWT TOKEN AND SECRET SAVED TO ALL LOCATIONS"
echo "=" * 80
echo ""
echo "Locations:"
echo "  1. ✅ Azure Key Vault (koreconfigsa)"
echo "     - JWT-API-KEY"
echo "     - JWT-SECRET-KEY"
echo "     - jwt-secret"
echo "     - KORENET-PROD-TOKEN"
echo "     - SUPERADMIN-JWT-TOKEN"
echo ""
echo "  2. ✅ AKS Cluster (akskoreneet)"
echo "     - korenet namespace: korenet-jwt-secrets"
echo "     - default namespace: korenet-jwt-secrets"
echo ""
echo "  3. ✅ Local Environment"
echo "     - .env.production"
echo "     - verify_jwt_auth.sh"
echo ""
echo "🔧 To use in shell:"
echo "   source .env.production"
echo ""
echo "🧪 To verify:"
echo "   ./verify_jwt_auth.sh"
echo ""

