# Deutsche Bank USDT 10K - ULL Bridge to Kraken (Sovereign Stack)

Operator runbook for moving **10,000 USDT** from the **Deutsche Bank institutional vault** through the **Universal Ledger (ULL) blockchain bridge** into the **Kraken institutional wallet**, using the full KoreNet sovereign stack (LICK, UV, GFO, orchestrator, evidence packs).

**This document does not grant authority to execute payments.** No state-changing operation may proceed without the exact confirmation phrase below and an authorized human operator. Agents must not call execution endpoints without operator confirmation.

---

## Runbook metadata

| Field | Value |
| --- | --- |
| **runbookId** | `RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001` |
| **Name** | Deutsche Bank USDT 10K - ULL ? Kraken Institutional |
| **Risk** | CRITICAL |
| **Requires confirmation** | true |
| **Error routing topic** | `korenet-payment-errors` (payment/crypto transfer class) |
| **Infrastructure errors** | `korenet-infrastructure-errors` (ULL deploy, cluster, Key Vault) |
| **Vault errors** | `korenet-vault-errors` (vault draw, balance, pairing) |

### Description

Orchestrate a fail-gated, evidence-backed transfer of 10,000 USDT (ERC20) from vault `KORE-USDT-VAULT-20B-DEUTSCHE` (Deutsche Bank AG institutional treasury) via ULL (`ull.korenet.svc`, chart `Infrastructure/helm/korenet-umbrella/charts/ull`) and Vale/crypto routing, with final credit to Kraken institutional wallet `KRAKEN-INST-WALLET` using Kraken API credentials from Key Vault. Full sovereign stack preflight (board signoff, global activation, LICK/UV, GFO) is mandatory before any state-changing step.

### Mandatory confirmation gate

Before any state-changing runbook execution, the human operator must type the **exact** phrase:

```
CONFIRM RUNBOOK EXECUTION: RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001
```

If the phrase does not match exactly, stop, reject execution, log with `correlationId`, and publish to `korenet-infrastructure-errors` with code `RUNBOOK_CONFIRMATION_MISMATCH`.

MCP / fleet execution surface: `runbooks_execute` with `runbookId`, `confirmationPhrase`, `correlationId`, and `parameters` (see `infra/mcp-watchdog/servers/runbook-mcp.js`).

---

## Parameters

| Parameter | Required | Default / anchor | Notes |
| --- | --- | --- | --- |
| `correlationId` | yes | operator-supplied UUID | Propagate to every API call, audit log, Service Bus event, and evidence artifact filename |
| `operatorId` | yes | UPN or fleet operator id | e.g. `bryan@korenet.cloud` |
| `amount` | yes | `10000` | USDT units (not wei); must match vault draw authorization |
| `asset` | yes | `USDT` | ERC20 on Ethereum mainnet unless corridor policy specifies TRC20 |
| `network` | yes | `ERC20` | Align with `config/vaults/kraken-vault-pairing.yaml` withdrawal/deposit keys |
| `sourceVaultId` | yes | `KORE-USDT-VAULT-20B-DEUTSCHE` | Deutsche institutional vault; Helm: `KRAKEN_DEUTSCHE_VAULT_ID` |
| `sourceBankCode` | yes | `DEUTSCHE` / `DEUTSCHE_BANK` | BIC `DEUTDEFF`; connector `deutsche-bank-api-connector` |
| `destWalletId` | yes | `KRAKEN-INST-WALLET` | Kraken institutional custody wallet |
| `destVaultId` | yes | `VAULT-EXCH-20260202014758-9942DF5B` | Kraken Exchange Vault (pairing target) |
| `destExchange` | yes | `kraken` | `UniversalValeBridgeService` / `KrakenController` |
| `krakenWithdrawalKey` | yes | policy name only | Kraken pre-approved withdrawal key label (not the secret value) |
| `approvedExecution` | yes | `true` | Fail-gate: must be true for production transfer |
| `signers` | yes | `["bryan-maiden","general-benjii"]` | Match liquidity-bridge and sovereign payment conventions |
| `koreId` | generated | - | Issued at execution via `IKoreIdService`; bind to all phases |
| `uetr` | optional | UUIDv4 lowercase | Use when cross-rail evidence requires UETR |
| `dryRun` | optional | `true` for first pass | Read-only preflight only; no draw, bridge, or Kraken withdraw |

