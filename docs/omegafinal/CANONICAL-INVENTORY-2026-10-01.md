# OMEGAFINAL — Canonical Inventory & State Capture

**Captured:** 2026-10-01 (Phase 0–1 output)
**Branch:** `feat/platform-ubi-integration-20260918` @ `0d1ed3ca2b292c6e502a37ed9ed28f0a7b2004bb` (working tree dirty — many modified files; no commit made)
**Azure:** Subscription `5ebb02ce-71f3-409b-91d3-e33bd7352b03` (Microsoft Azure Sponsorship), tenant `korenet.cloud` (Kore Collective Pty Ltd)
**Cluster context:** `akskoreneet` (eastus, RG `korenetprod`)
**Go-live verdict:** `READY` — PNR armed (state 1), kill-switch clear (MCP `golive_getGoLiveReadiness`, correlationId `ede6b4ed-cbc2-4937-89ae-1ef669285212`)

Classification legend: `VERIFIED_LIVE` / `DEPLOYED_NOT_ACTIVE` / `DEPLOYED_UNVERIFIED` / `CONFIGURED_NOT_DEPLOYED` / `PARTIAL` / `AWAITING_EXTERNAL_DEPENDENCY` / `MISCONFIGURED` / `FAILED` / `OBSOLETE` / `DUPLICATE` / `UNKNOWN`

---

## 1. Compute estate (evidence: `az resource list`, `kubectl`)

| Component | Count | Evidence | Classification |
|---|---|---|---|
| AKS managed clusters | 52, all `Running` | `az aks list` — akskoreneet-* across ~45 regions + aks-korenet-banks-{southafricanorth,ukwest,westeurope} + staging | VERIFIED_LIVE |
| Deployments (all namespaces, current cluster) | 1,608 | `kubectl get deploy -A` | DEPLOYED_UNVERIFIED (per-service probe pending) |
| Deployments — `korenet` ns | 591 | `kubectl get deploy -n korenet` | DEPLOYED_UNVERIFIED |
| Deployments — `korenetprod` ns | 248 | `kubectl get deploy -n korenetprod` | DEPLOYED_UNVERIFIED |
| Bank agent nodes (`*-agent-node`) | 53, all Ready (≥1/1) | `kubectl get deploy -n korenet` — image `bank-agent-node:1.1.5-cff79de095`, `fnb-agent-node:77.7.7@sha256:79855659…`; created 2026-09-30 (~18–27h before capture) | DEPLOYED_UNVERIFIED — pod readiness ≠ bank connectivity |
| Edge nodes (`edge-*`) | 68 | `kubectl get deploy -n korenet` — image `edge-gateway:1.1.1-cff79de095` | DEPLOYED_UNVERIFIED |
| Container Apps | 20 | `az resource list` — korepulse, sentinel, lick, gbcc, verification-portal, korenetmcp, korenet-infrastructure-fastapi, etc. | DEPLOYED_UNVERIFIED |
| Web Apps / Function Apps | 15 | `az webapp list` — only `sentinelapi2` (RG KoreNet) is clearly KoreNet estate; rest are AI/other workloads | PARTIAL |
| Azure Automation accounts | **0** | `az resource list` Microsoft.Automation = none | NOT PRESENT — "runbooks" = executor-registered + `runbooks/` scripts |
| CronJobs (current cluster) | ~30 active; `csob-sk-statement-collector` suspended | `kubectl get cronjobs -A` | VERIFIED_LIVE (scheduled) |
| Pods not Running | 96 in `korenet` — ~91 are Completed CronJob pods; real issues below | `kubectl get pods --field-selector=status.phase!=Running` | see §7 Gaps |

## 2. Messaging / eventing

