# KoreNet settlement architecture: source-backed inventory

## Scope and authority

Baseline: `49945da42edd1cc798387a151576427cae3fa4a1`; remediation branch: `fix/settlement-lifecycle-evidence-remediation`. This records the inspected implementation, not an assertion that every service is deployed from this revision. Deployed image/source mapping and the remaining repository-wide inventory are NOT VERIFIED. No operational worker, resync or payment submission was started to obtain this inventory.

The owner's execution model is USETTL plus Universal Settlement, with both internal posting and bank posting required. An execution receipt, synchronization receipt, callback, accounting projection and customer availability indication are different records. This investigation preserves those distinctions and does not introduce another payment route.

## Actual ownership boundaries

| Component | Inspected implementation | Responsibility and boundary |
|---|---|---|
| Treasury transfer record | `KoreNet.API/Services/TreasuryTransferService.cs` | Transfer status, callback anchors, movement/DLQ records and bounded review diagnostics. Its transfer row is not every other engine's transaction row. |
| Universal Settlement delivery | `KoreNet.API/Workers/Rails/UniversalSettlementRailProvider.cs` | `ProviderKey=UNIVERSAL_SETTLEMENT`; checks the registered bank-facing node, reserves funds, persists an instruction, commits internal dispatch funding, establishes tracking and publishes delivery. |
| Internal posting | `KoreNet.API/Services/SettlementLedgerPostingService.cs` | Reservation, in-transit legs, settlement legs and rejection reversal. Existing reservation/leg keys prevent replay from simply drawing funds again. It deliberately does not create settlement legs when dispatch legs do not exist. |
| Institutional evidence ingress | `KoreNet.API/Controllers/SettlementCallbacksController.RtnEvidence.cs` | Resolves an instruction/transfer, verifies the exact buffered payload using the existing corridor verifier, validates scope, records classified evidence and invokes the matching ledger lifecycle operation. |
| Institutional verifier | `KoreNet.API/Services/Rtn/RtnCorridorSignature.cs` | Existing certificate chain, certificate identity/usage, timestamp and exact-body signature checks. Internal API authentication is separate from this institutional credential. |
| Evidence policy | `PaymentFinality.Module/Services/RtnEvidenceAuthority.cs` | Pure assessment of attestation, issuing institution, digest and explicit evidence amount/currency against the record. |
| Payment finality projection | `PaymentFinality.Module/Services/RtnFinalityProjectionService.cs` | Resolves/mints tracking, assesses credit authority and keeps posting acceptance nonterminal. No longer manufactures Nostro/accounting records: requires existing canonical flags, references, timestamps and progression before actual reconciliation. Underlying accounting producers/content remain separate audit surfaces. |
| RTN/QGM observation consumer | `PaymentFinality.Module/Workers/RtnAckProjectionConsumer.cs`, `Common.Fabric/Messaging/MessageBus.cs` | Named durable broker subscription; failures/missing records now propagate to abandonment/redelivery instead of being completed. Non-promoting observations are audited. Physical broker restart/dead-letter verification remains outstanding. |
| Payment finality state owner | `PaymentFinality.Module/Services/PaymentFinalityService.cs`, `Fabric.Data/Data/Models/PaymentFinalityEntity.cs` | Persistent payment-finality records and transitions; not the same model as the Sentinel ledger-finality transaction. |
| Sentinel ledger-finality view | `Sentinel.LedgerFinality` and the `ILedgerStateMachineService` dependency of `SettlementLedgerPostingService` | Distinct ledger-state machine. A Sentinel transaction and a payment-finality row must be correlated, not treated as the same entity. |
| Settlement reconciliation worker | `KoreNet.API/Workers/SettlementReconciliationWorker.cs` | Bounded, configurable worker. Filters settled-status candidates and reuses `IKipResyncOrchestrator.ReconcileGlMessagesAcksAsync`; its eligibility checks do not establish every other lifecycle fact. Not started here. |
| Common Fabric Universal Settlement | `Common.Fabric/Services/UniversalSettlementService.cs` | A separate service/interface with initiation, escrow release, multi-party settlement, reconciliation and ULL operations. Its name does not make it interchangeable with the API delivery provider. |
| CorePlatform Universal Settlement | `KoreNet.API/Services/CorePlatform/UniversalSettlementService.cs` | Configuration CRUD: settlement windows, counterparties, currencies, routing and capabilities. It is not a payment-execution engine. |
| ULL | `Common.Fabric/ULL/UniversalLiquidityLedgerService.cs`, `ULLStateStore.cs`, `ULLLedgerIngestion.cs` | Ledger state/ingestion, registered accounts/institutions and operations delegated through `IFabricClient`. Its ledger observations must retain source provenance. |
| Fabric backend client | `Common.Fabric/Clients/FabricGrpcClient.cs` | Despite its name, the inspected sync operation sends authenticated HTTP to the existing `ull/sync-ledger` service contract. A health/status query is not sync execution. |
| Comprehensive ledger sync | `Common.Fabric/Services/LedgerSyncOrchestrator.cs` | Six ledger steps now call the existing ULL sync operation and use its returned ledger identity/count/time. Vault-type counts are unavailable without a real adapter; fixed invented totals were removed. |
| RailSync ledger state | `RailSync.Module/Services/LedgerSyncService.cs` | Separate per-KoreID/UETR reconciliation/progression model. The inspected implementation contains static process-local dictionaries, so it is not durable simply because it reports a synced state. |
| Bank Core Gateway | `services/bank-core-gateway/gateway/app.py` | Controlled connector interface to the configured posting backend. Posting status/history/HTTP classification now retain provenance and failures. The source's store classification must not be erased by a bank-like connector name. |
| Node Desk | Runtime `node-desk` MCP module; `R45M_RECONCILIATION.md` | Member-only crossing records with separate internal ledger and member bank posting operations. Runtime records are outside this remediation worktree; their provenance envelopes are preserved in the evidence report. |

