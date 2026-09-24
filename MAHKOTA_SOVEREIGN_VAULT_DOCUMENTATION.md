# Mahkota Ledger Sovereign Perpetual Vault Documentation

## Overview

This document provides comprehensive information about the Mahkota Ledger Sovereign Perpetual Vault created within the KoreNet ecosystem.

## Vault Specifications

### Basic Information
- **Vault Name**: Mahkota Ledger Sovereign Perpetual Vault
- **Vault Type**: `sovereign_perpetual_vault`
- **Classification**: SOVEREIGN_PERPETUAL
- **Default Currency**: MYR (Malaysian Ringgit)
- **Default Initial Balance**: 10,000,000,000 MYR (10 Billion)
- **Jurisdiction**: MALAYSIA
- **Regulatory Framework**: BANK_NEGARA_MALAYSIA
- **Compliance Level**: SOVEREIGN_GRADE

### Ledger Integration
- **Ledger Name**: Mahkota Ledger
- **Ledger Type**: sovereign_perpetual
- **Sync Enabled**: Yes
- **Auto Reconciliation**: Yes

### Authorization
- **Multi-Signature Threshold**: 2
- **Authorized Signers**:
  - General Benjii
  - BW Maiden

### Features Enabled
- ✅ Escrow Support
- ✅ Straight-Through Processing (STP)
- ✅ Ledger Synchronization
- ✅ KoreNow Integration
- ✅ KoreHQ Integration
- ✅ KoreNation Integration
- ✅ Ledger Nano Sync
- ✅ Exodus Sync
- ✅ Infinity Features
- ✅ Perpetual Features
- ✅ Production Mode

## Operational Parameters

### Limits
- **Weekly Limit**: 50% of vault balance (5B MYR default)
- **Minimum Balance**: 100,000 MYR

### Services Supported
- RTGS (Real-Time Gross Settlement)
- T+0 Settlement
- Escrow Operations
- SWIFT MT103 Messages
- Straight-Through Processing (STP)

## Vault Creation Process

### Prerequisites
1. **Authentication**: Production JWT token or `KORENET_PROD_TOKEN` environment variable
2. **API Access**: Access to `https://api.korenet.cloud/api`
3. **Permissions**: 
   - `vault:create`
   - `vault:read`
   - `vault:update`
   - `vault:delete`
   - `transfer:execute`
   - `blockchain:production`
   - `vault_admin:access`

### Creation Steps

#### 1. Execute Vault Creation Script
```bash
# Set production token
export KORENET_PROD_TOKEN="your_production_token_here"

# Optional: Configure custom bank account
export MAHKOTA_BANK_CONFIG='{
  "bankName": "Bank Name",
  "swiftCode": "SWIFTCODE",
  "accountNumber": "1234567890",
  "branchCode": "123456",
  "accountHolder": "Account Holder Name",
  "accountType": "business",
  "currency": "MYR",
  "country": "Malaysia"
}'

# Optional: Configure card pairing
export MAHKOTA_CARD_CONFIG='{
  "cardNumber": "1234567890123456",
  "expiryDate": "12/28",
  "cvv": "123",
  "cardholderName": "CARDHOLDER NAME",
  "cardType": "visa",
  "vaultLinked": true,
  "spendingEnabled": true
}'

# Run creation script
python3 create_mahkota_sovereign_perpetual_vault.py
```

#### 2. Vault Creation
The script will:
- Generate production JWT token (if needed)
- Create sovereign perpetual vault via `/api/bank-registration/sovereign-vault`
- Configure vault with all specified features
- Set up ledger integration with Mahkota Ledger

#### 3. Bank Account Pairing (Optional)
If `MAHKOTA_BANK_CONFIG` is provided:
- Pair bank account with vault
- Enable institutional and sovereign features
- Configure auto top-up with minimum balance
- Set vault as primary funding source

#### 4. Card Pairing (Optional)
If `MAHKOTA_CARD_CONFIG` is provided:
- Pair card with vault
- Enable vault funding from card
- Configure auto top-up
- Enable balance management
- Set vault as primary funding source

#### 5. Escrow Creation
- Create sovereign vault escrow
- Amount: 1B MYR (default)
- Type: `sovereign_vault_escrow`
- Duration: Perpetual
- Multi-signature approval required

#### 6. Certificate Generation
The script generates:
- **Vault Certificate** (JSON format)
- **Creation Summary** (JSON format)

## Vault Certificate

The vault certificate includes:

### Certificate Details
- Certificate Type: SOVEREIGN_PERPETUAL_VAULT_CERTIFICATE
- Issued By: KoreNet Sovereign Vault System
- Issue Timestamp

### Vault Information
- Vault ID
- Owner ID
- Currency and Balance
- Status and Creation Date

### Ledger Integration Details
- Ledger name and type
- Sync configuration
- Auto-reconciliation settings

### Jurisdiction Information
- Country: Malaysia
- Jurisdiction: MALAYSIA
- Regulatory Framework: BANK_NEGARA_MALAYSIA
- Compliance Level: SOVEREIGN_GRADE

### Authorization
- Authorized signers list
- Multi-signature threshold

### Features Configuration
- All enabled features listed

### Pairings
- Bank account pairings (if configured)
- Card pairings (if configured)

### Escrows
- Escrow details and configurations