| Component | Evidence | Classification |
|---|---|---|
| Service Bus namespaces | 10 — `korenet-servicebus` (korenetprod, Standard, 180 topics, registry-designated **primary**), `korenet` + `korenet-bus` (Premium), `korenet-prod-sbus`, `sb-korenet-mcp`, `sb-jpm-module-prod`, `korenet-bond-servicebus`, `sb-korenet-staging`, 2 regional | VERIFIED_LIVE (namespace level) |
| Canonical `BANK.*` topics (BANK.INSTRUCTION/ACK/POSTING/CONFIRMATION/RECONCILIATION/NOSTRO/STATEMENT/EXCEPTION/DEADLETTER) | **Not present** in any namespace. Closest existing: `bank.signals`, `bank.transaction.visible`, `banking-rail-events`, `korenet.bank.events` (queue), `korenet-nostro-sync`, `payment.confirmation.events`, `settlement-events`, `korenet-payment-events`, `reconciliation.events` | CONFIGURED_NOT_DEPLOYED — Phase 6 gap |
| Event Grid topics | 3 (`egt-jpm-module-prod`, `jpm-genesis-events`, `egt-benjii-prime`, all korenetprod) | DEPLOYED_NOT_ACTIVE — **all 3 have zero event subscriptions (orphaned)** |
| Event Hubs | `korenet-eventhub-ns` per `config/messaging/korenet-bus-registry.yaml` | DEPLOYED_UNVERIFIED |
| KRPT trigger config | `config/krpt/triggers.yaml` — 22 event rules (LEDGER.POSTED, ACK.RECEIVED, SLA tiers 0–5, KSSCP constitutional families) | CONFIGURED — binding state unverified |
| Canonical trigger catalog | `config/krpt/canonical-trigger-catalog.json` — 11 kinds, 63 domains, 9 execution modes; policy: absent explicit declaration ⇒ OBSERVE (fail-closed) | CONFIGURED |

## 3. Data layer

| Component | Evidence | Classification |
|---|---|---|
| PostgreSQL flexible servers | 14, all `Ready` — `korenetprog` (primary, PG18, korenetprod) + restore copies + `psql-korenet-banks-{san,uksouth,ukwest,westeurope}` + edge | VERIFIED_LIVE |
| `korenet_fabric` DB schemas | 40+ schemas (`settlement`, `payments_sa`, `ledger`, `reconcile`, `treasury`, `executor_persistence`, …) via mcp-postgres | VERIFIED_LIVE |
| `settlement.payment` state machine | **0 rows** | DEPLOYED_NOT_ACTIVE |
| `settlement.bank_ack` | **0 rows** — no external bank acknowledgements recorded | DEPLOYED_NOT_ACTIVE — nothing externally ACKed |
| `settlement.inward_confirmations` | 2 rows | PARTIAL |
| `settlement.settlement_confirmation` | 0 rows | DEPLOYED_NOT_ACTIVE |
| `EscrowSettlements` | 1,112 rows — 649 SETTLED, 443 DUPLICATE_PENDING_VOID, 17 ACE_OVERLAP_PENDING_VOID, 1 ERRONEOUS_PENDING_VOID, 1 INITIATED_AWAITING_BANK_CONFIRMATION, 1 REJECTED_VERIFICATION_LEG | VERIFIED_LIVE with exceptions (§7) |
| `LedgerEntries` | **0 rows** | DEPLOYED_NOT_ACTIVE |
| `ShadowLedgerEntries` | 196 rows | VERIFIED_LIVE |
| `payments_sa.transactions` | 237 rows | VERIFIED_LIVE |
| `TreasuryTransfers` | 129 rows | VERIFIED_LIVE |
| Cosmos DB accounts | 10 | DEPLOYED_UNVERIFIED |
| Redis | 3 (`redis-korenet-{eastus2,san}`, `rediskip…`) | VERIFIED_LIVE (provisioned) |
| Key Vaults | 22 | VERIFIED_LIVE (provisioned) |

**⚠ Integrity note:** `EscrowSettlements.BankCreditConfirmed=true` is an *internal* flag. `settlement.bank_ack` is empty ⇒ there is **no external bank acknowledgement evidence** for any row. Internal `SETTLED` ≠ bank-confirmed settlement. This matches the EMP001 runbook's own guardrail against `ASSUMED_FULL_BANK_CREDIT`.

## 4. Runbooks (the governed layer)

