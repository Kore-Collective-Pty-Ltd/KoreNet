# First Republic Successor — Vault Topology

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

> Vault/pairing IDs follow the canonical `<BIC>_CORRIDOR` / `PAIR-<BIC>` / `POOL-<BIC>` pattern (`vault_pairing_resolver.py`); treasury account assigned at pairing.

## Corridor vault
| Field | Value |
|---|---|
| Corridor vault ID | `FRBKUS6S_CORRIDOR` |
| Vault pairing ID | `PAIR-FRBKUS6S` |
| Liquidity pool ID | `POOL-FRBKUS6S` |
| Treasury account | `(assigned at pairing)` |
| Treasury account ID | `SOV-FRBKUS6S-<acct>` |
| Edge node | `edge-first-republic-successor-eastus` |
| Indicative vault balance | $5,000,000,000 |
| Pairing manifest | `config/vaults/first-republic-successor-treasury-vault-pairing.yaml` |
| Account profile | `config/accounts/first-republic-successor.yaml` |

## Pairing flow
1. Bank pairs its nostro at `https://first-republic-successor.korenet.cloud/vault` using the mTLS client cert.
2. KoreNet resolves `FRBKUS6S_USD_CORRIDOR` → `FRBKUS6S_CORRIDOR` (`vault_pairing_resolver.py`).
3. Funds post to the corridor vault; settlement confirms at `/settlements` with deal drill-down.
4. Proof-of-Reserves published at `https://first-republic-successor.korenet.cloud/proof-of-reserves`.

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