### Digital Signatures
- Signed by:
  - BW Maiden Governor
  - General Benjii
  - Kore Society Sovereign DAO Cooperative
  - Notary Public
- Certificate hash
- Signature timestamp

### Notarization
- Notarized by KoreNet Notary Service
- Notary Public: Kore Collective Notary
- Digital seal
- Notarization timestamp

## API Endpoints Used

### Vault Creation
- **Endpoint**: `POST /api/bank-registration/sovereign-vault`
- **Purpose**: Create sovereign perpetual vault
- **Authentication**: Bearer token required

### Bank Account Pairing
- **Endpoint**: `POST /api/transfer/pair-bank-account`
- **Purpose**: Pair bank account with vault
- **Authentication**: Bearer token required

### Card Pairing
- **Endpoint**: `POST /api/vault/{vaultId}/pair-existing-card`
- **Purpose**: Pair existing card with vault
- **Authentication**: Bearer token required

### Escrow Creation
- **Endpoint**: `POST /api/escrow/create`
- **Purpose**: Create vault escrow
- **Authentication**: Bearer token required

## Compliance and Regulatory

### Bank Negara Malaysia Compliance
- Full compliance with Bank Negara Malaysia regulations
- SOVEREIGN_GRADE compliance level
- AML verification enabled
- KYC verification enabled

### Multi-Signature Authorization
- All major operations require 2 signatures
- Authorized signers: General Benjii, BW Maiden
- Escrow release requires multi-signature approval

### Audit Trail
- All operations logged
- Certificate generation with digital signatures
- Notarization of vault creation
- Blockchain anchoring available

## Integration Points

### KoreNet Ecosystem
- **KoreNow**: Real-time settlement integration
- **KoreHQ**: Central management dashboard
- **KoreNation**: National payment network integration

### Ledger Systems
- **Ledger Nano**: Hardware wallet integration
- **Exodus**: Multi-currency wallet sync
- **Mahkota Ledger**: Primary ledger integration

### Payment Rails
- SWIFT MT103 messaging
- RTGS settlement
- T+0 instant settlement
- Cross-border transfers

## Security Features

### Encryption
- Production-grade encryption
- Secure key management
- TLS/SSL for all communications

### Access Control
- Role-based access control (RBAC)
- Multi-signature authorization
- Zero-trust security model

### Monitoring
- Real-time transaction monitoring
- Fraud detection
- Compliance screening

## Operational Procedures

### Vault Balance Management
1. Monitor current balance via API
2. Configure auto top-up thresholds
3. Set minimum balance alerts
4. Weekly limit monitoring

### Escrow Operations
1. Multi-signature approval required
2. Compliance verification
3. Release condition validation
4. Audit trail generation

### Transfers
1. Initiate transfer via API
2. Multi-signature approval (if required)
3. Compliance checks
4. Settlement execution
5. Confirmation and documentation

## Troubleshooting

### Common Issues

#### Authentication Failures
- Verify `KORENET_PROD_TOKEN` is set correctly
- Check token expiration
- Ensure proper permissions in token payload

#### Vault Creation Failures
- Check API endpoint availability
- Verify network connectivity
- Review request payload format
- Check response error messages

#### Pairing Failures
- Verify vault ID is correct
- Check bank/card configuration format
- Ensure vault exists before pairing
- Review API response for specific errors

## Support and Maintenance

### Monitoring
- Regular balance checks
- Escrow status monitoring
- Pairing health verification
- Compliance status review

### Updates
- Feature enablement/disablement
- Limit adjustments
- Signer modifications
- Configuration updates

### Documentation
- Certificate storage and backup
- Audit trail preservation
- Transaction records
- Compliance documentation

## Contact Information

For support and inquiries:
- **System**: KoreNet Sovereign Vault System
- **Email**: bryan@korenet.cloud
- **API Documentation**: https://api.korenet.cloud/docs

## Version History

- **v1.0** - Initial Mahkota Sovereign Perpetual Vault implementation
- **Date**: 2025-10-18
- **Created By**: KoreNet Development Team

## Appendix

### Sample Vault Certificate Structure
```json
{
  "certificateType": "SOVEREIGN_PERPETUAL_VAULT_CERTIFICATE",
  "issuedAt": "2025-10-18T00:00:00Z",
  "issuedBy": "KoreNet Sovereign Vault System",
  "vaultDetails": {
    "vaultId": "vault-id-here",
    "vaultName": "Mahkota Ledger Sovereign Perpetual Vault",
    "vaultType": "sovereign_perpetual_vault",
    "currency": "MYR",
    "initialBalance": 10000000000.0
  },
  "ledgerIntegration": {
    "ledgerName": "Mahkota Ledger",
    "ledgerType": "sovereign_perpetual",
    "syncEnabled": true
  },
  "jurisdiction": {
    "country": "Malaysia",
    "jurisdiction": "MALAYSIA",
    "regulatoryFramework": "BANK_NEGARA_MALAYSIA"
  }
}
```

### Environment Variables Reference
```bash
# Required
KORENET_PROD_TOKEN=<production_jwt_token>

# Optional
KORENET_API_URL=https://api.korenet.cloud/api
MAHKOTA_BANK_CONFIG=<json_bank_config>
MAHKOTA_CARD_CONFIG=<json_card_config>
```

---

**Document Classification**: SOVEREIGN_GRADE  
**Last Updated**: 2025-10-18  
**Maintained By**: KoreNet Development Team
