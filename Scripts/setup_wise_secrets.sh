#!/usr/bin/env bash
set -euo pipefail


VAULT_NAME="koreconfigsa"
WISE_API_TOKEN="${WISE_API:-}"
WISE_PROFILE_ID="${WISE_PROFILEID:-}"
WISE_EURO_ACCOUNT_ID="${WISE_EURO_ACCOUNT_ID:-}"

echo "=========================================="
echo "Wise Business Secrets Setup"
echo "=========================================="
echo ""

if [ -z "$WISE_API_TOKEN" ]; then
    echo "❌ Error: WISE_API environment variable not set"
    echo "   Please set it with: export WISE_API='your-wise-api-token'"
    exit 1
fi

if [ -z "$WISE_PROFILE_ID" ]; then
    echo "❌ Error: WISE_PROFILEID environment variable not set"
    echo "   Please set it with: export WISE_PROFILEID='your-wise-profile-id'"
    exit 1
fi

if [ -z "$WISE_EURO_ACCOUNT_ID" ]; then
    echo "❌ Error: WISE_EURO_ACCOUNT_ID environment variable not set"
    echo "   Please set it with: export WISE_EURO_ACCOUNT_ID='your-wise-euro-account-id'"
    exit 1
fi

echo "✓ WISE_API token found (length: ${#WISE_API_TOKEN} characters)"
echo "✓ WISE_PROFILEID found"
echo "✓ WISE_EURO_ACCOUNT_ID found"
echo ""

echo "Step 1: Storing secrets in Azure Key Vault (koreconfigsa)"
echo "-----------------------------------------------------------"

az keyvault secret set \
    --vault-name "$VAULT_NAME" \
    --name "WISE-API-TOKEN" \
    --value "$WISE_API_TOKEN" \
    --description "Wise Business API Token for KoreNet integrations"

echo "✓ Stored WISE-API-TOKEN in Azure Key Vault"

az keyvault secret set \
    --vault-name "$VAULT_NAME" \
    --name "WISE-PROFILE-ID" \
    --value "$WISE_PROFILE_ID" \
    --description "Wise Business Profile ID for KoreNet integrations"

echo "✓ Stored WISE-PROFILE-ID in Azure Key Vault"

az keyvault secret set \
    --vault-name "$VAULT_NAME" \
    --name "WISE-EURO-ACCOUNT-ID" \
    --value "$WISE_EURO_ACCOUNT_ID" \
    --description "Wise Business Euro Account ID for KoreNet integrations"

echo "✓ Stored WISE-EURO-ACCOUNT-ID in Azure Key Vault"
echo ""

echo "Step 2: GitHub Secrets Configuration"
echo "-----------------------------------------------------------"
echo "GitHub secrets must be configured manually in the repository settings:"
echo "https://github.com/Kore-Collective-Pty-Ltd/KoreNet/settings/secrets/actions"
echo ""
echo "Add the following secrets:"
echo "  - WISE_BUSINESS_API_TOKEN = <value stored in Azure Key Vault secret WISE-API-TOKEN>"
echo "  - WISE_BUSINESS_PROFILE_ID = <value stored in Azure Key Vault secret WISE-PROFILE-ID>"
echo "  - WISE_BUSINESS_EURO_ACCOUNT_ID = <value stored in Azure Key Vault secret WISE-EURO-ACCOUNT-ID>"
echo ""

echo "Step 3: Verify Kubernetes Secret (if cluster access available)"
echo "-----------------------------------------------------------"
echo "After the GitHub secrets are configured, the deployment workflow will create:"
echo "  kubectl -n korenet-prod get secret wise-business-secrets -o yaml"
echo ""
echo "The secret should contain:"
echo "  - wise-api-token (from WISE_BUSINESS_API_TOKEN)"
echo "  - wise-profile-id (from WISE_BUSINESS_PROFILE_ID)"
echo "  - wise-euro-account-id (from WISE_BUSINESS_EURO_ACCOUNT_ID)"
echo ""

echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Configure GitHub secrets in repository settings (manual step)"
echo "2. Redeploy the application using the GitHub Actions workflow"
echo "3. Verify the wise-business-secrets secret exists in the cluster"
echo ""
