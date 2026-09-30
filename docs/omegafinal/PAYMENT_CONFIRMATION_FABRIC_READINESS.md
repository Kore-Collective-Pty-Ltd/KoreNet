# Payment Confirmation Fabric — Estate Readiness Matrix

Date: 2026-09-30 · Spec: OMEGAFINAL Master Sovereign E2E Payment Confirmation Fabric (87 sections)

Verdicts: **DEPLOYED** (running in cluster) · **EXISTS** (built, not deployed) · **PARTIAL** (subset) · **MISSING**

## Core services

| Spec | Deliverable | Estate status | Component |
|---|---|---|---|
| §38 IncomingConfirmationService | inbound evidence: verify→normalize→correlate→persist | **DEPLOYED** | `services/inward-confirmation-ingestor` (2/2, camt.052 route, inward-confirmations.korenet.cloud) |
| §39 PaymentConfirmationService | dimensioned confirmation state | **EXISTS (this change)** | `services/payment-confirmation-fabric` — dimensioned engine + API, pending deployment |
| §39/65 PaymentReconciliationEngine | unify source/ledger/nostro/destination recon | **PARTIAL** | `payment-confirmation-reconciler` (deployed, ACK-window honest reconciliation) + `korerecon` |
| §20 SourceDebitProofService | authoritative source-debit evidence | **PARTIAL** | PCF source dimension: CONFIRMED only on statement debit / bank-side posting — nothing fabricates |
| §32 DestinationCreditProofService | destination credit evidence | **PARTIAL** | PCF destination+beneficiary dims via `inward_confirmations`/`statement_entries` |
| §21-27 Nostro reconciliation suite | expectation engine + match + breaks | **BUILT** | `pcf/nostro.py` — ExpectedMovement derivation (§23), deterministic UETR-first matching w/ amount/currency/value-date breaks + 0.5% fee-variance (§25/27); `/nostro/expectations` fleet view + `/payments/{id}/nostro-expectation`; `krpt.nostro.*` events on `nostro.events`. Live: 228 expectations, 0 observed entries |
| §22 NostroAccountRegistry | nostro accounts registry | **EXISTS (empty)** | `payment-confirmation-fabric.v1.yaml` — binds when feeds arrive |
| §36 LedgerTruthEngine | ledger authority classification | **EXISTS** | `ledgerTruth` in fabric config — classifies all four estate ledgers |
| §37 PaymentEvidenceSourceRegistry | evidence source registry | **EXISTS** | `evidenceSources` in fabric config — 10 real sources mapped |
| §15 CoreLedgerConnector | bank core-ledger reads | **MISSING** — no bank grants read access yet |
| §16 BankPostingAdapter | normalized bank postings | **PARTIAL** — `inward-confirmation-ingestor` normalizes inbound messages |

## Nodes / agents / workloads

| Spec | Estate status | Reality |
|---|---|---|
| §4 Supernodes | **DEPLOYED** | Benjii Prime control plane (master orchestrator, governed) |
| §5 Bank nodes | **PARTIAL** | ČSOB SK has bank node + 3 agents; Standard Bank / JPMorgan / Investec / Barclays / ABN AMRO have **instructions recorded but no node/agent/watcher** |
| §6 Edge nodes | **PARTIAL** | `csob-sk-edge-agent` only; `fnb-edge` deployment exists but 0/2 degraded |
| §7-8 Bank/edge agents | **PARTIAL** | csob-sk-{bank,edge,rail}, chain-index, settlement-reconciliation agents deployed; 5+ banks uncovered |
| §9-10 Bank/edge workloads | **PARTIAL** | railsync schema supports (bank_ledger_sync, bank_shadow_ledger, bank_agent_node, bank_node_readiness); per-bank workloads not yet instantiated |

## Messaging / ISO / statements

| Spec | Estate status |
|---|---|
| §13 Service Bus topics (7) | **PARTIAL** — Service Bus in use; topic set not yet provisioned per spec |
| §14 ISO pipelines | **PARTIAL** — pacs/camt handling in ingestor; edge↔bank pipelines per-bank missing |
| §57 SWIFT/gpi/UETR | **EXISTS** — UETRs bound on all canonical payments |
| §59 webhook validation | **DEPLOYED** — ingestor signature/cert handling |
| §60 statement ingestion (camt.052/053/054, MT940/942/949/950) | **PARTIAL** — `settlement.inward_statements` schema ready; **no live bank statement feed yet** |

## Data plane (all DEPLOYED — schema exists, awaiting bank-side data)

`settlement.bank_ack` · `settlement.inward_confirmations` · `settlement.inward_statements`/`entries` · `settlement.settlement_confirmation` · `railsync.canonical_payment` (uetr, rail_sync_state, nostro_posted, reconciliation_status) · `railsync.reconciliation_break` · `railsync.reversal` · `railsync.bank_shadow_ledger` · `railsync.bank_ledger_sync` · `railsync.bank_vault_binding`

## Live verification — 2026-09-30

| Payment | Dimensioned state (fabric engine) |
|---|---|
| CSRB-ALLOC-193 (R1.1T Ibutho/Std Bank) | source=DEBIT_REQUESTED · settlement=SUBMITTED · nostro=NOT_SEEN · destination=UNKNOWN · beneficiary=UNKNOWN · recon=NOT_STARTED → **INSTRUCTION_RECORDED** |
| CSRB-ALLOC-169-USD ($250M JPM) | same — INSTRUCTION_RECORDED |
| 3 SAMOS ZAR rows | SETTLED — only payments with real external evidence in the estate |

This is exactly what the fabric exists to catch: **220 instructions recorded, zero bank-side evidence so far.**

## Gap summary

1. **Bank connectivity is the real gap** — nodes/agents/watchers for Standard Bank, JPMorgan, Investec, Barclays, ABN AMRO. Until a bank exposes a statement/ack/API feed, its payments can never reach past INSTRUCTION_RECORDED — by design.
2. **PCF service**: built + tested (7/7), needs deployment via governed rollout (executor rollout is held per AGENTS.local).
3. ~~Nostro expectation engine~~ **done 1.0.7** — engine + endpoints + overdue flagging live; awaiting first statement feed to produce observed/matched states.
4. Statement feeds: tables ready; zero banks streaming yet.
