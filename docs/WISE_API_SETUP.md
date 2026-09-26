# Wise Business API Setup for KoreNet

## Problem
The deployment fails with the error:
```
Error: couldn't find key wise-api-token in Secret korenet-prod/wise-business-secrets
```

## Root Cause
The Kubernetes secret `wise-business-secrets` in the `korenet-prod` namespace is missing the required key `wise-api-token`. This secret is created by the GitHub Actions deployment workflow from GitHub repository secrets that are not configured.

## Solution

### 1. Store Secrets in Azure Key Vault (koreconfigsa)

The Wise API credentials should be stored in Azure Key Vault for centralized secret management:

```bash
# Set environment variables
export WISE_API="your-wise-api-token-here"
export WISE_PROFILEID="your-wise-profile-id-here"
export WISE_EURO_ACCOUNT_ID="your-wise-euro-account-id-here"

# Store in Azure Key Vault
az keyvault secret set \
    --vault-name koreconfigsa \
    --name "WISE-API-TOKEN" \
    --value "$WISE_API" \
    --description "Wise Business API Token for KoreNet integrations"

az keyvault secret set \
    --vault-name koreconfigsa \
    --name "WISE-PROFILE-ID" \
    --value "$WISE_PROFILEID" \
    --description "Wise Business Profile ID for KoreNet integrations"

az keyvault secret set \
    --vault-name koreconfigsa \
    --name "WISE-EURO-ACCOUNT-ID" \
    --value "$WISE_EURO_ACCOUNT_ID" \
    --description "Wise Business Euro Account ID for KoreNet integrations"
```

### 2. Configure GitHub Repository Secrets

Add the following secrets to the GitHub repository:

**Repository:** `Kore-Collective-Pty-Ltd/KoreNet`
**Path:** Settings → Secrets and variables → Actions → New repository secret

| Secret Name | Value | Description |
|-------------|-------|-------------|
| `WISE_BUSINESS_API_TOKEN` | Your Wise API token | Used to authenticate with Wise Business API |
| `WISE_BUSINESS_PROFILE_ID` | Your Wise Profile ID (e.g., "Infinitepowersystemsllc") | Identifies the Wise Business profile |
| `WISE_BUSINESS_EURO_ACCOUNT_ID` | Your Wise Euro account ID | Identifies the Wise Business Euro account used for IBAN/BIC lookups |

### 3. Verify Deployment Configuration

The deployment workflow (`.github/workflows/deploy-full-blockchain-production.yml`) creates the Kubernetes secret:

```yaml
kubectl -n "${NS}" create secret generic wise-business-secrets \
  --from-literal=wise-api-token="${{ secrets.WISE_BUSINESS_API_TOKEN }}" \
  --from-literal=wise-profile-id="${{ secrets.WISE_BUSINESS_PROFILE_ID }}" \
  --from-literal=wise-euro-account-id="${{ secrets.WISE_BUSINESS_EURO_ACCOUNT_ID }}" \
  --dry-run=client -o yaml | kubectl apply -f -
```

The Helm deployment (`Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/deployment.yaml`) references this secret:

```yaml
- name: WiseBusiness__ApiToken
  valueFrom:
    secretKeyRef:
      name: wise-business-secrets
      key: wise-api-token
- name: WiseBusiness__ProfileId
  valueFrom:
    secretKeyRef:
      name: wise-business-secrets
      key: wise-profile-id
- name: WiseBusiness__EuroAccountId
  valueFrom:
    secretKeyRef:
      name: wise-business-secrets
      key: wise-euro-account-id
```

### 4. Manual Kubernetes Secret Creation (If Needed)

If you have direct cluster access and want to create the secret manually:

```bash
export NS="korenet-prod"
export WISE_API="your-wise-api-token"
export WISE_PROFILEID="your-wise-profile-id"
export WISE_EURO_ACCOUNT_ID="your-wise-euro-account-id"

kubectl -n "${NS}" create secret generic wise-business-secrets \
  --from-literal=wise-api-token="${WISE_API}" \
  --from-literal=wise-profile-id="${WISE_PROFILEID}" \
  --from-literal=wise-euro-account-id="${WISE_EURO_ACCOUNT_ID}" \
  --dry-run=client -o yaml | kubectl apply -f -
```

### 5. Verify the Secret

After configuration, verify the secret exists:

```bash
kubectl -n korenet-prod get secret wise-business-secrets -o yaml
kubectl -n korenet-prod get secret wise-business-secrets -o jsonpath='{.data.wise-api-token}' | base64 -d
kubectl -n korenet-prod get secret wise-business-secrets -o jsonpath='{.data.wise-euro-account-id}' | base64 -d
```

## Automated Setup Script

Run the automated setup script (requires Azure CLI authentication):

```bash
cd ~/repos/KoreNet
export WISE_API="your-wise-api-token"
export WISE_PROFILEID="your-wise-profile-id"
export WISE_EURO_ACCOUNT_ID="your-wise-euro-account-id"
bash Scripts/setup_wise_secrets.sh
```

## Related Files

- `.github/workflows/deploy-full-blockchain-production.yml` - Creates the Kubernetes secret
- `.github/workflows/deploy-omniversal-umbrella-parallel.yml` - Creates per-instance Wise Kubernetes secrets
- `Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/deployment.yaml` - References the secret
- `Infrastructure/helm/korenet-umbrella/charts/korenet-api/values.yaml` - Configures Wise API base URL
- `KoreNet.API/Services/WiseBusinessService.cs` - Uses the Wise API credentials

## Testing

After configuration, test the Wise API integration:

```bash
# Check pod logs for Wise API errors
kubectl -n korenet-prod logs -l app.kubernetes.io/name=korenet-api --tail=100 | grep -i wise

# Test Wise API endpoint
curl -H "Authorization: Bearer ${WISE_API}" \
     https://api.transferwise.com/v1/profiles

# Verify environment variables in pod
kubectl -n korenet-prod exec -it deployment/korenet-api -- env | grep -i wise
```

## Security Notes

- Never commit API tokens to the repository
- Store tokens in Azure Key Vault (koreconfigsa) for production
- Use GitHub secrets for CI/CD workflows
- Rotate tokens regularly
- Use separate tokens for development and production environments

## References

- [Wise Business API Documentation](https://api-docs.wise.com/)
- [Azure Key Vault Documentation](https://docs.microsoft.com/en-us/azure/key-vault/)
- [Kubernetes Secrets Documentation](https://kubernetes.io/docs/concepts/configuration/secret/)
