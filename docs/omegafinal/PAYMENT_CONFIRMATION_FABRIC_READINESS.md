# Payment Confirmation Fabric — Estate Readiness Matrix

## Omega777 service ownership and cutover

In the default namespace, `payment-confirmation-fabric` serves the .NET evidence and finality-vector API. The Python ledger and reconciliation routes use `payment-confirmation-ledger-bridge`. ARENA addresses the bridge. ULL and KoreOracle retain the finality service address. Each Service has its own workload selector.

Before a production cutover, capture the current Service selectors, EndpointSlices, pod image IDs, SQL-store configuration and caller routes. If the stable endpoint currently serves Python, establish the bridge under its new name and coordinate the watcher handoff to prevent overlapping event publication. Verify the bridge's authenticated ledger reads and ARENA routes, and verify the .NET API's evidence store and finality-vector behaviour using the same known reference. Confirm both implementations see the expected evidence before moving any caller. Hold the cutover if stores or results differ. Preserve the prior digest, selectors and caller configuration for rollback. No production cutover receipt is recorded here.

## Ledger Evidence Recovery Candidate - 2026-10-12

Production ledger lookups now read persisted `ledger.LedgerEvents` through the
read-only SQL collector connection, rather than relying on a process-local
index after restart. Recovery requires `PCF_STATE_TENANT_ID` and verifies the
expected SQL database. Subject and event-ID lookups bind tenant and lookup
values as parameters. Recovered events retain their persisted identifiers,
authority metadata and payload-hash references; recovery does not ingest,
rewrite or re-emit them.

The reader rejects duplicate IDs, cross-tenant rows, malformed required
metadata, invalid authority/evidence types and inexact floats. SQL Decimal
values are represented as exact strings; SQL date/datetime values use their
provided ISO representation without inventing a time zone. This is structural
validation, not independent verification of a bank signature or original raw
payload. Legacy rows without the configured tenant are not silently reassigned.
Ingest rejects missing or mismatched tenant scope before writing.

When SQL reports an event-ID duplicate, ingestion reads the persisted event and
checks payload hash, source/authority metadata, subject identifiers and exact
financial values before accepting the replay. Missing persisted records or
conflicting evidence fail closed. Accepted duplicates return the original
persisted event, preserving its audit identifier and timestamps; new delivery
audit IDs and default receipt timestamps do not rewrite historical evidence.
SQL Decimal scale differences compare numerically without rounding, and the
original persisted representation remains unchanged. The process-cache path
also rejects conflicting duplicates.

Persistence failures at the ingestion boundary publish a correlated
`PCF_LEDGER_INGEST_FAILED` infrastructure error and return a sanitized HTTP 503
requiring reconciliation, not an automatic retry. Candidate validation for this
continuation: 259 PCF tests passed and eight SQL fixtures skipped because no
disposable database was configured. The cancelled sandbox launch was not
retried. Those skips are not live-database verification.

Startup/readiness require configured durable read-through, and the existing
read-schema probe includes the persisted ledger columns. SQL read failure
reports a sanitized correlated error and never substitutes cached evidence.
Health event counts explicitly describe the process cache, not database totals.
The readonly principal needs reviewed SELECT access to the ledger table;
production read grants, schema compatibility and rollout remain unverified.
No live migration, deployment or authority flip was performed.

## Assurance Case Persistence Candidate - 2026-10-12

The SQL operational-state implementation now supports assurance-case restart
recovery, atomic state/history updates, optimistic version conflicts and
idempotent concurrent case opening. Transitions and escalations are persisted
before the returned object changes. A losing opener recovers the committed
original identifier; it does not retry an ambiguous database failure or change
protected-entity attribution. Reads verify same-version history payloads and
SHA-256 integrity and report failures with correlation IDs.

