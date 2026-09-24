# KoreNet Settlement & Clearing Package

## Overview

The KoreNet Settlement & Clearing Package provides a comprehensive, compliant, and secure solution for processing high-value settlements with cryptographic proof and blockchain anchoring.

## Key Features

- ✅ **Keccak-256 Hash Consistency**: Single hash used for both signing and blockchain anchoring
- ✅ **Dual Approval Workflow**: Mandatory for transactions exceeding thresholds
- ✅ **Compliance Automation**: KYC, AML, sanctions, and PEP screening
- ✅ **Blockchain Anchoring**: Immutable proof on Ethereum mainnet
- ✅ **Basel III Compliance**: Reserve ratio and liquidity requirements
- ✅ **Full Audit Trail**: PostgreSQL ledger with comprehensive tracking
- ✅ **Secure Key Management**: Azure Key Vault integration

## Directory Structure

```
settlement_package/
├── settlement_instruction.json    # Template for new settlements
├── settlement_signed.json          # Signed settlement example
├── config/
│   ├── network_config.json        # Network endpoints & contracts
│   └── compliance_rules.json      # Automated compliance checks
├── scripts/
│   ├── settlement_process.py      # Core settlement processing
│   ├── compliance_validator.py    # Compliance validation
│   ├── anchor_hash.js             # Blockchain anchoring
│   ├── send_eth.js                # ETH transfer execution
│   ├── verify_signature.js        # Signature verification
│   └── key_manager.js             # Secure key handling
├── sql/
│   ├── ledger_schema.sql          # Database schema
│   └── settlement_views.sql       # Reporting views
├── compliance/
│   ├── checklist.md               # Compliance checklist
│   ├── audit_log.md               # Audit trail template
│   └── regulatory_framework.md    # Regulatory compliance
└── runbook.md                      # Operational procedures
```

## Quick Start

### Prerequisites

```bash
# Python dependencies
pip install eth-account eth-utils python-dotenv

# Node.js dependencies  
npm install ethers @azure/identity @azure/keyvault-secrets

# PostgreSQL database
psql -f sql/ledger_schema.sql
```

### Environment Setup

```bash
# Set up environment variables
export SETTLEMENT_INITIATOR_KEY="your_initiator_key"
export SETTLEMENT_APPROVER_KEY="your_approver_key"
export SETTLEMENT_OPERATOR_KEY="your_operator_key"
export ANCHOR_KEY="your_anchor_key"
export AZURE_KEYVAULT_URL="https://korenet-keys.vault.azure.net/"
```

### Basic Workflow

1. **Validate Compliance**
```bash
python3 scripts/compliance_validator.py settlement_instruction.json
```

2. **Sign Settlement**
```bash
python3 scripts/settlement_process.py
```

3. **Verify Signature**
```bash
node scripts/verify_signature.js settlement_signed.json
```

4. **Anchor Hash**
```bash
node scripts/anchor_hash.js settlement_signed.json
```

5. **Execute Settlement**
```bash
node scripts/send_eth.js settlement_signed.json
```

## Security Best Practices

1. **Never hardcode private keys** - Always use environment variables or key management services
2. **Use same Keccak-256 hash** for both signing and anchoring
3. **Implement dual approval** for high-value transactions
4. **Validate all inputs** before processing
5. **Monitor blockchain confirmations** before finalizing
6. **Maintain comprehensive audit logs** for regulatory compliance

## Compliance Framework

The system enforces:
- EU MiCA Regulation compliance
- DLT Pilot Regime (EU) 2022/858
- FATF Travel Rule
- Basel III capital requirements
- GDPR data protection

See [Regulatory Framework](compliance/regulatory_framework.md) for details.

## Key Concepts

### Hash Consistency
**Critical**: The Keccak-256 hash computed from the canonical JSON is used for:
- Digital signature generation (initiator and approver)
- Blockchain anchoring transaction data
- Ledger audit trail reference

This ensures cryptographic consistency and prevents hash mismatches.

### Dual Approval
Transactions exceeding the threshold (default €5M) require:
1. Initiator signature
2. Approver signature
Both signatures are verified against the same Keccak-256 hash.

### Blockchain Anchoring
Settlement hashes are anchored on Ethereum for:
- Immutable proof of settlement
- Timestamp verification
- Regulatory audit trail
- Dispute resolution

## Database Schema

The ledger uses PostgreSQL with:
- UUID primary keys
- Full audit trail support
- Compliance oversight tracking
- Real-time monitoring views
- Automatic timestamp updates

See [Ledger Schema](sql/ledger_schema.sql) for details.

## Monitoring & Reporting

Built-in views provide:
- Settlement summary metrics
- Pending approvals dashboard
- High-value transaction alerts
- Compliance status reports
- Daily settlement metrics
- Blockchain anchoring status

## Emergency Procedures

See [Runbook](runbook.md) for:
- Transaction failure recovery
- Compliance breach procedures
- System contingency plans
- Escalation contacts

## Support

For issues or questions:
- Technical: tech@korenet.cloud
- Compliance: compliance@korenet.cloud
- Security: soc@korenet.cloud

## License

Copyright © 2025 KoreNet. All rights reserved.
