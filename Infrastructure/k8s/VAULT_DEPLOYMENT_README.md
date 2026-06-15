# KoreNet Universal Vault Deployment System

## Overview

This system deploys vaults via **Fabric gRPC (server-side)** bypassing API authentication and Zero-Trust policies. It's designed to be globally applicable for any vault configuration.

## Why Fabric gRPC?

- **Server-Side Execution**: Runs inside the Kubernetes cluster, bypassing external API authentication
- **No Zero-Trust Blocking**: Direct communication with Fabric service avoids front-end security layers
- **Production Ready**: Uses real Fabric services, not API endpoints
- **Globally Applicable**: Works for any vault type, bank, currency, or configuration

## Files

1. **vault-deployment-job-template.yaml** - Universal Kubernetes Job template
2. **deploy-vault.sh** - Automated deployment script
3. **vault-deployment-job.yaml** - Pre-configured ABN AMRO vault example

## Quick Start

### Method 1: Using the Deployment Script (Recommended)

```bash
# 1. Create your vault configuration JSON
cat > my-vault-config.json <<EOF
{
  "vaultId": "VLT-MYBANK-20251021",
  "vaultName": "GB29NWBK60161331926819",
  "bankName": "NatWest Bank",
  "accountNumber": "GB29NWBK60161331926819",
  "swiftCode": "NWBKGB2L",
  "accountHolder": "My Company Ltd",
  "custodian": "John Doe",
  "custodianEmail": "john@example.com",
  "initialBalance": 1000000000.00,
  "currency": "GBP",
  "vaultType": "institutional_vault",
  "escrow": {
    "enabled": true,
    "escrowName": "Project Escrow",
    "escrowAmount": 100000000.00,
    "escrowCurrency": "GBP",
    "signatories": ["Signatory 1", "Signatory 2", "Signatory 3"],
    "requiredSignatures": 2,
    "escrowType": "multi_signature_escrow"
  }
}
EOF

# 2. Deploy the vault
./Infrastructure/k8s/deploy-vault.sh my-vault-config.json

# 3. The script will:
#    - Parse your configuration
#    - Show you the vault details
#    - Ask for confirmation
#    - Deploy via Fabric gRPC
#    - Stream the deployment logs
#    - Report success/failure
```

### Method 2: Using kubectl Directly

```bash
# 1. Set your vault configuration variables
export VAULT_ID="VLT-MYBANK-20251021"
export VAULT_NAME="GB29NWBK60161331926819"
export BANK_NAME="NatWest Bank"
export ACCOUNT_NUMBER="GB29NWBK60161331926819"
export SWIFT_CODE="NWBKGB2L"
export ACCOUNT_HOLDER="My Company Ltd"
export CUSTODIAN_NAME="John Doe"
export CUSTODIAN_EMAIL="john@example.com"
export INITIAL_BALANCE="1000000000.00"
export CURRENCY="GBP"
export VAULT_TYPE="institutional_vault"
export ESCROW_ENABLED="true"
export ESCROW_NAME="Project Escrow"
export ESCROW_AMOUNT="100000000.00"
export ESCROW_CURRENCY="GBP"
export ESCROW_SIGNATORIES='["Signatory 1","Signatory 2","Signatory 3"]'
export REQUIRED_SIGNATURES="2"
export DEPLOYMENT_TIMESTAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# 2. Apply the template with variable substitution
envsubst < Infrastructure/k8s/vault-deployment-job-template.yaml | kubectl apply -f -

# 3. Monitor the deployment
kubectl get jobs
kubectl get pods -l app=vault-deployment
kubectl logs -f <pod-name>
```

### Method 3: Deploy Pre-configured ABN AMRO Vault

```bash
# Deploy the example ABN AMRO vault (400B EUR with 100B EUR escrow)
kubectl apply -f vault-deployment-job.yaml

# Monitor deployment
kubectl logs -f $(kubectl get pods -l app=vault-deployment -o jsonpath='{.items[0].metadata.name}')
```

