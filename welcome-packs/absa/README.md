# Absa Bank - KoreNation Integration Welcome Pack

## Overview

Welcome to the KoreNation and KoreNet Universal Payment Gateway integration for Absa Bank. This welcome pack provides comprehensive instructions for integrating Absa Bank's payment rails, vault pairing, and settlement systems into the KoreNet ecosystem.

## Bank Details

- **Bank Name**: Absa Bank Limited
- **SWIFT Code**: ABSAZAJJ
- **Country**: South Africa (ZA)
- **Currency**: ZAR (South African Rand)
- **Branch Code**: 632005
- **Jurisdiction**: SARB (South African Reserve Bank)

## Quick Start

### 1. Environment Setup

```bash
export ABSA_SWIFT_CODE="ABSAZAJJ"
export ABSA_BRANCH_CODE="632005"
export ABSA_ACCOUNT_NUMBER="<your-account-number>"
export JWT_SECRET="${JWT_SECRET}"
```

### 2. Deploy Integration

```bash
cd scripts/
chmod +x deploy_absa_integration.sh
./deploy_absa_integration.sh
```

### 3. Pair Vault

```bash
python3 pair_absa_vault.py
```

### 4. Test Integration

```bash
./test_absa_integration.sh
```

## API Integration

### Create Institutional Vault

```bash
curl -X POST https://api.korenet.cloud/api/BankRegistration/institutional-vault \
  -H "Authorization: Bearer ${JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "ownerId": "ABSA-INSTITUTIONAL-VAULT",
    "initialBalance": 100000000.00,
    "vaultType": "INSTITUTIONAL",
    "jurisdiction": "SARB",
    "multiSigThreshold": 2,
    "authorizedSigners": ["Absa Bank Officer 1", "Absa Bank Officer 2"],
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
    "bankName": "Absa Bank Limited",
    "swiftCode": "ABSAZAJJ",
    "accountNumber": "${ACCOUNT_NUMBER}",
    "branchCode": "632005",
    "accountType": "BUSINESS",
    "pairingMode": "BIDIRECTIONAL"
  }'
```

## Payment Rails

Absa Bank integration supports:

- **Real-Time Payments** - Instant ZAR transfers
- **ACH/EFT** - Electronic funds transfers
- **SWIFT** - International payments via ABSAZAJJ
- **RTGS** - High-value instant settlements

## Security

- **Encryption**: AES-256-GCM at rest, TLS 1.3 in transit
- **Authentication**: JWT Bearer tokens with multi-factor
- **Authorization**: Role-based access control (RBAC)
- **Compliance**: SARB, FICA, POPIA compliant

## Support

- Email: [support@korenet.cloud](mailto:support@korenet.cloud)
- Documentation: [docs.korenet.cloud](https://docs.korenet.cloud)
- Teams: #absa-integration

## Version

- v7.7.7 - Current KoreNation production version
- Maintained by: Kore Collective Pty Ltd

## License

Proprietary - Kore Collective Pty Ltd
