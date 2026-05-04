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
├── README.md                                        # This file
├── CREDENTIALS.env                                  # Shell environment variable file (source this first)
├── VECTOR_ZULU_CREDENTIALS_AND_INSTRUCTIONS.md      # Full credential reference
├── RUNBOOK.md                                       # Operational procedures and error reference
├── config/
│   └── bank-config.yaml                             # Tenant + vault configuration
├── scripts/
│   ├── pair_vector_zulu_vault.py                    # Vault creation and pairing
│   ├── issue_vector_zulu_mtls_cert.ps1              # mTLS certificate issuance (KoreNet Issuing CA G1)
│   └── provision_vector_zulu_secrets.ps1            # Client secret + JWT provisioning into Azure Key Vault
├── tools/
│   └── vz_mtls_client.py                            # CLI client — all VZ operations (mTLS + OAuth + LICK)
├── certificates/
│   ├── vector-zulu-client.crt                       # mTLS client certificate (4096-bit RSA, 1yr)
│   ├── vector-zulu-client.key                       # Private key (keep secure, never log)
│   ├── vector-zulu-client.pem                       # PEM bundle
│   ├── vector-zulu-client.fullchain.pem             # Full chain PEM
│   ├── vector-zulu-client.pfx                       # PKCS#12 for .NET / Windows consumers
│   ├── vector-zulu-client.csr                       # Original CSR
│   ├── korenet-issuing-ca.crt                       # KoreNet Issuing CA G1 certificate
│   └── vector-zulu-client-mtls-metadata.json        # Certificate metadata and fingerprints
├── docs/
│   ├── integration-guide.md                         # Step-by-step integration guide (Python, C#, curl)
│   └── api-reference.md                             # Full API endpoint reference
├── templates/
│   ├── csr-renewal.cnf                              # OpenSSL CSR config for annual certificate renewal
│   └── compliance-attestation.md                    # Quarterly compliance attestation template
└── vector.zip                                       # Delivery archive of all package files
```

## Quick Start

### 1. Set Environment Variables

```bash
# Bash / Linux / macOS — retrieves live secrets from Azure Key Vault
source CREDENTIALS.env

# PowerShell (Windows) — run provisioning script to populate AKV then set vars:
# pwsh -File scripts/provision_vector_zulu_secrets.ps1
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
