# KoreNet Welcome Pack — Vector Zulu

## Overview

Sovereign institutional-grade welcome pack for the **Vector Zulu** tenant.
Vector Zulu is provisioned with full admin access and a multi-asset vault
portfolio across fiat, stablecoin, and cryptocurrency.

## Vault Portfolio

| Asset | Amount | Type |
|---|---|---|
| USD (fiat) | 50,000,000,000.00 | SOVEREIGN_INSTITUTIONAL |
| USDT ERC-20 | 25,000,000,000.00 | SOVEREIGN_INSTITUTIONAL |
| BTC | 5,000.00000000 | SOVEREIGN_INSTITUTIONAL |

All vaults are LICK-signed, KoreChain-anchored, Sentinel Tier-A monitored,
T+0 settlement enabled, and fail-closed.

## Tenant Details

| Field | Value |
|---|---|
| Tenant ID | `vector-zulu` |
| Subdomain | `vector.korenet.cloud` |
| Admin Level | FULL ADMIN |
| Sentinel Tier | A |
| Multi-Sig | 2-of-4 Signatories |

## Admin Roles

- `superadmin` — Unrestricted tenant administration
- `vault_admin` — Full vault lifecycle management
- `transfer_admin` — Execute and manage all transfers
- `ledger_admin` — Ledger read, write, reconcile
- `sentinel_admin` — Sentinel configuration and override
- `kip_admin` — KIP submission, approval, rejection
- `compliance_admin` — AML/KYC, OFAC, regulatory
- `treasury_admin` — Treasury and nostro/vostro operations
- `crypto_admin` — Cryptocurrency custody, transfers, signing

## Package Structure

```
vector-zulu/
├── README.md                              # This file
├── config/
│   └── bank-config.yaml                   # Tenant + vault configuration
├── scripts/
│   └── pair_vector_zulu_vault.py          # Vault creation and pairing
├── docs/                                  # API docs and integration guides
└── templates/                             # Certificate and compliance templates
```

## Quick Start

### 1. Set Environment Variables

```bash
source /path/to/vector-zulu/CREDENTIALS.txt  # or export manually
```

### 2. Create and Pair Vaults

```bash
cd scripts/
python3 pair_vector_zulu_vault.py
```

### 3. Verify

```bash
curl --cert "$VECTOR_ZULU_CERT" --key "$VECTOR_ZULU_KEY" --cacert "$VECTOR_ZULU_CA" \
     -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
     "$VECTOR_ZULU_RAILS_URL/api/v1/health"
```

## Prerequisites

- Azure Kubernetes Service (AKS) cluster access
- kubectl CLI tool
- Azure CLI with Key Vault access (koreconfigsa)
- LICK HMAC signing key (`KORE_LICK_HMAC_KEY`)
- Vector Zulu mTLS client certificate

## Security

- **Encryption**: AES-256-GCM at rest, TLS 1.3 in transit
- **Authentication**: mTLS + OAuth 2.0 + JWT Bearer (triple-layered)
- **Authorization**: RBAC with full admin roles
- **Key Management**: Azure Key Vault (koreconfigsa) with HSM backing
- **Signing**: LICK HMAC-SHA256 on all operations
- **Anchoring**: KoreChain blockchain anchoring
- **Monitoring**: Sentinel Tier-A with 4-Signatory Quorum override
- **Fail-Closed**: Any validation failure rejects the operation

## Support

- Onboarding: onboarding@korenet.cloud
- Technical: dev-support@korenet.cloud
- Security: security@korenet.cloud
- Emergency: emergency@korenet.cloud

---
Kore Collective (Pty) Ltd · 2020/118214/07 · The 4one7 Movement NPO · #NotOnMyContinent