PCF requires `PCF_STATE_SQL_WRITER_CONNECTION_STRING`, `PCF_STATE_TENANT_ID`
and expected database `PCF_STATE_SQL_DATABASE=KoreNetProd`. The dedicated state
writer is distinct from the ledger writer and read-only collector. Startup
and `durableOperationalStateReady` verify database identity and both state
tables. Production store configuration rejects the in-memory test mode.
The schema candidate is `pcf/migrations/20261012_operational_state_v1.sql`.
It was applied only in a disposable loopback SQL Server for testing, not in
production. Writer grants, Key Vault secret hydration and historical state
import remain rollout prerequisites.

Local SQL tests cover restart recovery, versioned history, tenant isolation,
idempotent operation replay and simultaneous opens. This verifies the assurance
case component, not every bank-operations case register or the entire platform.
Authority migration flags remain unchanged; no live cutover or certification
is implied by source completion or local tests.

## Durable Storage Enforcement Candidate - 2026-10-12

The executor deployment candidates now require Azure SQL persistence through
an independent Workload Identity/CSI secret binding and expected database
`KoreNetProd`. PostgreSQL source credentials are optional and are not a
persistence fallback. This configuration has not been applied to production.

PCF startup rejects a memory-only ledger or missing SQL evidence configuration,
reports a sanitized correlated infrastructure error and does not start the
watcher. `/readyz` now includes `storageDeclarationsAligned` and a storage
blocker report from the authority registry. Unknown, empty or duplicate domain
declarations and outstanding migrations prevent readiness. Declaration
alignment explicitly reports `runtimeVerified=false`; database connectivity
and schema readability remain separate checks.

The recorded `TRANSACTION_TWIN`, `CASE_STATE` and `KSSCP_REGISTRY` migration
gaps remain unresolved; their authority records were not rewritten. Explicit
immutable-blob, append-only-audit and Service Bus targets remain exceptions to
Azure SQL, not evidence that those target migrations have completed. Twin
projections currently rebuild from collected SQL evidence; mutable case
registers still require schema-backed persistence. This candidate does not
certify all modules, execute migrations or authorize a live cutover.

Candidate validation: 188 PCF service tests and 45 executor SQL
deployment/persistence tests passed; executor typecheck passed. The existing
FastAPI startup-handler deprecation warnings remain. Live identity access,
secret hydration, database privileges, durable recovery and rollout still
require independent verification through their approved operational paths.

## Master Audit Continuation - 2026-10-11

**Release verdict: BLOCKED.** OMEGA_FULL discovery and the canonical release
assessment were executed; complete global coverage and product acceptance have
not been established. OMEGAFINAL, OMEGAPRIME and sovereign-global readiness are
not certified by replica availability, test passes or configured authority labels.

### Fresh Discovery Evidence

- Correlation: `7c271f18-6cd0-4ebc-882b-b6cfad71a748`.
- Five read-only inventory passes covered 61 configured Kubernetes contexts.
	Each pass observed 59 contexts; the assessor verified 295 hashed snapshots.
	An independent recount verified these totals and matching report lineage.
- `akskoreneet-eastus` and `akskorenet-sa` remained `UNKNOWN` in all passes.
	The collector records `RuntimeError`; the cause is not established by that
	classification alone. These contexts were retained in the coverage requirement.
- The assessor returned `BLOCKED`, `executionAuthorized: false`. It found
	replica/rollout/container and image-pull failures and lacked a supplied release
	plan and acceptance evidence. Finding records must not be described as unique
	incident counts or as proof that no evidence exists outside this collection.

Source: [inventory summary](../../artifacts/omegafinal/audit-20261011-bridge-arena-ledger/summary.json)
and [canonical assessment](../../artifacts/omegafinal/audit-20261011-bridge-arena-ledger/assessment.json).
Scope is configured contexts, not independently proven coverage of every Azure
tenant, subscription, institution or external bank system.

### Primary Runtime Observations

Final-pass `akskoreneet/default` observations show converged controller generations
and ready, updated and available replicas:

