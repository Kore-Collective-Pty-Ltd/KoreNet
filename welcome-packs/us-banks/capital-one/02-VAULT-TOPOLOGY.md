# Capital One, N.A. — Vault Topology

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

> Vault/pairing IDs follow the canonical `<BIC>_CORRIDOR` / `PAIR-<BIC>` / `POOL-<BIC>` pattern (`vault_pairing_resolver.py`); treasury account assigned at pairing.

## Corridor vault
| Field | Value |
|---|---|
| Corridor vault ID | `HIBKUS3E_CORRIDOR` |
| Vault pairing ID | `PAIR-HIBKUS3E` |
| Liquidity pool ID | `POOL-HIBKUS3E` |
| Treasury account | `(assigned at pairing)` |
| Treasury account ID | `SOV-HIBKUS3E-<acct>` |
| Edge node | `edge-capital-one-eastus` |
| Indicative vault balance | $5,000,000,000 |
| Pairing manifest | `config/vaults/capital-one-treasury-vault-pairing.yaml` |
| Account profile | `config/accounts/capital-one.yaml` |

## Pairing flow
1. Bank pairs its nostro at `https://capital-one.korenet.cloud/vault` using the mTLS client cert.
2. KoreNet resolves `HIBKUS3E_USD_CORRIDOR` → `HIBKUS3E_CORRIDOR` (`vault_pairing_resolver.py`).
3. Funds post to the corridor vault; settlement confirms at `/settlements` with deal drill-down.
4. Proof-of-Reserves published at `https://capital-one.korenet.cloud/proof-of-reserves`.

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