## Inspected movement flow

```text
Treasury transfer / configured UNIVERSAL_SETTLEMENT provider
  -> registered bank-facing node lookup
  -> EnsureDispatchReservationAsync
  -> payments.payment_instructions (idempotency key = TransferId)
  -> CommitDispatchFundingAsync (internal dispatch/in-transit legs)
  -> payment-finality and Sentinel ledger-finality tracking
  -> rail-events publication
  -> bank-agent subscription / bank-side processing
  -> /api/settlement/callback/rtn
  -> exact-body corridor verification + instruction/economics scope
  -> classified acceptance / credit / rejection
  -> internal ledger acknowledgment / settlement legs / reversal
  -> finality projection and reconciliation
```

The dispatch path checks for an existing instruction before another delivery and returns a reconciliation hold rather than republishing from mutable recipient details. Do not implement recovery by blindly replaying this path: persistence, funding and delivery are separate failure boundaries.

`POSTING_ACCEPTED` and `EARLY_ACK` are acknowledgment classes, not terminal settlement. `CREDIT_EVIDENCE` must pass the existing institutional policy. Same-process callback retry can recover a failed ledger posting after a credit anchor; this is not proof of a durable inbox or concurrent exactly-once execution.

## Stores, messages and recovery surfaces

- Inspected SQL instruction store: `payments.payment_instructions`.
- Read-only observed finality store: `finality.payment_finality`; historical transition rows are retained, not rewritten by this repair.
- Read-only observed posting store: `posting_core.vault_postings`.
- Read-only acknowledgment lookup: `settlement.bank_acknowledgements`.
- Existing durable operations inbox: `Fabric.Data/Entities/Ops/EventInboxEntity.cs`, mapped by `FabricDbContext.EventInbox`, with a unique EventId, retry timestamps, attempt counters, row version and dead-letter fields. Its Sentinel ownership must be respected before adopting it for RTN processing.
- Existing UETR-specific outbox: `KoreNet.API/Services/Events/KrptUetrOutboxReplayWorker.cs`; SQL-backed, tenant-bound and bounded attempts/timeouts. This is not automatically a durable RTN callback inbox.
- Existing topics observed in source: `rail-events`, `korenet-payment-errors`, `korenet-settlement-errors`. No new live queue or subscription was created.
- `RailSync.Module` process-local dictionaries are not restart persistence. Existing unrelated SQL outboxes do not establish recovery for this path.
- PCF `pcf/ledger_api.py` now constructs `durable_outbox.DurableLedgerOutbox(STATE.store)`. It reuses `MssqlStateStore` and its tenant-scoped, versioned `StateRecords`/append-only `StateHistory` transactions under `LEDGER_OUTBOX`; it does not introduce another database or credential. Pending claims, attempts, backoff, delivery status and dead-letter records are persisted. `app.py` verifies storage, starts the recovery worker and stops it on shutdown; queries select bounded due batches and status counts, not complete historical payloads.
- `20261224_ledger_outbox_state_domain.sql` is a prepared application-schema migration adding the outbox domain while retaining finite-domain and payload/history constraints. It has not been applied. Readiness now recognizes the existing migration's canonical table-level domain constraint as well as column-level constraints, and requires enforced/trusted constraints. No grants, agent authority or financial execution controls were changed.
- PCF now also constructs `DurableLedgerInbox(STATE.store, processor)`, reusing the same versioned claim/retry engine in a separate finite `LEDGER_INBOX` application domain. Ingest journals the tenant-bound canonical event batch **before** evidence insertion; the processor then persists evidence and notification records and finally records the inbox outcome. Expired claims recover after interruption without requiring another provider delivery. Existing evidence duplicate validation is reused without changing its economics/authority rules; changed duplicates and cross-tenant snapshots fail before processing. Recovery restores the accepted canonical snapshot, not credentials or self-issued authority.
- `20261224_ledger_pipeline_inbox.sql` follows the existing outbox migration; both remain unapplied. The migration guards preserve an already-enabled/trusted newer domain set when the chain repeats. Startup verifies and starts both workers; failure stops the pipeline before watchers. Incomplete processing returns HTTP202 with an inbox reference, not completed-ingest or settlement evidence. A stored discrepancy now idempotently re-enqueues its alert on retry, closing its record/enqueue notification gap.
- Reconciliation also journals its complete immutable work manifest through that inbox: tenant-scoped run summary, derived evidence, completion/match/unmatched notifications and discrepancy work. It records completion only after processing the manifest and recovers partial notification writes idempotently. Run identity includes all item fields and policy; duplicate item IDs fail. Authenticated API reconciliation derives authority from tenant-matched stored evidence, not raw request authority claims, and binds manual actors to the authenticated identity.
- `DurableBalanceObservations` now supplies the production ingest comparison, not the process cache. The seventh finite operational domain `LEDGER_BALANCE_OBSERVATION` stores a cursor and, in the same existing versioned SQL transaction, an immutable history snapshot/comparison per event operation ID. A bounded tenant-scoped `load_operation` recovers historical outcomes. Retries recover the original comparison even after later observations advance the cursor; CAS races reload the predecessor, and missing/corrupt history fails instead of recomputing. The prepared `20261224_ledger_state_observations.sql` follows inbox and is unapplied; no new database, permissions or financial ledger were introduced.
- Comparisons retain tenant/ledger/currency/asset/source/channel partitioning, both evidence IDs and versions, finite values and weaker-observation authority. `DURABLE_OBSERVATION_ORDER` denotes SQL-admitted observations, not bank chronology or financial flows. The first observation establishes a baseline without inferred history; the legacy pure-store comparison remains labelled PROCESS_OBSERVATIONS and does not supply production notifications. No balance or historical record is changed.
- Queue-state/history writes are atomic within the operational store; evidence ingestion, balance observation and outbox insertion are **not one cross-store transaction**. Write-ahead recovery covers those boundaries and whole-run reconciliation notifications. Delivery remains at-least-once. The selected full PCF unit suite plus gateway regressions passed **438 tests**, with **28 SQL selections excluded**; persistence-double recreation/thread tests do not establish physical SQL/broker/process-restart behavior.

