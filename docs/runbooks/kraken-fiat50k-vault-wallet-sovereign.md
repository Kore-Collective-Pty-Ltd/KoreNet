# Kraken Fiat 50K - Sovereign Vault to Institutional Wallet

Operator runbook for moving **50,000 USD fiat** (or EUR per vault config) from the **Kraken treasury sovereign vault** into the **Kraken exchange vault** paired with **KRAKEN-INST-WALLET**, crediting Kraken institutional custody via internal vault-to-vault transfer and exchange balance sync. **Not** a Kraken withdrawal to an external bank.

**This document does not grant authority to execute payments.** No state-changing operation may proceed without the exact confirmation phrase below.

---

## Runbook metadata

| Field | Value |
| --- | --- |
| **runbookId** | `RB-KRAKEN-FIAT50K-VAULT-WALLET-001` |
| **Operator correlationId** | `SOV-FIAT-KRAKEN-GRANT-20260521` (audit reference; not a substitute for confirmation) |
| **Name** | Kraken Fiat 50K - Treasury Vault ? Exchange Vault / Institutional Wallet |
| **Risk** | CRITICAL |
| **Requires confirmation** | true |
| **Error routing** | `korenet-payment-errors` (transfer), `korenet-vault-errors` (balance/draw), `korenet-infrastructure-errors` (KV, API) |

### Description

Single idempotent vault-to-vault transfer of 50,000 USD from the operator-selected **sovereign source vault** to `VAULT-EXCH-20260202014758-9942DF5B`, then verify Kraken API balance reflects institutional credit for `KRAKEN-INST-WALLET`. Uses LICK signing headers and sovereign override preflight. **No ULL bridge** for fiat (unlike `RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001`). Fail closed on duplicate `correlationId` evidence.

### Source vault selection

| Vault ID | Role | Pairing / activation | Use for 50K fiat grant |
| --- | --- | --- | --- |
| `KRAKEN-CRYPTO-SOVEREIGN-VAULT` | KYC / grant-pack **CRYPTO_SOVEREIGN_PERPETUAL** (documentary USD/EUR/BTC/USDT in international banks pack) | Not in `kraken-vault-pairing.yaml`; not bound to `KRAKEN-20B-USD-POOL` | Operator-specified canonical source when treasury Fabric path is blocked; preflight via `--from-vault-id` |
| `KRAKEN-TREASURY-VAULT-20B` | Operational treasury; `vaultId` on `KRAKEN-20B-USD-POOL` in global activation | Liquidity pool + credit allocate fallback | Default when pool-backed treasury debit is required |
| `VAULT-EXCH-20260202014758-9942DF5B` | Destination exchange vault | `KORE-PAIR-KRAKEN-EXCH-001` in pairing YAML | Always `destVaultId` |
| `KRAKEN-INST-WALLET` | Kraken institutional custody wallet | Paired to `VAULT-EXCH` | Always `destWalletId`; not a vault ledger source |

`KRAKEN-CRYPTO-SOVEREIGN-VAULT` is defined in `generate_international_banks_kyc_packs.py` (KRAKEN bank_key) and `docs/kyc_pack/INTERNATIONAL_BANKS/` manifest only - not registered as a `vaultPairings` funding source. Vault-to-vault still posts `fromVaultId` to Fabric; **Fabric gRPC health is required regardless of source vault**.

### Mandatory confirmation gate

```
CONFIRM RUNBOOK EXECUTION: RB-KRAKEN-FIAT50K-VAULT-WALLET-001
```

MCP: `runbooks_execute` in `infra/mcp-watchdog/servers/runbook-mcp.js`.

---

## Parameters

| Parameter | Required | Default | Notes |
| --- | --- | --- | --- |
| `correlationId` | yes | `SOV-FIAT-KRAKEN-GRANT-20260521` | Propagate to all API calls and evidence |
| `operatorId` | yes | operator UPN | |
| `amount` | yes | `50000` | Fiat units (USD default) |
| `currency` | yes | `USD` | EUR only if treasury vault configured for EUR |
| `sourceVaultId` | yes | `KRAKEN-CRYPTO-SOVEREIGN-VAULT` (operator grant) or `KRAKEN-TREASURY-VAULT-20B` (pool default) | KYC grant: crypto sovereign; pool path: `KRAKEN-20B-USD-POOL` |
| `destVaultId` | yes | `VAULT-EXCH-20260202014758-9942DF5B` | Kraken Exchange Vault |
| `destWalletId` | yes | `KRAKEN-INST-WALLET` | Pairing target in `kraken-vault-pairing.yaml` |
| `signers` | yes | `["bryan-maiden","general-benjii"]` | Vault-to-vault policy |
| `approvedExecution` | yes | `true` | Fail-gate |
| `dryRun` | yes (first pass) | `true` | Read-only preflight only |

Payload template: `artifacts/runbooks/kraken-fiat50k-vault-wallet-payload.json`

---

## Prerequisites

### Vault and pairing

| Resource | Identifier |
| --- | --- |
| Kraken crypto sovereign vault (KYC grant) | `KRAKEN-CRYPTO-SOVEREIGN-VAULT` |
| Kraken treasury vault (20B pool) | `KRAKEN-TREASURY-VAULT-20B` |
| Kraken exchange vault | `VAULT-EXCH-20260202014758-9942DF5B` |
| Institutional wallet | `KRAKEN-INST-WALLET` |
| Pairing config | `config/vaults/kraken-vault-pairing.yaml` (`KORE-PAIR-KRAKEN-EXCH-001`) |

