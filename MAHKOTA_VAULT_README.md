# Mahkota Ledger Sovereign Perpetual Vault - Quick Start Guide

## Quick Setup

### 1. Set Production Token
```bash
export KORENET_PROD_TOKEN="your_production_token_here"
```

### 2. Run Vault Creation
```bash
python3 create_mahkota_sovereign_perpetual_vault.py
```

## What Gets Created

✅ **Sovereign Perpetual Vault**
- 10B MYR initial balance
- Mahkota Ledger integration
- Multi-signature authorization (2 of 2)
- Production mode enabled

✅ **Features Enabled**
- Escrow, STP, Ledger Sync
- KoreNow, KoreHQ, KoreNation
- Infinity & Perpetual features

✅ **Documentation Generated**
- Vault certificate (JSON)
- Creation summary (JSON)
- Digital signatures & notarization

## Optional: Bank Account Pairing

```bash
export MAHKOTA_BANK_CONFIG='{
  "bankName": "Your Bank",
  "swiftCode": "SWIFTXXX",
  "accountNumber": "1234567890",
  "branchCode": "123456",
  "accountHolder": "Account Name",
  "accountType": "business",
  "currency": "MYR",
  "country": "Malaysia"
}'
```

## Optional: Card Pairing

```bash
export MAHKOTA_CARD_CONFIG='{
  "cardNumber": "1234567890123456",
  "expiryDate": "12/28",
  "cvv": "123",
  "cardholderName": "CARD HOLDER",
  "cardType": "visa",
  "vaultLinked": true,
  "spendingEnabled": true
}'
```

## Output Files

After successful execution:
- `Mahkota_Sovereign_Vault_Certificate_YYYYMMDD_HHMMSS.json`
- `mahkota_vault_creation_summary_YYYYMMDD_HHMMSS.json`

## Key Details

- **Jurisdiction**: Malaysia
- **Regulatory Framework**: Bank Negara Malaysia
- **Compliance Level**: SOVEREIGN_GRADE
- **Authorized Signers**: General Benjii, BW Maiden
- **Multi-Sig Threshold**: 2
- **Weekly Limit**: 5B MYR (50% of vault)
- **Minimum Balance**: 100K MYR

## API Endpoints

- Vault Creation: `POST /api/bank-registration/sovereign-vault`
- Bank Pairing: `POST /api/transfer/pair-bank-account`
- Card Pairing: `POST /api/vault/{vaultId}/pair-existing-card`
- Escrow: `POST /api/escrow/create`

## Support

For detailed documentation, see: `MAHKOTA_SOVEREIGN_VAULT_DOCUMENTATION.md`

---
**Created**: 2025-10-18  
**Version**: 1.0