## Distinct implementations still requiring complete caller review

Atomic settlement exists both under `AtomicSettlement.Module/Services/AtomicSettlementService.cs` and `KoreNet.API/Services/AtomicSettlementService.cs`. Nostro services exist under API, Common Fabric, KoreOrchestrator and NostroManagement. These must not be collapsed by matching class names. Full entrypoint/DI/deployment mapping for Atomic, escrow, Nostro/Vostro, PayShap and payroll remains in progress.

There is no evidence in the inspected code that one class owns every repository transaction. The API Universal Settlement delivery provider owns its dispatch path; treasury, internal accounting, member bank posting, finality projections and Node Desk own separate records. A repository-wide claim that any single similarly named Universal Settlement class is the master orchestrator would be unsupported.

## Direct feature-delta review checkpoint

The direct tree comparison from baseline `49945da42edd1cc798387a151576427cae3fa4a1` to `feat/usettl-sbza-doc-pack` at `463fa8c09d7e1d997787e651b5efdf04f511e5e0` contains **22 files**: three document-pack skill files, nine agent manifests, AGENTS.md, five fleet/registry configs, two deployment manifests, the account registry and `PostSettlementController.cs`. No content was merged or ported during this review.

The reviewed controller delta adds `UpsertSettlementRecordAsync` and financial-row mutation to three operator-ingest actions:

- Missing shared-secret configuration still permits the anonymous request. Unlike the old simulated-receipt path, the feature then writes a settlement record.
- Caller status/settlement timestamps can be persisted while only the HTTP response labels them `OPERATOR_RECORDED`/`authoritative=false`. The status read uses `SettledAt.HasValue` for its settled flag and does not enforce that response-only provenance label.
- Existing economics and identifiers can be overwritten; visibility/confirmation writes replace metadata rather than preserving the combined evidence/history.
- Only exactly `SETTLED` avoids acknowledgment downgrade. Other terminal states and conflicting identifiers need explicit handling. The helper does not implement durable event deduplication or concurrency recovery; the entity's row-version field alone is not an ingest retry strategy.
- The baseline status response also hardcodes a transport label. It was inspected, not treated as evidence of actual delivery or a routing instruction.

These are source-backed integration findings, not claims that the feature has run in production. Before content-porting the persistence change, retain operator observations without promoting them into authoritative execution facts, preserve instruction economics/history, and add authentication/idempotency/concurrency/read-side regressions. The other feature files remain to be reviewed in detail. Agent authority, manifests, RBAC, governance and live infrastructure were not changed here.

## Verified repairs and remaining scope

See `TEST_RESULTS.md` for executed tests, `LEDGER_SYNC_ROOT_CAUSE.md` for sync receipt classification, and `R45M_RECONCILIATION.md` for the four owner cases. Source corrections do not retroactively change those cases. Durable callback recovery, full accounting/finality evidence inventory, provider-contract validation, full repository verification and feature/main integration remain unfinished. No deployment or production data repair is implied by this document.
