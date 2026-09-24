# BNY Mellon — Vault Topology

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## Corridor vault
| Field | Value |
|---|---|
| Corridor vault ID | `IRVTUS3N_CORRIDOR` |
| Vault pairing ID | `PAIR-IRVTUS3N` |
| Liquidity pool ID | `POOL-IRVTUS3N` |
| Treasury account | `8900123456` |
| Treasury account ID | `SOV-IRVTUS3N-8900123456` |
| Edge node | `edge-bny-mellon-eastus` |
| Indicative vault balance | $5,000,000,000 |
| Pairing manifest | `config/vaults/bny-mellon-treasury-vault-pairing.yaml` |
| Account profile | `config/accounts/bny-mellon.yaml` |

## Pairing flow
1. Bank pairs its nostro at `https://bny-mellon.korenet.cloud/vault` using the mTLS client cert.
2. KoreNet resolves `IRVTUS3N_USD_CORRIDOR` → `IRVTUS3N_CORRIDOR` (`vault_pairing_resolver.py`).
3. Funds post to the corridor vault; settlement confirms at `/settlements` with deal drill-down.
4. Proof-of-Reserves published at `https://bny-mellon.korenet.cloud/proof-of-reserves`.

## Vault security (Key Vault — never inline)
| Secret role | Location |
|---|---|
| mTLS client cert + key (PFX) | `koreconfigsa` / `korenet-kv` (tenant PFX secret) |
| PFX passphrase | Key Vault (`portal-<tenant>-pfx-passphrase` pattern) |
| OAuth client_secret | Key Vault (pulled at build) |
| LICK HMAC key (`KORE_LICK_HMAC_KEY`) | Key Vault |
| JWT HS256 signing key | Key Vault (`korenet-rails-hs256-g1`) |

- Access via Workload Identity + Key Vault CSI driver; zero secrets in manifests or code.
- 2-signatory quorum required for state-changing vault operations.
- Every vault mutation LICK-signed (`X-Kore-LICK-Signature/-Timestamp/-Nonce`) + KoreChain-anchored.