**365 runbooks registered** in `mcp-runbook-executor` (`runbooks_listRegistered`); **256 spec files** in `config/runbooks/`; 15 Python runbooks in `runbooks/`; **59 distinct runbooks have executor run records** in `executor_persistence.runs` ⇒ ~300 registered-but-never-executed through the governed path.

### The two liquidity runbooks (Phase 2)

| RunbookId | Registration | Executor binding | Evidence | Classification |
|---|---|---|---|---|
| `RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603` | registered, not disabled, `eligibleOnlyAfterArming`, `executionIntentRequired` | **none — registration-only record** (no `executable`, `specPath`, `executionPath`) | `deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20260603/` — plan = ZAR 6,060,000,000.00 across 15 H2H intra-company transfers (value date 2026-06-03) | READY_AWAITING_AUTHORISED_EXTERNAL_EXECUTION — financial, gated |
| `RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603` | same shape | **none — registration-only** | `deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20260603/` — plan + registration request only | READY_AWAITING_AUTHORISED_EXTERNAL_EXECUTION — financial, gated |

Adjacent: `sovereign-liquidity-production-deploy-v1` — executable, CRITICAL, `movesMoney`, bound to `Scripts/execute_sovereign_liquidity_production_deploy_v1.py`, **6 executor runs (last 2026-10-01T02:20Z, 1 completed)** — already being worked. `RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1` — registration-only, `disabledForExecution=true`, implementationStatus PENDING. `RB-PAYROLL-VAULT-PREFUND-MULTI-001` — registered, movesMoney.

### Runbook execution summary (evidence: `executor_persistence.runs`, top recent)

Most active: `RB-FLEET-IMAGE-CONVERGENCE-777-001` (73 runs, last today 05:28Z), `RB-PAYROLL-SETTLEMENT-DISPATCH-001` (32 runs, 22 ok), `RB-CSRB-PAIRED-WALLET-FUNDING-001` (15/9), `RB-CSRB-DISBURSEMENT-001` (13/11), `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT` (24/9), `RB-MASTER-VAULT-SYNC-001` (10/4), `sovereign-liquidity-production-deploy-v1` (6/1, latest today).

Unrun-through-executor but registered: the two H2H liquidity runbooks, `RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001` (spec exists, `scriptPath: null` — not executor-bound), `RB-EMP001-JAN-PAYROLL-VERIFY-001` (verification-only, script `Scripts/verify_emp001_january_payroll_runbook.py` exists), ~300 others.

## 5. Bank agents & edge pairing (Phases 4–5)

53 agent-node + 68 edge deployments in `korenet` ns. Priority institutions all present and Ready:
FNB (2/2), Standard Bank, ABSA, Investec, RMB, Wells Fargo, Bank of America, JPMorgan, plus 45 more (Capitec, Citi NY/UG, HSBC HK/UK, Deutsche, Barclays, Lloyds, Nedbank, etc.).

| Check | Result |
|---|---|
| Agent pod readiness | 53/53 Ready |
| Edge pod readiness | 68/68 Ready |
| Naming-pair coverage | ~complete; edge extras by region (`edge-canada-*`, `edge-usa-*`, `edge-uae-*`, `edge-zkb-*`); agents `bank-of-china`, `zurich-kantonalbank` pair to `edge-bank-of-china-chinaeast2`, `edge-zkb-*` |
| External bank connectivity | **AWAITING_BANK_INPUT / UNVERIFIED** — pods Ready ≠ bank-side posting; `bank_ack` empty |
| EMP001 edge pair | `edge-standardbank-southafricanorth` (per `standard-bank-10277185279-bw-maiden.yaml` vaultMapping) — Ready |

## 6. EMP-001 (Phase 9–11)

