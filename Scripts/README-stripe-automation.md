# Stripe Webhook Automation

Automated registration of Stripe webhook endpoints across KoreNet environments.

## Prerequisites

1. Azure Service Principal credentials with access to koreconfigsa Key Vault
2. Python 3.9+ installed
3. Required Python packages: `pip install -r requirements-stripe-automation.txt`

## Setup

### Environment Variables
```bash
export AZURE_CLIENT_ID="your-client-id"
export AZURE_CLIENT_SECRET="your-client-secret"
export AZURE_TENANT_ID="your-tenant-id"
```

### Azure Key Vault Secrets Required
The script expects these secrets in koreconfigsa Key Vault:
- `STRIPE-SANDBOX-API-KEY`
- `STRIPE-STAGING-API-KEY`
- `STRIPE-API-KEY` (production)

## Usage

### Register All Environments
```bash
python Scripts/stripe_webhook_automation.py --config stripe_korevault_integration.json
```

### Register Specific Environment
```bash
python Scripts/stripe_webhook_automation.py --config stripe_korevault_integration.json --environments production
```

### Dry Run (No Changes)
```bash
python Scripts/stripe_webhook_automation.py --config stripe_korevault_integration.json --dry-run
```

## Configuration File

The `stripe_korevault_integration.json` file defines:
- Webhook endpoints for each environment
- Enabled Stripe events to monitor
- Azure Key Vault secret mappings
- Deployment strategy settings

## Webhook Endpoints

- **Sandbox:** https://sandbox-api.korenet.cloud/api/v1/webhooks/stripe-payment-webhook
- **Staging:** https://staging-api.korenet.cloud/api/v1/webhooks/stripe-payment-webhook
- **Production:** https://api.korenet.cloud/api/v1/webhooks/stripe-payment-webhook

## Monitored Events

- `payment_intent.succeeded`
- `payment_intent.payment_failed`
- `payment_intent.canceled`
- `charge.succeeded`
- `invoice.payment_succeeded`
- And more (see config file)

## Troubleshooting

### Authentication Errors
Verify Azure credentials: `az login` and check Key Vault access

### API Errors
Check Stripe API key permissions in Stripe Dashboard

### Webhook Already Exists
Script will update the existing webhook instead of creating a duplicate

## Integration with CI/CD

To integrate with GitHub Actions, add these secrets to your repository:
- `AZURE_CLIENT_ID`
- `AZURE_CLIENT_SECRET`
- `AZURE_TENANT_ID`

Then call the script in your workflow:
```yaml
- name: Register Stripe Webhooks
  run: |
    pip install -r Scripts/requirements-stripe-automation.txt
    python Scripts/stripe_webhook_automation.py --config stripe_korevault_integration.json --environments production
  env:
    AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
    AZURE_CLIENT_SECRET: ${{ secrets.AZURE_CLIENT_SECRET }}
    AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
```