| Capability | Owning deployment | Observed image | Ready / desired |
| --- | --- | --- | --- |
| Continental Bridge | `continental-bridge` | `continental-bridge:latest` | 2 / 2 |
| Arena | `arena` | `arena:1.0.1` | 2 / 2 |
| Ledger Live Bridge | `payment-confirmation-fabric` | `payment-confirmation-fabric:1.3.1` | 2 / 2 |
| Ledger truth service | `ledger-truth` | digest-pinned `korenet-ledgertruth` | 1 / 1 |

PCF generation 26 uses `/readyz`, `pcf-sa`, MSSQL, ledger-writer, source-registry
and JWT configuration references. This supersedes the October 5 PostgreSQL
deployment baseline. Secret values and database grants were not inspected.
Mutable deployment image tags still require immutable release/provenance binding.
Ready replicas do not prove authenticated product workflows, bank authority,
event delivery, reconciliation, financial finality or rollback.

Source: [final primary-cluster snapshot](../../artifacts/omegafinal/audit-20261011-bridge-arena-ledger/pass-05/cluster-010.json).

### Verified Candidate Repairs

- PCF readiness now executes zero-row reads of the collector's required MSSQL
	tables and columns, in addition to `SELECT 1`. Missing schemas or read grants
	fail `evidenceSchemaReadable`; connection cleanup failures also remain
	not-ready. Errors remain sanitized and correlated. This
	does not validate writer permissions, migrations or real transaction data.
- The ledger-live desired-state readiness contract includes that new check.
- Arena HTTP tests now supply the required caller correlation. A separate test
	verifies missing correlation returns 422 before audit/action side effects.
	Production correlation, RBAC and approval controls were not weakened.
- Data-authority tests reflect the checked-in SQL cutover declaration while
	preserving `NO_GO` for remaining migrations and absent reconciliation proof.
- Australia East's ledger-truth ReplicaSet explicitly refused pod creation
	because `default/ledger-truth` ServiceAccount was missing. The owning Helm
	chart declared creation but had no template. A candidate template now renders
	the configured name and automount setting, with no Role or RoleBinding.
- Helm lint exposed a malformed HTTP/gRPC ingress separator. The candidate
	preserves the document boundary, and render tests require two valid ingresses.
	Other regional ledger-truth failures remain separate findings; their causes
	were not inferred from this one confirmed case.

Validation: 203 PCF/bridge tests passed, 33 Arena tests passed, 54 isolated audit
toolchain tests passed, five manifest regression tests passed, and the ledger-truth
chart passed Helm lint. PCF emitted two existing FastAPI deprecation warnings.
No production rollout was performed by this continuation; the tested source
changes are not claimed to be present in the observed images.

### Delivery and Remaining Gates

Teams accepted the HIGH audit notification with this correlation at
`2026-10-11T18:52:45.464Z`. The EventBus publish call was cancelled; its outcome
remains unconfirmed. It was not blindly retried, and no delivery receipt is claimed.

Production release requires approved context access for unobserved targets,
an exact-scope release/rollback plan, immutable candidate provenance and security
evidence, source-attested end-to-end confirmation/reconciliation evidence, and
governed execution with operator confirmation, signed approval and passing
PNR/kill-switch checks. Applying the ServiceAccount and chart repairs is a
production change, not a local test. No payment or ledger-state mutation occurred.

The inspected live runbook catalog includes `RB-ESTATE-DEPLOY-WAVE-001`, which
skips units already live, and a fixed-scope KorePulse Helm rollout. Neither was
shown to authorize the existing regional ledger-truth deployment repair. A
matching owner-approved registered path is required before applying this chart;
no unrelated runbook was used as a substitute and no confirmation was invented.

### Regional Remediation Preflight

On the subsequent remediation request, the Australia East ReplicaSet still
reported `serviceaccount "ledger-truth" not found`. Server-side dry-run accepted
a ServiceAccount named `default/ledger-truth` in `akskoreneet-australiaeast`, with
the existing chart's automount setting and labels. The tool returned
`serviceaccount/ledger-truth created (dry run)`; this is validation only, not
resource creation, recovery or release authorization.