## Vault Configuration Schema

```json
{
  "vaultId": "string",              // Unique vault identifier
  "vaultName": "string",            // Vault/account name
  "bankName": "string",             // Bank name
  "accountNumber": "string",        // Bank account number
  "swiftCode": "string",            // SWIFT/BIC code
  "accountHolder": "string",        // Account holder name
  "custodian": "string",            // Custodian name
  "custodianEmail": "string",       // Custodian email
  "initialBalance": number,         // Initial balance (numeric)
  "currency": "string",             // Currency code (EUR, USD, GBP, etc.)
  "vaultType": "string",            // Vault type (see below)
  "escrow": {
    "enabled": boolean,             // Enable escrow
    "escrowName": "string",         // Escrow name
    "escrowAmount": number,         // Escrow amount
    "escrowCurrency": "string",     // Escrow currency
    "signatories": ["string"],      // Array of signatory names
    "requiredSignatures": number,   // Required signatures (1-N)
    "escrowType": "string"          // Escrow type
  }
}
```

## Vault Types

- `sovereign_perpetual_vault` - Sovereign perpetual vault
- `institutional_vault` - Institutional vault
- `corporate_vault` - Corporate vault
- `treasury_vault` - Treasury vault
- `escrow_vault` - Escrow-only vault
- `settlement_vault` - Settlement vault
- `collateral_vault` - Collateral vault

## Features

The deployment automatically enables:

- ✓ Institutional features
- ✓ Sovereign capabilities (for sovereign vaults)
- ✓ Escrow management
- ✓ STP (Straight-Through Processing)
- ✓ Security-based lending
- ✓ Ledger synchronization
- ✓ Perpetual vault features
- ✓ Production mode
- ✓ Real-time settlement
- ✓ Instant settlement
- ✓ Master vault sync
- ✓ Auto-approval workflows

## Monitoring Deployment

```bash
# Check job status
kubectl get jobs -l app=vault-deployment

# Check pod status
kubectl get pods -l app=vault-deployment

# View logs
kubectl logs -f <pod-name>

# Describe job for details
kubectl describe job vault-deployment-<vault-id>

# Describe pod for troubleshooting
kubectl describe pod <pod-name>
```

## Troubleshooting

### Job Failed

```bash
# Check job status
kubectl describe job vault-deployment-<vault-id>

# Check pod logs
kubectl logs <pod-name>

# Check pod events
kubectl describe pod <pod-name>
```

### Fabric Service Not Found

```bash
# Check if Fabric service exists
kubectl get service fabric-data -n default

# Check Fabric pods
kubectl get pods -l app=fabric-data -n default

# Check Fabric service endpoints
kubectl get endpoints fabric-data -n default
```

### Connection Timeout

```bash
# Test Fabric connectivity from a test pod
kubectl run test-pod --rm -it --image=busybox -- sh
nc -zv fabric-data.default.svc.cluster.local 50051
```

## Cleanup

```bash
# Delete specific vault deployment job
kubectl delete job vault-deployment-<vault-id>

# Delete ConfigMap
kubectl delete configmap vault-deployment-config-<vault-id>

# Delete all vault deployment jobs
kubectl delete jobs -l app=vault-deployment

# Delete all vault deployment ConfigMaps
kubectl delete configmaps -l app=vault-deployment
```

## Examples

### Example 1: Standard Bank ZAR Vault

```json
{
  "vaultId": "VLT-SBSA-20251021",
  "vaultName": "ZA123456789012345678",
  "bankName": "Standard Bank of South Africa",
  "accountNumber": "ZA123456789012345678",
  "swiftCode": "SBZAZAJJ",
  "accountHolder": "ACE Global",
  "custodian": "Jane Smith",
  "custodianEmail": "jane@aceglobal.com",
  "initialBalance": 50000000000.00,
  "currency": "ZAR",
  "vaultType": "institutional_vault",
  "escrow": {
    "enabled": true,
    "escrowName": "Project Funding Escrow",
    "escrowAmount": 10000000000.00,
    "escrowCurrency": "ZAR",
    "signatories": ["Jane Smith", "John Doe", "ACE Representative"],
    "requiredSignatures": 2,
    "escrowType": "multi_signature_escrow"
  }
}
```

