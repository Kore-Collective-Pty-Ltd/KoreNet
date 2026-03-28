# OmniView Visibility and Intelligence Suite

**Version:** 77777.7.7 - Omega Ultra Sovereign Edition

## Overview

The OmniView Visibility and Intelligence Suite provides end-to-end observability across the entire KoreNet ecosystem, including KoreVault, KoreLedger, KoreID, KorePulse, KoreChain, KorePay rails, webhooks, and connected banks.

## Features

### 1. End-to-End Observability
- Real-time monitoring across all KoreNet systems
- Unified visibility dashboard
- Cross-system event correlation

### 2. Visibility Engine
- Consolidates ledger events from vault to bank to KoreChain
- Reconstructs visibility for all transactions
- Flags missing postings or masked entries
- Provides correction suggestions
- Anchors confirmed states into KoreChain

### 3. Global Beneficiary Intelligence
- Extracts beneficiaries from all transactions
- Deduplicates beneficiary records
- Syncs with KoreID
- Produces JSON and PDF reports

### 4. Vault-Bank Trace Reconstruction
- Maps vault events to bank events
- Identifies missing postings
- Provides Devin repair jobs
- Generates bank-officer letters

### 5. KRPT Omni-View Triggers
- Visibility Repair
- Ledger Reconstruction
- Beneficiary Sync
- Chain Anchor
- Operator alerts

### 6. Sentinel Operator Console
- Omni-View dashboards
- Bank-by-bank visibility
- Vault-by-vault visibility
- KRPT trigger control panel
- PDF generator for compliance

## Prerequisites

Before deploying OmniView, ensure you have:

1. **kubectl** - Kubernetes command-line tool
2. **helm** - Kubernetes package manager (v3.x)
3. **Azure CLI** - For Azure authentication
4. **AKS Access** - Credentials for akskoreneet cluster

## Environment Variables

Set the following environment variables before deployment:

```bash
export AZURE_CLIENT_ID="your-client-id"
export AZURE_CLIENT_SECRET="your-client-secret"
export AZURE_TENANT_ID="your-tenant-id"
export AZURE_SUBSCRIPTION_ID="your-subscription-id"
export TEAMS_WEBHOOK_URL="https://hooks.teams.com/..."
```

## Deployment

### Quick Start

```bash
chmod +x deploy_omniview.sh
./deploy_omniview.sh
```

### Custom Configuration

```bash
NAMESPACE=korenet \
RELEASE_NAME=omniview \
IMAGE_TAG=77777.7.7 \
./deploy_omniview.sh
```

## API Endpoints

Once deployed, OmniView exposes the following endpoints:

| Endpoint | Description |
|----------|-------------|
| `/api/v1/omniview/visibility` | Visibility operations |
| `/api/v1/omniview/ledger` | Ledger event operations |
| `/api/v1/omniview/beneficiaries` | Beneficiary intelligence |
| `/api/v1/omniview/traces` | Vault-bank trace operations |
| `/api/v1/omniview/krpt` | KRPT trigger management |
| `/api/v1/omniview/console` | Sentinel operator console |
| `/swagger` | API documentation |
| `/health` | Health check endpoint |

## Package Contents

```
omniview_suite/
├── deploy_omniview.sh          # Main deployment script
├── README.md                   # This file
└── config/
    ├── charts/
    │   └── omniview/           # Helm chart
    │       ├── Chart.yaml
    │       ├── values.yaml
    │       └── templates/
    ├── bicep/
    │   ├── main.bicep          # Azure infrastructure
    │   └── parameters.prod.json
    └── values/
        ├── values.yaml         # Production values
        ├── values.staging.yaml # Staging values
        └── values.local.yaml   # Local development values
```

## Connected Banks

OmniView monitors the following banks by default:

- JPMorgan Chase (JPMCUS33)
- Wise (TRWIGB2L)
- VX Financial (VXFINUS33)
- Capitec (CABLZAJJ)
- Standard Bank (SBZAZAJJ)
- FNB (FIRNZAJJ)
- ABSA (ABSAZAJJ)
- Investec (LOLOAEAD)
- HSBC (HSBCGB2L)
- Citibank (CITIUS33)
- BPER (BPMOIT22)
- Emirates NBD (EBILAEAD)
- Wells Fargo (WFBIUS6S)

## APO Visibility Pipeline

OmniView tracks the APO visibility states:

1. **VISIBLE** - Transaction is visible in the system
2. **DEPENDABLE** - Transaction has been validated
3. **AVAILABLE** - Funds are available for use
4. **SPENDABLE** - Funds can be spent

## Support

For support, contact:
- Email: support@korenet.cloud
- Documentation: https://docs.korenet.cloud

## License

Copyright (c) 2024 Kore Collective Pty Ltd. All rights reserved.
