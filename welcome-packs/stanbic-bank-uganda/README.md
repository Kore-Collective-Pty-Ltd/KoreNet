# Stanbic Bank Uganda - KoreNation Integration Welcome Pack

## Overview

Welcome to the KoreNet and KoreNation integration pack for Stanbic Bank Uganda. This welcome pack provides the bank-specific onboarding steps, vault pairing guidance, and integration references needed to connect Stanbic Uganda rails into KoreNet.

## Bank Details

- **Bank Name**: Stanbic Bank Uganda Limited
- **SWIFT Code**: SBICUGKX
- **Country**: Uganda (UG)
- **Currency**: UGX (Ugandan Shilling)
- **Branch Code**: 000230
- **Jurisdiction**: BOU (Bank of Uganda)

## Package Contents

- `config/bank-config.yaml` - Bank-specific configuration and rail settings
- `scripts/pair_stanbic_bank_uganda_vault.py` - Vault pairing helper
- `scripts/deploy_stanbic_bank_uganda_integration.sh` - Onboarding/deployment wrapper
- `scripts/test_stanbic_bank_uganda_integration.sh` - Connectivity check and smoke test

## Quick Start

### 1. Set Environment Variables

```bash
export STANBIC_BANK_UGANDA_SWIFT_CODE="SBICUGKX"
export STANBIC_BANK_UGANDA_BRANCH_CODE="000230"
export STANBIC_BANK_UGANDA_ACCOUNT_NUMBER="<your-account-number>"
export JWT_SECRET="${JWT_SECRET}"
```

### 2. Pair the Vault

```bash
cd scripts/
python3 pair_stanbic_bank_uganda_vault.py
```

### 3. Run the Deployment Wrapper

```bash
./deploy_stanbic_bank_uganda_integration.sh
```

### 4. Test Connectivity

```bash
./test_stanbic_bank_uganda_integration.sh
```

## Integration Notes

Stanbic Bank Uganda integration is configured for:

- **UNISS** - National instant settlement rail
- **EFT** - Electronic funds transfer
- **RTGS** - Real-time gross settlement
- **SWIFT** - Cross-border messaging via SBICUGKX
- **EAPS** - East African Payment System
- **PAPSS** - Pan-African Payment and Settlement System

## Vault Pairing

The pairing flow uses KoreNet API endpoints to create an institutional vault and then attach the Stanbic Uganda account in bidirectional mode. Use the generated JWT token and the bank account number from a secure source.

## Security

- Store credentials in Azure Key Vault or an equivalent secure secret store
- Never commit private keys, account numbers, or tokens to source control
- Use the principle of least privilege for all integration accounts
- Rotate integration secrets on a defined schedule

## Support

- API: [api.korenet.cloud](https://api.korenet.cloud)
- Documentation: [docs.korenet.cloud](https://docs.korenet.cloud)
- Support: [support@korenet.cloud](mailto:support@korenet.cloud)

## Version

- v7.7.7 - KoreNation welcome pack
- Maintained by Kore Collective Pty Ltd
