# Capitec Bank - KoreNation Integration Welcome Pack

## Overview

Welcome to the KoreNation and KoreNet Universal Payment Gateway integration for Capitec Bank. This welcome pack provides comprehensive instructions for integrating Capitec Bank's payment rails, vault pairing, card issuance, and settlement systems into the KoreNet ecosystem.

## Package Contents

- `config/` - Configuration files for Capitec integration
- `scripts/` - Deployment and vault pairing scripts
- `docs/` - API documentation and integration guides
- `templates/` - Certificate and payment templates

## Bank Details

- **Bank Name**: Capitec Bank Limited
- **SWIFT Code**: CABLZAJJ
- **Country**: South Africa (ZA)
- **Currency**: ZAR (South African Rand)
- **Jurisdiction**: SARB (South African Reserve Bank)

## Prerequisites

- Azure Kubernetes Service (AKS) cluster access
- kubectl CLI tool installed and configured
- Helm 3.x installed
- Azure CLI installed and authenticated
- Access to Azure Key Vault (korenet-kv and koreconfigsa)
- Capitec Bank API credentials
- Capitec Business account details

## Quick Start

### 1. Environment Setup

```bash
# Set environment variables
export CAPITEC_SWIFT_CODE="CABLZAJJ"
export CAPITEC_BRANCH_CODE="470010"
export CAPITEC_ACCOUNT_NUMBER="<your-account-number>"
export CAPITEC_API_KEY="<your-api-key>"
export CAPITEC_BUSINESS_ACCOUNT="<your-business-account>"

# Load Azure credentials
az login
az account set --subscription <your-subscription-id>
```

### 2. Deploy Capitec Integration Module

```bash
# Navigate to scripts directory
cd scripts/

# Make deployment script executable
chmod +x deploy_capitec_integration.sh

# Run deployment
./deploy_capitec_integration.sh
```

### 3. Pair Capitec Master Vault

```bash
# Run vault pairing script
python3 pair_capitec_master_vault.py
```

### 4. Configure Card Issuance

```bash
# Configure virtual card issuance
./configure_capitec_cards.sh
```

### 5. Verify Integration

```bash
# Test Capitec connectivity
./test_capitec_integration.sh
```

## Integration Architecture

### Vault Pairing

Capitec Bank integration supports vault pairing for:

1. **Operational Accounts** - Day-to-day transaction accounts
2. **Treasury Accounts** - High-value treasury operations
3. **Collateral Accounts** - Escrow and collateral management
4. **Card Accounts** - Virtual card funding accounts

### Payment Rails

Capitec integration supports the following payment rails:

- **Real-Time Payments** - Instant ZAR transfers
- **ACH/EFT** - Electronic funds transfers
- **SWIFT** - International payments via CABLZAJJ
- **Card Payments** - Virtual card transactions
- **Mobile Banking** - USSD and mobile app integration

### Card Issuance

KoreNet supports Capitec virtual card issuance:

- **Debit Cards** - Linked to vault balances
- **Credit Cards** - Credit facility integration
- **Virtual Cards** - Online payment cards
- **Business Cards** - Corporate expense cards

### Architecture Diagram

```text
┌─────────────────────────────────────────────────────────────┐
│                    Capitec Bank Layer                        │
├─────────────────────────────────────────────────────────────┤
│  Accounts  │  Cards  │  Mobile Banking  │  SWIFT Gateway   │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                   KoreNet Vault Layer                        │
├─────────────────────────────────────────────────────────────┤
│  Vault Pairing │ Card Funding │ Balance Sync │ Multi-Sig   │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                   Payment Execution Layer                    │
├─────────────────────────────────────────────────────────────┤
│  Real-Time  │    EFT    │    SWIFT    │    Card Network    │
└─────────────────────────────────────────────────────────────┘
```

## API Integration

### Create Capitec Institutional Vault

```bash
curl -X POST https://api.korenet.cloud/api/BankRegistration/institutional-vault \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "ownerId": "CAPITEC-INSTITUTIONAL-VAULT",
    "initialBalance": 100000000.00,
    "vaultType": "INSTITUTIONAL",
    "jurisdiction": "SARB",
    "multiSigThreshold": 2,
    "authorizedSigners": ["Capitec Officer 1", "Capitec Officer 2"],
    "weeklyLimit": 500000000.00,
    "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL"
  }'
```

### Pair Capitec Bank Account with Vault

```bash
curl -X POST https://api.korenet.cloud/api/vault/${VAULT_ID}/pair-bank-account \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "bankName": "Capitec Bank Limited",
    "swiftCode": "CABLZAJJ",
    "accountNumber": "'${CAPITEC_ACCOUNT_NUMBER}'",
    "branchCode": "470010",
    "accountType": "BUSINESS",
    "pairingMode": "BIDIRECTIONAL"
  }'
```

### Issue Virtual Card

```bash
curl -X POST https://api.korenet.cloud/api/vault/${VAULT_ID}/pair-card \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "cardType": "VIRTUAL_DEBIT",
    "cardNetwork": "MASTERCARD",
    "fundingSource": "VAULT",
    "dailyLimit": 50000.00,
    "monthlyLimit": 1000000.00,
    "cardholderName": "Business Account"
  }'
```

