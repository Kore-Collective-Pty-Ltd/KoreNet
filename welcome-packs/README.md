# KoreNet Welcome Packs for South African Banks

## Overview

This directory contains comprehensive integration welcome packs for SARB and all major South African banks. Each welcome pack includes deployment scripts, configuration files, API documentation, and integration guides for seamless KoreNet integration.

## Available Welcome Packs

### Regulatory

- **SARB** - South African Reserve Bank regulatory compliance and settlement integration

### Commercial Banks

- **Capitec Bank** - Vault pairing, card issuance, and payment rails (SWIFT: CABLZAJJ)
- **Standard Bank** - Payment rails and settlement systems (SWIFT: SBZAZAJJ)
- **First National Bank (FNB)** - Real-time payments and EFT integration (SWIFT: FIRNZAJJ)
- **Nedbank** - Corporate banking and treasury integration (SWIFT: NEDSZAJJ)
- **Absa Bank** - Multi-currency settlement and SWIFT integration (SWIFT: ABSAZAJJ)
- **Bank of Uganda** - Central bank onboarding and sovereign settlement integration (SWIFT: UGBAUGKA)
- **Stanbic Bank Uganda** - Regional bank onboarding and payment rail integration (SWIFT: SBICUGKX)

### Investment Banks

- **Investec Bank** - Treasury operations and nostro account management (SWIFT: INVLZAJJ)

## Package Structure

Each welcome pack follows a standardized structure:

```
<bank-name>/
├── README.md                    # Comprehensive integration guide
├── config/                      # Configuration files
│   ├── bank-config.yaml        # Bank-specific configuration
│   └── compliance-config.yaml  # Compliance settings (SARB only)
├── scripts/                     # Deployment and integration scripts
│   ├── deploy_<bank>_integration.sh
│   ├── pair_<bank>_vault.py
│   ├── configure_<bank>_*.sh
│   └── test_<bank>_integration.sh
├── docs/                        # API documentation and guides
└── templates/                   # Certificate and compliance templates
```

## Quick Start

### 1. Choose Your Bank

Navigate to the appropriate bank directory:

```bash
cd sarb/          # For SARB regulatory integration
cd capitec/       # For Capitec Bank integration
cd standard-bank/ # For Standard Bank integration
cd fnb/           # For FNB integration
cd nedbank/       # For Nedbank integration
cd absa/          # For Absa Bank integration
cd investec/      # For Investec Bank integration
```

### 2. Review Documentation

Each pack includes a comprehensive README.md with:
- Bank details and SWIFT codes
- Prerequisites and environment setup
- API integration examples
- Security configuration
- Troubleshooting guides

### 3. Deploy Integration

Follow the deployment instructions in each pack's README.md:

```bash
# Example for Capitec Bank
cd capitec/scripts/
chmod +x deploy_capitec_integration.sh
./deploy_capitec_integration.sh
```

### 4. Pair Vault

Run the vault pairing script:

```bash
python3 pair_<bank>_vault.py
```

### 5. Test Integration

Verify the integration:

```bash
./test_<bank>_integration.sh
```

## Packaging

To create distributable ZIP packages of all welcome packs:

```bash
./package_all_welcome_packs.sh
```

This creates ZIP files in the `packages/` directory:
- `korenet-sarb-welcome-pack-v7.7.7.zip`
- `korenet-capitec-welcome-pack-v7.7.7.zip`
- `korenet-standard-bank-welcome-pack-v7.7.7.zip`
- `korenet-fnb-welcome-pack-v7.7.7.zip`
- `korenet-nedbank-welcome-pack-v7.7.7.zip`
- `korenet-absa-welcome-pack-v7.7.7.zip`
- `korenet-investec-welcome-pack-v7.7.7.zip`

## User Portal

A comprehensive web portal is available for authenticated access to welcome packs:

```bash
cd ../user-portal/
```

See `user-portal/README.md` for setup instructions.

### Portal Features

- **Role-Based Access Control**: Regular users can only access their bank's pack
- **Secure Authentication**: JWT-based authentication
- **Download Management**: Secure ZIP file downloads
- **Admin Panel**: User management for superadmin users

## Integration Architecture

### Payment Rails

All banks support integration with:
- Real-Time Payments (RTP)
- Electronic Funds Transfer (EFT)
- SWIFT Network
- RTGS (Real-Time Gross Settlement)

### Vault Operations

- Institutional vault creation
- Bank account pairing (Escrow, STP, Bidirectional)
- Virtual card issuance
- Multi-signature authorization

### Compliance

- SARB regulatory compliance
- AML/KYC verification
- OFAC sanctions screening
- Transaction monitoring
- Audit trails

## Prerequisites

- Azure Kubernetes Service (AKS) cluster access
- kubectl CLI tool
- Helm 3.x
- Azure CLI
- Access to Azure Key Vault (korenet-kv and koreconfigsa)
- Bank-specific API credentials

## Environment Variables

Each integration requires specific environment variables:

```bash
export JWT_SECRET="<your-jwt-secret>"
export <BANK>_SWIFT_CODE="<swift-code>"
export <BANK>_BRANCH_CODE="<branch-code>"
export <BANK>_ACCOUNT_NUMBER="<account-number>"
export KORENET_API_ENDPOINT="https://api.korenet.cloud"
```

## Security

All integrations implement:
- **Encryption**: AES-256-GCM at rest, TLS 1.3 in transit
- **Authentication**: JWT Bearer tokens with MFA
- **Authorization**: Role-based access control (RBAC)
- **Key Management**: Azure Key Vault with HSM backing
- **Compliance**: SARB, FICA, POPIA compliant

## Support

For technical support:
- Email: support@korenet.cloud
- Documentation: https://docs.korenet.cloud
- Teams: #bank-integrations

For bank-specific support, refer to each pack's README.md.

## Version

- v7.7.7 - Current production version
- Released: November 2025
- Maintained by: Kore Collective Pty Ltd

## License

Proprietary - Kore Collective Pty Ltd
All rights reserved.
