# KoreNet Universal Settlement Configuration - Bank Installation Package

## Overview

This package provides banks with the configuration files needed to integrate with KoreNet's Universal Settlement system. Banks can install this configuration to enable automated or manual posting patterns for their KoreNet integration.

## Package Contents

```
bank-install-package/
├── README.md                           # This file
├── INSTALLATION.md                     # Detailed installation instructions
├── schema/
│   └── settlement-config-schema.yaml   # Configuration schema definition
├── templates/
│   └── bank-settlement-template.yaml   # Template for bank-specific config
└── examples/
    ├── za/                             # South Africa examples
    │   ├── fnb-settlement.yaml
    │   ├── absa-settlement.yaml
    │   ├── standard-bank-settlement.yaml
    │   ├── nedbank-settlement.yaml
    │   └── capitec-settlement.yaml
    ├── us/                             # United States examples
    │   ├── jpmorgan-settlement.yaml
    │   ├── citibank-settlement.yaml
    │   └── bank-of-america-settlement.yaml
    ├── gb/                             # United Kingdom examples
    │   ├── barclays-settlement.yaml
    │   └── lloyds-settlement.yaml
    ├── de/                             # Germany examples
    │   ├── deutsche-bank-settlement.yaml
    │   └── hsbc-germany-settlement.yaml
    ├── nl/                             # Netherlands examples
    │   ├── abn-amro-settlement.yaml
    │   └── ing-settlement.yaml
    └── ae/                             # UAE examples
        ├── emirates-nbd-settlement.yaml
        └── fab-settlement.yaml
```

## Quick Start

1. **Copy the template**: Start with `templates/bank-settlement-template.yaml`
2. **Fill in your bank details**: Update bank code, SWIFT code, and posting preferences
3. **Configure posting rules**: Set AUTOMATED, MANUAL, or HYBRID for each payment rail
4. **Set thresholds**: Define auto-posting limits and manual review thresholds
5. **Deploy**: Place the configuration in your KoreNet integration endpoint

## Posting Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `AUTOMATED` | Straight-through processing via API | Full API integration, real-time clearing |
| `MANUAL` | Requires human intervention at node desk | Correspondent banking, prefunding required |
| `HYBRID` | Automated for standard, manual for exceptions | Mixed integration, threshold-based |

## Settlement Types

| Type | Description | Typical Use |
|------|-------------|-------------|
| `REAL_TIME` | Immediate settlement | RTC, Faster Payments, SEPA Instant |
| `SAME_DAY` | Settlement within same business day | RTGS, Fedwire, CHAPS |
| `T_PLUS_1` | Next business day settlement | SWIFT, International transfers |
| `T_PLUS_2` | Two business days settlement | BACS, Some SEPA |
| `BATCH` | End of day batch processing | EFT batch, ACH batch |

## Support

For integration support, contact:
- Technical Support: integration@korenet.cloud
- Documentation: https://docs.korenet.cloud/settlement

## Version

Package Version: 1.0.0
Compatible with KoreNet API: v77777.7.7+
