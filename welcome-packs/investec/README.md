# Investec Bank - KoreNet Integration Welcome Pack

## Overview

Welcome to the KoreNet Universal Payment Gateway integration for Investec Bank. This welcome pack provides comprehensive instructions for integrating Investec Bank's payment rails, vault pairing, and settlement systems into the KoreNet ecosystem.

## Bank Details

- **Bank Name**: Investec Bank Limited
- **SWIFT Code**: INVLZAJJ
- **Country**: South Africa (ZA)
- **Currency**: ZAR (South African Rand)
- **Branch Code**: 580105
- **Jurisdiction**: SARB (South African Reserve Bank)

## Quick Start

### 1. Environment Setup

```bash
export INVESTEC_SWIFT_CODE="INVLZAJJ"
export INVESTEC_BRANCH_CODE="580105"
export INVESTEC_ACCOUNT_NUMBER="<your-account-number>"
export JWT_SECRET="${JWT_SECRET}"
```

### 2. Deploy Integration

```bash
cd scripts/
chmod +x deploy_investec_integration.sh
./deploy_investec_integration.sh
```

### 3. Pair Vault

```bash
python3 pair_investec_vault.py
```

### 4. Test Integration

```bash
./test_investec_integration.sh
```

## API Integration

### Create Institutional Vault

```bash
curl -X POST https://api.korenet.cloud/api/BankRegistration/institutional-vault \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "ownerId": "INVESTEC-INSTITUTIONAL-VAULT",
    "initialBalance": 100000000.00,
    "vaultType": "INSTITUTIONAL",
    "jurisdiction": "SARB",
    "multiSigThreshold": 2,
    "authorizedSigners": ["Investec Bank Officer 1", "Investec Bank Officer 2"],
    "weeklyLimit": 500000000.00,
    "regulatoryComplianceLevel": "TIER_1_INSTITUTIONAL"
  }'
```

### Pair Bank Account

```bash
curl -X POST https://api.korenet.cloud/api/vault/${VAULT_ID}/pair-bank-account \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "bankName": "Investec Bank Limited",
    "swiftCode": "INVLZAJJ",
    "accountNumber": "${ACCOUNT_NUMBER}",
    "branchCode": "580105",
    "accountType": "BUSINESS",
    "pairingMode": "BIDIRECTIONAL"
  }'
```

## Payment Rails

Investec Bank integration supports:

- **Real-Time Payments** - Instant ZAR transfers
- **ACH/EFT** - Electronic funds transfers
- **SWIFT** - International payments via INVLZAJJ
- **RTGS** - High-value instant settlements

## Security

- **Encryption**: AES-256-GCM at rest, TLS 1.3 in transit
- **Authentication**: JWT Bearer tokens with multi-factor
- **Authorization**: Role-based access control (RBAC)
- **Compliance**: SARB, FICA, POPIA compliant

## Support

- Email: support@korenet.cloud
- Documentation: https://docs.korenet.cloud
- Teams: #investec-integration

## Version

- v7777.7.7 - Current production version
- Maintained by: Kore Collective Pty Ltd

## License

Proprietary - Kore Collective Pty Ltd