Example parameter object (store under `artifacts/runbooks/deutsche-usdt10k-ull-kraken-payload.json`):

```json
{
  "correlationId": "<uuid>",
  "operatorId": "bryan@korenet.cloud",
  "amount": 10000,
  "asset": "USDT",
  "network": "ERC20",
  "sourceVaultId": "KORE-USDT-VAULT-20B-DEUTSCHE",
  "sourceBankCode": "DEUTSCHE",
  "destWalletId": "KRAKEN-INST-WALLET",
  "destVaultId": "VAULT-EXCH-20260202014758-9942DF5B",
  "destExchange": "kraken",
  "krakenWithdrawalKey": "Ak",
  "approvedExecution": true,
  "signers": ["bryan-maiden", "general-benjii"],
  "dryRun": true
}
```

---

## Prerequisites

### Sovereign evidence (read-only verification)

Confirm these artifacts exist and `correlationId` / bank slug align before execution:

| Artifact | Path |
| --- | --- |
| Deutsche board signoff | `deployments/sovereign_evidence/full_bank_onboarding/board_signoffs/deutsche-bank-SOV-RESUME-ALL-20260521.json` |
| Full bank onboarding bundle | `deployments/sovereign_evidence/full_bank_onboarding/full-onboard-SOV-RESUME-ALL-20260521.json` |
| Global sovereign activation | `deployments/sovereign_evidence/global_activations/global-SOV-RESUME-ALL-20260521.json` |

Board signoff must show `bankSlug: deutsche-bank`, `swiftBic: DEUTDEFF`, and `sovereignStackOverride: true`. Global activation must list pool `DEUTSCHE-40B-EUR-POOL` / vault `DEUTSCHE-TREASURY-VAULT-40B` and Kraken pool `KRAKEN-20B-USD-POOL` / `KRAKEN-TREASURY-VAULT-20B` where applicable.

### Vault and wallet pairing

| Resource | Identifier | Config reference |
| --- | --- | --- |
| Deutsche USDT vault | `KORE-USDT-VAULT-20B-DEUTSCHE` | `config/vaults/kraken-vault-pairing.yaml` (pairing `KORE-PAIR-KRAKEN-DEUTSCHE-001`) |
| Kraken institutional wallet | `KRAKEN-INST-WALLET` | Same file - `wallet.walletId` |
| Kraken exchange vault | `VAULT-EXCH-20260202014758-9942DF5B` | Same file - `vaultPairings[0]` |
| Vale bridge (internal) | `http://vale.korenet.svc:80` | `bridgeConnections.vale.internalEndpoint` |

### Secrets and Key Vault (names only - never log values)

| Secret name | Vault | Consumed as |
| --- | --- | --- |
| `KRAKEN_API_KEY` | `https://koreconfigsa.vault.azure.net` | `Kraken:ApiKey` / `KRAKEN_API_KEY` |
| `KRAKEN_API_SECRET` | `https://koreconfigsa.vault.azure.net` | `Kraken:ApiSecret` / `KRAKEN_API_SECRET` |
| `UNIVERSAL_LICK_HMAC_KEY` | Kubernetes `korenet-secrets` | ULL pod LICK (chart `charts/ull/values.yaml`) |
| `bank-deutsche-client-id` | Key Vault (umbrella) | Deutsche connector OAuth |
| `bank-deutsche-client-secret` | Key Vault (umbrella) | Deutsche connector OAuth |
| `bank-deutsche-base-url` | Key Vault (umbrella) | `Infrastructure/helm/umbrella-controlplane/values.yaml` |
| Production JWT | `korenet-secrets` / `jwt-secret-key` | Bearer for gated API calls |

Documented in `KoreNet.API/DEPLOYMENT-KV-SECRETS.md` (Kraken section). Verify secrets exist with Azure CLI or workload identity - do not paste secret material into tickets or chat.

### ULL deployment health

ULL must be reachable before bridge phases. Reference: `docs/ops/ull-deployment-2026-05-21.md`, recovery script `Scripts/ops/ensure-ull-deployment.ps1`.