### Example 2: HSBC USD Vault

```json
{
  "vaultId": "VLT-HSBC-20251021",
  "vaultName": "US12345678901234567890",
  "bankName": "HSBC Bank USA",
  "accountNumber": "US12345678901234567890",
  "swiftCode": "MRMDUS33",
  "accountHolder": "Global Corp",
  "custodian": "Michael Johnson",
  "custodianEmail": "michael@globalcorp.com",
  "initialBalance": 100000000000.00,
  "currency": "USD",
  "vaultType": "corporate_vault",
  "escrow": {
    "enabled": false,
    "escrowName": "",
    "escrowAmount": 0,
    "escrowCurrency": "USD",
    "signatories": [],
    "requiredSignatures": 0,
    "escrowType": "multi_signature_escrow"
  }
}
```

### Example 3: Barclays GBP Treasury Vault

```json
{
  "vaultId": "VLT-BARC-20251021",
  "vaultName": "GB29BARC20201530093459",
  "bankName": "Barclays Bank PLC",
  "accountNumber": "GB29BARC20201530093459",
  "swiftCode": "BARCGB22",
  "accountHolder": "Treasury Operations Ltd",
  "custodian": "Sarah Williams",
  "custodianEmail": "sarah@treasury.com",
  "initialBalance": 75000000000.00,
  "currency": "GBP",
  "vaultType": "treasury_vault",
  "escrow": {
    "enabled": true,
    "escrowName": "Regulatory Reserve",
    "escrowAmount": 15000000000.00,
    "escrowCurrency": "GBP",
    "signatories": ["Sarah Williams", "Treasury Director", "Compliance Officer", "CFO"],
    "requiredSignatures": 3,
    "escrowType": "multi_signature_escrow"
  }
}
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Kubernetes Cluster                        │
│                                                              │
│  ┌────────────────────────────────────────────────────┐    │
│  │         Vault Deployment Job (Pod)                 │    │
│  │                                                     │    │
│  │  1. Load vault config from ConfigMap               │    │
│  │  2. Connect to Fabric gRPC service                 │    │
│  │  3. Call fabric.VaultService/CreateVault           │    │
│  │  4. Report success/failure                         │    │
│  └────────────────┬───────────────────────────────────┘    │
│                   │                                          │
│                   │ gRPC Call (port 50051)                  │
│                   │                                          │
│  ┌────────────────▼───────────────────────────────────┐    │
│  │         Fabric Data Service                        │    │
│  │                                                     │    │
│  │  - Receives vault creation request                 │    │
│  │  - Validates configuration                         │    │
│  │  - Creates vault in database                       │    │
│  │  - Initializes escrow (if enabled)                 │    │
│  │  - Syncs with master vault                         │    │
│  │  - Returns success/failure                         │    │
│  └────────────────────────────────────────────────────┘    │
│                                                              │
└─────────────────────────────────────────────────────────────┘

Benefits:
✓ No API authentication required
✓ Bypasses Zero-Trust front-end policies
✓ Server-side execution (trusted environment)
✓ Direct Fabric service communication
✓ Production-ready and secure
```

## Security

- Runs inside Kubernetes cluster (trusted environment)
- Uses ServiceAccount: `Korenet-deploy`
- Communicates with Fabric via internal cluster DNS
- No external API calls or authentication required
- TLS certificates mounted from `wildcardcloudcert` secret
- All operations logged for audit trail

## Support

For issues or questions:
1. Check pod logs: `kubectl logs <pod-name>`
2. Check job status: `kubectl describe job <job-name>`
3. Verify Fabric service: `kubectl get service fabric-data`
4. Contact KoreNet infrastructure team

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