### Secrets (names only)

| Secret | Vault |
| --- | --- |
| `KRAKEN_API_KEY` | `https://koreconfigsa.vault.azure.net` |
| `KRAKEN_API_SECRET` | same |
| Production JWT | `korenet-secrets` / `jwt-secret-key` |

### Sovereign evidence

| Artifact | Path |
| --- | --- |
| Global activation | `deployments/sovereign_evidence/global_activations/global-SOV-RESUME-ALL-20260521.json` |
| Kraken pool | Global activation entry `KRAKEN-20B-USD-POOL` / `KRAKEN-TREASURY-VAULT-20B` |

---

## Hard fail gates

1. Confirmation phrase not exact for `RB-KRAKEN-FIAT50K-VAULT-WALLET-001`.
2. Evidence file `deployments/sovereign_evidence/kraken_fiat/SOV-FIAT-KRAKEN-GRANT-20260521/execution_complete.json` already exists (idempotency - no duplicate transfer).
3. Source vault aggregated balance &lt; 50,000 USD spendable.
4. Kraken pairing not `ACTIVE` / `PRODUCTION` in `kraken-vault-pairing.yaml`.
5. `GET /api/v1/exchange/kraken/balance` returns 401/403 (keys not mounted).
6. `dryRun` still `true` during state-changing steps.
7. `approvedExecution` not `true`.

---

## Ordered steps

### Steps 1�4 (read-only preflight)

1. Verify global activation includes Kraken treasury pool (when using `KRAKEN-TREASURY-VAULT-20B`).
2. `GET /api/vault/{sourceVaultId}/aggregated-balance` - confirm ? 50,000 USD.
3. `GET /api/vault/VAULT-EXCH-20260202014758-9942DF5B/aggregated-balance` - baseline dest.
4. `GET /api/v1/exchange/kraken/balance` - Kraken API connectivity (Bearer JWT).
5. Optional: `GET /api/v1/universal-ledger/blockchain-bridge/readiness` - not required for fiat; record skip if 503.

### Step 5 - Operator confirmation (mandatory: AGENTS.md confirmation gate — money movement / vault state; role: authorized operator; resume automation: never — the phrase IS the gate)

Operator must type: `CONFIRM RUNBOOK EXECUTION: RB-KRAKEN-FIAT50K-VAULT-WALLET-001`

### Step 6 - Single vault-to-vault transfer (state-changing)

`POST /api/Transfer/vault-to-vault`

```json
{
  "fromVaultId": "KRAKEN-CRYPTO-SOVEREIGN-VAULT",
  "toVaultId": "VAULT-EXCH-20260202014758-9942DF5B",
  "amount": 50000,
  "signers": ["bryan-maiden", "general-benjii"],
  "correlationId": "SOV-FIAT-KRAKEN-GRANT-20260521"
}
```

Capture `transferId`. **One transfer only** per `correlationId`.

### Step 7 - Kraken institutional credit verify (read-only)

1. `GET /api/v1/exchange/kraken/balance` - USD/ZUSD increase ? 50,000 net fees.
2. `GET /api/vault/VAULT-EXCH-20260202014758-9942DF5B/aggregated-balance` - credited.

### Step 8 - Evidence

Write under `deployments/sovereign_evidence/kraken_fiat/SOV-FIAT-KRAKEN-GRANT-20260521/`:

- `preflight_report.json`
- `execution_summary.json`
- `execution_complete.json` (only on success - blocks retries)

---

## Expected outcome

| Outcome | Verification |
| --- | --- |
| Source vault debited | 50,000 USD from `sourceVaultId` (e.g. `KRAKEN-CRYPTO-SOVEREIGN-VAULT`) |
| Exchange vault credited | `VAULT-EXCH-20260202014758-9942DF5B` +50,000 |
| Kraken wallet | Balance API shows institutional USD credit |
| Idempotency | No second transfer for same `correlationId` |

---

## Rollback

No automatic reversal. Compensating transfer requires new runbook and confirmation phrase.

---

## Related references

| Topic | Location |
| --- | --- |
| USDT ULL Kraken runbook | `docs/runbooks/deutsche-bank-usdt10k-ull-kraken-sovereign.md` |
| Execution script | `Scripts/kraken/execute_kraken_fiat50k_vault_wallet_grant.py` |
| KYC vault definition | `generate_international_banks_kyc_packs.py` (KRAKEN `vault_id`) |

### CLI (read-only preflight)

```bash
python Scripts/kraken/execute_kraken_fiat50k_vault_wallet_grant.py \
  --correlation-id SOV-FIAT-KRAKEN-GRANT-20260521 \
  --from-vault-id KRAKEN-CRYPTO-SOVEREIGN-VAULT \
  --dry-run
```

### CLI (state-changing - requires confirmation phrase)

```bash
python Scripts/kraken/execute_kraken_fiat50k_vault_wallet_grant.py \
  --correlation-id SOV-FIAT-KRAKEN-GRANT-20260521 \
  --from-vault-id KRAKEN-CRYPTO-SOVEREIGN-VAULT \
  --execute \
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-KRAKEN-FIAT50K-VAULT-WALLET-001"
```
| Kraken API | `KoreNet.API/Controllers/KrakenController.cs` |
| Vault-to-vault | `KoreNet.API/Controllers/TransferController.cs` |