| Check | Endpoint / command | Pass criteria |
| --- | --- | --- |
| ULL pod ready | `kubectl get deploy ull -n default` | `readyReplicas >= 1` |
| ULL readiness probe | `curl -sf http://ull/health/ready` | HTTP 200 |
| Bridge health (API) | `GET https://api.korenet.cloud/api/v1/universal-ledger/blockchain-bridge/health` | `success: true`, `failGated: true` |
| Bridge readiness (API) | `GET https://api.korenet.cloud/api/v1/universal-ledger/blockchain-bridge/readiness` | HTTP 200, `ready: true` (not 503 / connection refused) |

Helm chart: `Infrastructure/helm/korenet-umbrella/charts/ull` (`fullnameOverride: ull`, image `korenetsacr.azurecr.io/korenet-api:sovereign-global-20260521-v6`). Umbrella: `ull.enabled: true` in `Infrastructure/helm/korenet-umbrella/values.yaml`.

### Production mode gates

- `NO_MOCKS`, `NO_STUBS`, `NO_SIMULATION`, `PRODUCTION_MODE` enabled on ULL/API (see ULL chart env).
- `BLOCKCHAIN_MODE=PRODUCTION` on ULL deployment.
- No placeholder Kraken or JWT values in the execution shell.
- `.agents/skills/testing-payment-execution` - use for script smoke only; payment dispatch still requires this runbook confirmation.

### correlationId guidance

1. Generate once at runbook start: `correlationId = <uuidv4>` (lowercase hyphenated).
2. Include in: ULL bridge request body (`UniversalLedgerBridgeRequest.CorrelationId`), vault transfer audit, Kraken order/withdraw audit, Service Bus payment error events, Teams ops alert, evidence JSON under `deployments/sovereign_evidence/` or timestamped execution folder.
3. Never reuse a `correlationId` from a failed attempt for a retry - issue a new id and link via `priorCorrelationId` in notes only.
4. Structured logs must be JSON: `{ "correlationId", "runbookId", "koreId", "phase", "outcome" }`.

---

## Hard fail gates

Do not continue if any gate is red:

1. Confirmation phrase not exact match for `RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001`.
2. Missing or expired sovereign evidence files for `deutsche-bank` / global activation.
3. ULL readiness returns 503 or `connection refused` to `ull.korenet.svc:80`.
4. `KRAKEN_API_KEY` or `KRAKEN_API_SECRET` absent in Key Vault or not mounted in `korenet-api` pods.
5. Source vault balance below 10,000 USDT spendable (aggregated balance check).
6. Kraken pairing `config/vaults/kraken-vault-pairing.yaml` not `ACTIVE` / `PRODUCTION`.
7. `approvedExecution` is not `true` or signers list incomplete.
8. `dryRun` still `true` when attempting state-changing steps (operator error).
9. Any mock/stub/simulation flag detected in runtime env.
10. LICK/UV preflight failure on vault draw or bridge POST.

---

## Ordered steps

All steps assume an authorized operator. **Steps 8�11 are state-changing** and require the confirmation phrase.

### Step 1 - Evidence and corridor lock (read-only)

1. Verify `deutsche-bank-SOV-RESUME-ALL-20260521.json` board signoff and global activation entries for `DEUTSCHE` and `KRAKEN`.
2. Bind `correlationId`, `runbookId`, vault ids, and amount into the signed
   approval envelope — the executor emits the correlated audit/event record
   automatically. *(automation-gap: on the operator-script path (not
   `runbooks_execute`) there is no automatic parameter record — blocked on
   registering this runbook in the governed executor catalog; until then the
   operator notes the parameter set in the operator bridge channel.)*
3. Stop on any mismatch between parameters and pairing config.

### Step 2 - ULL and API preflight (read-only)

1. Run `Scripts/ops/ensure-ull-deployment.ps1` if readiness was failing (see `docs/ops/ull-deployment-2026-05-21.md`).
2. Confirm bridge health and readiness URLs (table above).
3. Optional: `GET /api/v1/exchange/kraken/ticker/USDTUSD` (anonymous) for market sanity - not authorization to transfer.

### Step 3 - Vault balance and pairing (read-only)