The existing `RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1` handler is fixed to named
South Africa workloads and requires an already existing ServiceAccount; it
explicitly excludes resource creation. It cannot execute this repair.

Proposed scope for owner review: prepare a governed, fixed-target operation to
create only that Australia East ServiceAccount, refuse any pre-existing resource
or deployment drift, and inspect resulting controller/pod health. Do not change
RBAC, credentials, images, deployment configuration, replicas, payment rails or
financial state. If additional prerequisites fail, report them without widening
the operation. A newly created account must not be deleted as automatic rollback
while pods use it; any deletion requires separately reviewed recovery intent.

The owner was unavailable when asked to approve the new executor capability.
No explicit scope approval or execution confirmation was received, so no handler,
registration, live ServiceAccount or RBAC grant was added. The chart candidate and
successful server dry-run are ready for review; live remediation remains pending
an approved execution path and its confirmation/signature/preflight gates.

### Approved Runbook Preparation

The owner subsequently approved preparation of the fixed-scope remediation.
[Contract](../../config/runbooks/RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001.yaml):
`RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001`.

The [handler](../../Tools/runbook-executor/src/ledgerTruthServiceAccountRunbook.ts)
is registered and dispatched in executor source, and the contract is included
in the executor Docker payload. It targets only Australia East's
`default/ledger-truth` ServiceAccount, binds the deployment UID and full spec
hash, refuses an existing account or drift, and defaults to server-side dry-run.
Live creation is atomic and does not overwrite an identity. Verification checks
unchanged deployment state, controller convergence, owned Ready pods and the
created account's UID. Failed or ambiguous creation is never blindly retried;
the account is retained for operator review rather than automatically deleted.
No Role, RoleBinding, credential, image or deployment mutation is implemented.

Validation: all 13 focused handler tests pass; executor TypeScript compilation
with `--noEmit` passes; the YAML contract parses and its scope, approval and
recovery assertions pass. Tests include post-dry-run drift, API/admission denial,
unhealthy or unrelated pods, identity replacement, extra-scope rejection and
source registration/package wiring.

This completes approved preparation only. The running executor has not been
shown to contain this handler. A reviewed executor image must be built and
promoted through its existing governed release path before live use. Fresh
deployment UID/spec evidence, a trusted signed approval envelope, exact operator
confirmation and passing PNR/kill-switch checks remain required. The repair's
confirmation phrase is
`CONFIRM RUNBOOK EXECUTION: RB-AUSTRALIAEAST-LEDGER-TRUTH-SERVICEACCOUNT-001`.
It is not a confirmation for promoting the executor itself. No live repair was
executed during preparation.

### Executor Candidate Packaging Check

The existing `Scripts/deploy/stage_runbook_executor_context.py` staged the
Dockerfile-declared local inputs into a unique temporary directory. Validation
reported `missing_copy_sources=0`. The tested ServiceAccount handler and approved
contract matched the staged files by SHA256:

- Handler: `dabc485899cd17245c598d3e918f80baa63e56c88329eeedf2c1b51711f73674`.
- Contract: `68892cd36fbede18f11dcbeb6da5b40db2225291daa78464e913bb0ed285455a`.

The context validator now reuses the existing staging COPY parser to check every
source in plain multi-source and JSON-array COPY instructions. Previously it
checked only the first plain source and skipped JSON-array sources. Nine staging
and validator tests pass, including rejection of a missing secondary input.
The current fixed-scope handler rerun passes all 13 tests.

This validates local packaging only, not container compilation, provenance,
security scanning or image publication. The staged context includes the current
Dockerfile-declared worktree, which also contains concurrent executor changes;
its existence does not authorize promoting those changes. No remote build,
workflow dispatch, image publication or production promotion was performed in
this packaging continuation. Review the complete candidate source selection
before publishing it, then retain the existing executor promotion and repair
confirmation gates.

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