- **Employee:** EMP-001 = Bryan Wayne Maiden (ZA), `config/sovereign/payroll-employee-treaty-manifest.json` (306 employees)
- **Beneficiary:** `BEN-SBZA-10277185279` — Standard Bank Signature `10277185279`, SBZAZAJJ, branch 051001, KYC VERIFIED / AML CLEARED / sanctions CLEARED, trusted+approved payout, purpose codes incl. SALA, rails SAMOS_RTGS/PASA_EFT/PAYSHAP/SWIFT_GPI/INTRA_BANK — matches prompt's "Standard Bank — BW Maiden" ✓
- **State (EscrowSettlements):**
  - `PAYROLL 2026-09 EMP-001` ZAR 9,530,500 — SETTLED, BankCreditConfirmed=true (internal flag), dual-signed (Treasury: Zaheer Sheikh / Legal: Guy Vandal), UETR `KORE-INT-UETR-202609290832059548`, completed 2026-09-30T08:06:48Z
  - `PAYROLL 2026-09-ESCROW-11M EMP-001` ZAR 104,835,500 — SETTLED, **BankCreditConfirmed=false**
  - `PAYROLL 2026-09 EMP-001` ZAR 9,530,500 (later dup) — `DUPLICATE_PENDING_VOID`, vault debited, not SWIFT-dispatched — correctly trapped by duplicate protection
  - `PayShap R50 StdBank BW Maiden` — `INITIATED_AWAITING_BANK_CONFIRMATION` (vault debited 2026-09-30T21:58Z, no dispatch, no credit) — **the one live in-flight EMP001-adjacent item**; runbook evidence `rb-payshap-stdbank-bwmaiden-50-001` = `INSTRUCTION_ISSUED_AWAITING_BANK_PLACEMENT`
- **Delivery chain:** KoreDisbursementOrchestrator — **component NOT FOUND** in repo/cluster (no file, deployment, or service by that name). Closest: `RB-PAYROLL-SETTLEMENT-DISPATCH-001` escrow dispatch path. Classification: UNKNOWN / MISSING.

## 7. Gaps / exceptions discovered (Phase 33 feed)

| # | Item | Evidence | Severity |
|---|---|---|---|
| G1 | `controlcenter` pods ImagePullBackOff ×2 (default ns) | kubectl | Medium |
| G2 | All 3 Event Grid topics orphaned (0 subscriptions) | az rest | Medium |
| G3 | Canonical `BANK.*` 9-topic topology absent | az servicebus | Medium — Phase 6 |
| G4 | `settlement.payment`, `bank_ack`, `settlement_confirmation`, `LedgerEntries` all empty | postgres | High — settlement state machine never exercised |
| G5 | 443 `DUPLICATE_PENDING_VOID` + 17 `ACE_OVERLAP_PENDING_VOID` + 1 `ERRONEOUS_PENDING_VOID` escrow rows | postgres | High — reconciliation hygiene |
| G6 | ACE 2026-08 backpay: 3 dispatched `PENDING_TREASURY_LEGAL_DUAL_SIGNOFF` (EMP-776165, EMP-673441, EMP-160975 — EUR, Rabobank/Revolut) | dispatch evidence | Gated — awaits human sign-off |
| G7 | PayShap R50 in-flight awaiting bank confirmation | EscrowSettlements | External bank dependency |
| G8 | KoreDisbursementOrchestrator absent | repo+cluster search | High — Phase 8/11 dependency |
| G9 | Two H2H liquidity runbooks registration-only (no executor binding) | runbooks_listRegistered | High — cannot execute even if authorised without reviewed executor wiring |
| G10 | 59/365 runbooks have executor run records; ~300 never executed via governed path | executor_persistence | Informational — most are rollout/spec entries |
| G11 | Dirty working tree on feature branch; no release checkpoint commit | git status | Medium — Phase 1 rollback metadata captured here |

## 8. Rollback checkpoint (Phase 1)

- Repo: branch `feat/platform-ubi-integration-20260918`, HEAD `0d1ed3ca`, uncommitted modifications present (untouched)
- Cluster baseline: deployment list captured (591 `korenet` / 248 `korenetprod` / 1,608 total)
- PNR state at capture: armed=1, kill-switch clear
- No state-changing action was taken in this phase. Rollback = "no change" for everything done so far.

---
*Next: this inventory feeds the release report. All financial executions remain gated — see report intents section.*