1. `GET /api/vault/{sourceVaultId}/aggregated-balance` - confirm ? 10,000 USDT available.
2. `GET /api/vault/{sourceVaultId}/paired-wallet-balances` - reconcile with Kraken pairing addresses in `kraken-vault-pairing.yaml` (names/ids only in logs).
3. Document baseline balances in evidence folder keyed by `correlationId`.

### Step 4 - Kraken connectivity (read-only)

1. With production Bearer JWT, `GET /api/v1/exchange/kraken/balance` - confirms API key resolution from Key Vault.
2. Verify institutional wallet mapping `KRAKEN-INST-WALLET` ? `VAULT-EXCH-20260202014758-9942DF5B`.
3. Fail closed on 401/403 from Kraken.

### Step 5 - Shadow ledger seed (optional, gated)

If corridor policy requires shadow entry before draw:

`POST /api/v1/universal-ledger/blockchain-bridge/seed-shadow`

```json
{
  "correlationId": "<correlationId>",
  "vaultId": "KORE-USDT-VAULT-20B-DEUTSCHE",
  "koreId": "<pre-assigned or generated>",
  "paymentId": "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001-<correlationId>"
}
```

Expect `success: true`, `failGated: true`, `created: true`.

### Step 6 - Operator confirmation (mandatory: AGENTS.md confirmation gate — money movement / settlement state; role: authorized operator; resume automation: never — the phrase IS the gate)

Agent proposes runbook with parameters and expected outcome. Operator must reply with:

`CONFIRM RUNBOOK EXECUTION: RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001`

Without this exact string, abort and publish audit to `korenet-infrastructure-errors`.

### Step 7 - Vault USDT draw (state-changing)

Route: `POST /api/vault/KORE-USDT-VAULT-20B-DEUTSCHE/transfer-usdt`

Body (illustrative - align with `USDTTransferRequest` and internal routing to ULL/Vale):

```json
{
  "amount": 10000,
  "toAddress": "<ULL-or-Vale-routing-address-per-policy>",
  "signers": ["bryan-maiden", "general-benjii"],
  "correlationId": "<correlationId>",
  "approvedExecution": true
}
```

Capture `transferId`, `koreId`, audit events. On failure ? `korenet-vault-errors`.

Alternative sovereign script reference (operator CLI, not agent-autonomous): repo root `execute_deutsche_bank_kore_usdt_vault_166b_usdt_20k_eth.py` or `Scripts/deutsche_bank_universal_ledger_clearance_funds_release.py` only when explicitly approved and wired to this `correlationId`.

### Step 8 - ULL bridge phases (state-changing)

Execute in order; stop on any `failGated` error:

| Phase | Method | Path |
| --- | --- | --- |
| Anchor | POST | `/api/v1/universal-ledger/blockchain-bridge/anchor` |
| Sync | POST | `/api/v1/universal-ledger/blockchain-bridge/sync` |
| Bridge | POST | `/api/v1/universal-ledger/blockchain-bridge/bridge` |
| Reconcile | POST | `/api/v1/universal-ledger/blockchain-bridge/reconcile` |
| Broadcast | POST | `/api/v1/universal-ledger/blockchain-bridge/broadcast` |

Request body template (`UniversalLedgerBridgeRequest`):

```json
{
  "correlationId": "<correlationId>",
  "vaultId": "KORE-USDT-VAULT-20B-DEUTSCHE",
  "koreId": "<koreId>",
  "ledgerId": "ULL",
  "chainId": "ethereum-mainnet",
  "paymentId": "RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001-<correlationId>"
}
```

Or consolidated: `POST .../run-all` with the same body when policy allows atomic phases.

Service Bus topic on broadcast: per `UniversalLedgerBridgeBroadcastResult.ServiceBusTopic` (audit trail).

### Step 9 - Vale / exchange bridge to Kraken (state-changing)

1. `UniversalValeBridgeService.BridgeCryptoExchangeAsync("kraken", "USDT", 10000, <destAddress>, "KORE-USDT-VAULT-20B-DEUTSCHE")` via production API surface (`api/bridge/vale/crypto-transfer` or orchestrated equivalent).
2. Confirm Vale internal endpoint `http://vale.korenet.svc:80` healthy.
3. Audit: `ValeBridgeCryptoTransferInitiated` / `ValeBridgeCryptoTransferCompleted`.

### Step 10 - Kraken institutional credit (state-changing)

Confirm funds landed in Kraken custody:

1. `GET /api/v1/exchange/kraken/balance` - USDT increase ? 10,000 (net of fees).
2. If policy uses internal ledger credit instead of on-chain deposit, follow treasury ops playbook for exchange vault `VAULT-EXCH-20260202014758-9942DF5B`.

Optional withdraw to external address only if runbook scope extends (not default for this runbook).

### Step 11 - Postflight evidence and GFO (read-only + audit)

1. Generate pay pack / execution summary PDF per `.agents/skills/testing-payment-packs` conventions.
2. Write execution summary JSON under a timestamped folder; include `runbookId`, `correlationId`, `koreId`, phase outcomes, LICK/UV counts.
3. Run GFO spot-check (16 ops on ULL chart or 36/777 per org policy) - record `operations_completed` without marking complete unless all required ops executed.
4. Post Teams structured alert with `correlationId` (no secrets, no full wallet addresses in public channels).
   *(automated when executed via `runbooks_execute` — the governed executor's
   Teams routing emits the alert; manual post retained only for the
   operator-script path. automation-gap: same executor registration dependency
   as Step 1 item 2.)*

---

## Expected outcome

On success:

| Outcome | Verification |
| --- | --- |
| Deutsche vault debited | 10,000 USDT (+ fees) from `KORE-USDT-VAULT-20B-DEUTSCHE` |
| ULL bridge | `RUN_ALL_COMPLETE` or per-phase `success: true`, `failGated: true` |
| Kraken wallet | `KRAKEN-INST-WALLET` / exchange vault shows +10,000 USDT (or equivalent booked balance) |
| Audit | `koreId` traceable across vault, ULL, Vale, Kraken audit events |
| Evidence | Board/global sovereign refs + operator execution summary bound to `correlationId` |
| SLA | T+0 settlement per pairing `settlementMode` |

Response shapes (illustrative): `{ "success": true, "koreId", "transferId", "correlationId", "status": "completed", "exchange": "kraken" }`.

---

## Rollback and abort

| Situation | Action |
| --- | --- |
| Pre-confirmation | Abort freely; no state change. Document reason with `correlationId`. |
| Post vault draw, ULL fails | **Stop.** Do not retry Kraken credit. Open incident; publish `korenet-payment-errors`. Preserve vault `transferId`; run reconcile on ULL. |
| ULL succeeded, Kraken not credited | Hold corridor; `POST .../reconcile` with same `koreId`; escalate to Lord Vader / treasury ops. |
| Duplicate execution detected | Fail-closed; duplicate detection in universal pipeline - do not re-confirm same amount without new `correlationId`. |
| ULL deployment broken | Run `Scripts/ops/ensure-ull-deployment.ps1`; roll back Helm image tag only via separate infra runbook - not in payment path. |
| Kraken API key compromise suspected | Rotate `KRAKEN_API_KEY` / `KRAKEN_API_SECRET` in `koreconfigsa` via Key Vault rotation runbook; revoke active keys at Kraken. |

**No automatic reversal of on-chain or exchange movements.** Any compensating transfer requires a new runbook and confirmation phrase.

---

## Related references

| Topic | Location |
| --- | --- |
| AGENTS.md confirmation gate | Repository root `AGENTS.md` |
| ULL deployment recovery | `docs/ops/ull-deployment-2026-05-21.md` |
| Liquidity bridge USDT (different corridor) | `docs/runbooks/liquidity-bridge-erc20-usdt.md` |
| Kraken ? Deutsche pairing | `config/vaults/kraken-vault-pairing.yaml` |
| Kraken API | `KoreNet.API/Controllers/KrakenController.cs` - `/api/v1/exchange/kraken` |
| ULL bridge API | `KoreNet.API/Controllers/UniversalBlockchainLedgerBridgeController.cs` |
| Payment execution testing | `.agents/skills/testing-payment-execution/SKILL.md` |
| OpenAPI runbook execute | `docs/integration/runbooks-openapi.yaml` |

---

## Contacts and ownership

- **Corridor:** Deutsche Bank AG ? Kraken institutional
- **Infrastructure:** ULL / AKS (Bob The Builder playbook)
- **Treasury / exchange:** Lord Vader agent persona
- **Evidence / compliance:** Inspector Gadget / The Scribe
