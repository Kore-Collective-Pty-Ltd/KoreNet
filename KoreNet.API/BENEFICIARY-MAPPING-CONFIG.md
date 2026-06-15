# Beneficiary Mapping Configuration

The `IBeneficiaryLookupService` uses configuration-based mapping to associate customer emails and Stripe customer IDs with vault and bank account details.

## Configuration Format

Add beneficiary mappings to your `appsettings.json` or environment variables:

```json
{
  "BeneficiaryMappings": [
    {
      "Email": "customer@example.com",
      "StripeCustomerId": "cus_xxxxxxxxxxxxx",
      "VaultId": "1234567890",
      "AccountNumber": "1234567890",
      "BranchCode": "470010",
      "SwiftCode": "CABLZAJJ",
      "AccountHolderName": "Account Holder Name",
      "BankName": "Bank Name",
      "Currency": "USD"
    }
  ]
}
```

## Environment Variables

For production deployments, use Azure Key Vault or Kubernetes secrets to store beneficiary mappings:

```bash
# Format: BeneficiaryMappings__{index}__{property}
export BeneficiaryMappings__0__Email="customer@example.com"
export BeneficiaryMappings__0__StripeCustomerId="cus_xxxxxxxxxxxxx"
export BeneficiaryMappings__0__VaultId="1234567890"
export BeneficiaryMappings__0__AccountNumber="1234567890"
export BeneficiaryMappings__0__BranchCode="470010"
export BeneficiaryMappings__0__SwiftCode="CABLZAJJ"
export BeneficiaryMappings__0__AccountHolderName="Account Holder Name"
export BeneficiaryMappings__0__BankName="Bank Name"
export BeneficiaryMappings__0__Currency="USD"
```

## Kubernetes Secrets

For AKS deployments, create a Kubernetes secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: beneficiary-mappings
  namespace: korenet
type: Opaque
stringData:
  beneficiary-config.json: |
    {
      "BeneficiaryMappings": [
        {
          "Email": "customer@example.com",
          "StripeCustomerId": "cus_xxxxxxxxxxxxx",
          "VaultId": "VAULT_ID",
          "AccountNumber": "ACCOUNT_NUMBER",
          "BranchCode": "BRANCH_CODE",
          "SwiftCode": "SWIFT_CODE",
          "AccountHolderName": "ACCOUNT_HOLDER",
          "BankName": "BANK_NAME",
          "Currency": "USD"
        }
      ]
    }
```

Mount the secret as a volume and configure the application to read from it.

## Azure Key Vault Integration

For maximum security, store beneficiary mappings in Azure Key Vault:

1. Create a secret in Azure Key Vault named `BeneficiaryMappings`
2. Store the JSON configuration as the secret value
3. The application will automatically load from Key Vault if configured

## Security Notes

- **NEVER commit actual beneficiary details to source control**
- Use placeholder values in documentation and examples
- Production mappings must be stored in Azure Key Vault or Kubernetes secrets
- Rotate credentials regularly
- Use separate configurations for dev, staging, and production environments

## Future Enhancements

- Database-backed beneficiary lookup for dynamic management
- Azure Key Vault direct integration per beneficiary
- API endpoints for beneficiary management (admin-only)
- Audit trail for all beneficiary lookups and modifications