### Execute Capitec Transfer

```bash
curl -X POST https://api.korenet.cloud/api/transfer/capitec-eft \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "sourceVaultId": "CAPITEC-VAULT-001",
    "destinationAccount": "1234567890",
    "destinationBranchCode": "470010",
    "amount": 10000.00,
    "currency": "ZAR",
    "reference": "Payment Reference",
    "beneficiaryName": "Recipient Name"
  }'
```

## Vault Pairing Modes

### 1. Escrow Mode (ESC)

Funds are held in escrow until conditions are met:

```json
{
  "pairingMode": "ESCROW",
  "escrowConditions": {
    "releaseType": "MANUAL",
    "approvers": ["Officer 1", "Officer 2"],
    "timelock": 3600
  }
}
```

### 2. Straight-Through Processing (STP)

Automatic processing without manual intervention:

```json
{
  "pairingMode": "STP",
  "autoProcessing": true,
  "validationRules": ["AML_CHECK", "BALANCE_CHECK"]
}
```

### 3. Bidirectional Sync

Two-way synchronization between vault and bank account:

```json
{
  "pairingMode": "BIDIRECTIONAL",
  "syncFrequency": "REAL_TIME",
  "reconciliation": "AUTOMATIC"
}
```

## Card Management

### Card Types Supported

1. **Virtual Debit Cards** - Instant issuance, vault-funded
2. **Physical Debit Cards** - Shipped to address
3. **Business Credit Cards** - Credit facility integration
4. **Prepaid Cards** - Fixed balance cards

### Card Operations

```bash
# Load funds to card
curl -X POST https://api.korenet.cloud/api/card/${CARD_ID}/load \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 10000.00,
    "sourceVaultId": "CAPITEC-VAULT-001"
  }'

# Check card balance
curl -X GET https://api.korenet.cloud/api/card/${CARD_ID}/balance \
  -H "Authorization: Bearer ${JWT_TOKEN}"

# Freeze/unfreeze card
curl -X POST https://api.korenet.cloud/api/card/${CARD_ID}/freeze \
  -H "Authorization: Bearer ${JWT_TOKEN}"
```

## Mobile Banking Integration

### USSD Integration

Capitec USSD codes for KoreNet integration:

- `*120*3279#` - Capitec Banking
- Balance checks via USSD
- Transfer initiation
- Card management

### Cellphone Banking Activation

```bash
# Activate cellphone banking
./scripts/activate_capitec_mobile.sh \
  --phone-number "+27XXXXXXXXX" \
  --vault-id "CAPITEC-VAULT-001"
```

## Security Configuration

### Multi-Signature Requirements

Capitec high-value transactions require:

- Minimum 2 authorized signers
- Bank officer approval for >10M ZAR
- Compliance officer verification
- Real-time fraud monitoring

### Encryption

- **At Rest**: AES-256-GCM encryption
- **In Transit**: TLS 1.3 with mTLS
- **Key Management**: Azure Key Vault HSM
- **Card Data**: PCI-DSS Level 1 compliant

## Monitoring and Alerts

### Health Checks

```bash
# Check Capitec integration health
curl https://api.korenet.cloud/health/capitec

# Check vault pairing status
curl https://api.korenet.cloud/api/vault/${VAULT_ID}/pairing-status
```

### Metrics

Capitec integration exposes:

- `capitec_transactions_total` - Total transactions processed
- `capitec_card_issuance_total` - Cards issued
- `capitec_vault_balance_zar` - Current vault balance
- `capitec_pairing_status` - Pairing health status

## Troubleshooting

### Common Issues

#### Issue: Vault Pairing Failures

**Solution**: Verify Capitec account details and API credentials.

```bash
./scripts/verify_capitec_account.sh
```

#### Issue: Card Issuance Delays

**Solution**: Check card processor connectivity and vault balance.

```bash
kubectl logs -n korenet deployment/cardprocessor -f
```

#### Issue: Transfer Timeouts

**Solution**: Verify Capitec API endpoint connectivity.

```bash
./scripts/test_capitec_api.sh
```

## Support

For technical support:

- Email: [support@korenet.cloud](mailto:support@korenet.cloud)
- Documentation: [docs.korenet.cloud](https://docs.korenet.cloud)
- Teams: #capitec-integration

For Capitec Bank support:

- Helpdesk: 0860 10 20 43
- Email: [support@capitecbank.co.za](mailto:support@capitecbank.co.za)
- Website: [capitecbank.co.za](https://www.capitecbank.co.za)

## Compliance Notes

This integration complies with:

- South African Reserve Bank regulations
- National Payment System Act
- PCI-DSS Level 1 (for card operations)
- POPIA (Protection of Personal Information Act)
- Financial Intelligence Centre Act (FICA)

## Version History

- v7.7.7 - Current production version
- Released: November 2025
- Maintained by: Kore Collective Pty Ltd

## License

Proprietary - Kore Collective Pty Ltd
All rights reserved.
