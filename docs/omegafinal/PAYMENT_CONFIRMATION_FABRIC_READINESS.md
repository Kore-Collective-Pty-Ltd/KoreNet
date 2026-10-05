# Payment Confirmation Fabric — Estate Readiness Matrix

## Candidate Build Evidence - 2026-10-05

Authenticated ACR candidate builds now succeed without the local Docker engine.
This supersedes the local-builder blocker below, not the production-readiness
verdict or the remaining database, source-provenance and execution prerequisites.

| Candidate | ACR run | Immutable digest |
| --- | --- | --- |
| Universal onboarding SQL startup repair | `df835` | `sha256:a9334cfed1e22392b9a2e60abbea69b28d36582fd139366568514a263e77f60e` |
| Go-live Kubernetes deployment reads | `df839` | `sha256:5b5b955352e5e62373be0c467515be6bcce31d9b06bfcb18fab8d8e785d9fe85` |
| PCF complete MSSQL runtime and readiness | `df83c` | `sha256:20fe9979fceb7ecc2c136996522d918d82fae36aab51fa90fb67ccda4c9d222c` |

ACR smoke run `df83d` passed for all three immutable images. It verified the
onboarding runtime and assembly, go-live source selection, and complete PCF
application imports as UID 1000 on a read-only filesystem, including ODBC Driver
18, JWT crypto, YAML and Azure Identity. PCF correctly returned not-ready without
production prerequisites. No production credentials or financial operations were
used in these smoke tests.

The [PCF manifest](../../services/payment-confirmation-fabric/k8s.yaml) and
[onboarding manifest](../../deploy/k8s/universal-onboarding/deployment.yaml)
pin the tested candidate digests. A checked-in pin is not a completed rollout.
Production execution and verification remain pending the registered executor,
exact operator confirmation, signed approval and passing PNR checks.

## Continuation Verification - 2026-10-05

**Production release verdict: NOT READY.** This section supersedes the historical
snapshot below only for the explicitly inspected components. It is not a global
bank-connectivity or three-product production certification.

### Candidate Validation

- Continental Bridge and PCF suites passed together after the final additions:
	201 tests; only two FastAPI lifecycle deprecation warnings.
- The latest focused readiness/error-routing run passed all eight selected tests.
- `/health` remains liveness. `/readyz` requires configured and reachable MSSQL,
	an MSSQL ledger writer, registered evidence sources, verified ingest JWT
	configuration, and configured Service Bus transport. The deployment readiness
	probe now uses `/readyz`; the liveness probe remains `/health`.
- Missing dependencies, unknown persistence labels and a legacy PostgreSQL
	provider fail closed. A failed SQL probe emits one sanitized, correlated
	infrastructure error. Broker delivery failure is explicitly logged.
- These checks establish configuration and read connectivity, not bank-channel
	authenticity, SQL migration parity, writer permissions, durable replay, actual
	event delivery or end-to-end finality. Those remain separate release gates.

Source: [PCF API](../../services/payment-confirmation-fabric/pcf/app.py),
[error routing](../../services/payment-confirmation-fabric/pcf/events.py),
[tests](../../services/payment-confirmation-fabric/tests/test_ledger_live.py),
[deployment manifest](../../services/payment-confirmation-fabric/k8s.yaml).

### Measured Live Baseline

- `default/payment-confirmation-fabric`: observed generation 14, two desired,
	updated, ready and available replicas. Serving image:
	`korenetsacr.azurecr.io/payment-confirmation-fabric:77.7.7-lick@sha256:7638a60e1b5f2334c7164f0399f24e0782ffd83f559236b44734b4fdea1936ff`.
- The inspected live deployment still references PostgreSQL connection keys and
	uses `/health` for readiness. It has not been shown to run the MSSQL candidate.
- Read-only secret metadata confirms SQL and Service Bus key names exist in
	`default/korenet-secrets`. No secret values were retrieved; database target,
	authentication and least-privilege permissions remain unverified.
- PNR preflight reported `READY`, armed, kill-switch clear, correlation ID
	`953f057e-3609-42fe-99ab-698b38317bb5`. This is preflight evidence only, not
	production approval or product readiness.
- The checked-in source registry contains `sources: []`. No approved source was
	added or authority widened. This does not establish whether approved channels
	exist elsewhere or whether a runtime-specific registry is mounted.

### Release Blockers

1. Build and publish an immutable candidate image. The local Docker build failed
	connecting to the Linux engine's `_ping` endpoint and ended with a
	SIGTERM/SIGINT shutdown message. No candidate image was produced by that run;
	a functioning local engine or approved existing CI build path is required.
2. Prove MSSQL schema/data parity and least-privilege read/write identities;
	 provide the dedicated evidence-writer and verified ingest-key configuration.
3. Bind an owner-approved evidence-source registry with attested provenance.
4. Verify durable ledger replay, broker event flow, confirmation integration and
	 actual live reconciliation without representing test data as real settlement.
5. Verify Arena's serving implementation and Continental Bridge live routing.
	 The inspected local `services/arena/arena` directory contains authentication
	 and security modules only; its tests directory is empty. Shared or external
	 runtime ownership has not been established by this inspection.
6. Prepare a registered, candidate-bound rollout/rollback proposal and obtain
	 exact operator confirmation plus a fresh signed approval envelope. The local
	 dormant deploy-wave specification binds a different immutable PCF image; it
	 is not authorization to promote this candidate.

Source: live Kubernetes deployment/secret-metadata inspection and read-only
runbook/PNR tools; [source registry](../../config/omegafinal/ledger-live-sources.v1.yaml);
[dormant wave specification](../../config/runbooks/RB-ESTATE-DEPLOY-WAVE-001.yaml).

OMEGAFINAL: FAIL (completion gates unmet). OMEGAFULL: FAIL (coverage incomplete).
Master Quantum Sovereign Global Audit: NOT COMPLETED. Production Ready: NO.

## Historical Snapshot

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
