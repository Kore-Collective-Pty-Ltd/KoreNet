# Ledger Live Bridge — Architecture

> Live authoritative ledger connectivity, event propagation, reconciliation
> and ledger-truth determination. Delivered as an **in-place extension of the
> Payment Confirmation Fabric** (`services/payment-confirmation-fabric`) —
> convergence decision, not a new service.

## Why PCF in place

The estate already had: authoritative-source registry (§8 model),
11-leg convergence finality vector, expected-vs-actual nostro matching,
TransactionTwin, dual PG→MSSQL source abstraction. Ledger Live adds the
missing canonical schema, decision object and live-ingest/event layer.

## Canonical LedgerEvent (§7)

`pcf/ledger_live.py` — full §7 field set: `LedgerEventId`, `CorrelationId`,
`UETR`, `InstructionId`, `PaymentId`, `SettlementId`, `ExternalReference`,
`KoreId`, `TenantId`, `InstitutionId`, `AccountId`, `LedgerId`, `LedgerType`,
`SourceSystem`, `SourceNode`, `SourceAgent`, `SourceJurisdiction`, `EventType`,
`DebitCreditIndicator`, `Currency`, `Asset`, `Amount`, `BalanceBefore/After`,
`AvailableBalance`, `BookedBalance`, `ValueDate`, `BookingDate`,
`TransactionTimestamp`, `EventTimestamp`, `ReceivedTimestamp`,
`SourceAuthorityLevel`, `ClaimedAuthorityLevel`, `AuthorityBasis`, `Channel`,
`SourceId`, `EvidenceType`, `EvidenceReference`, `ReconciliationState`,
`ConfirmationState`, `SettlementState`, `FinalityState`, `ConfidenceScore`,
`RawPayloadReference`, `PayloadHash`, `Signature`, `AuditId`.

## Source authority model (§8)

`pcf/authority.py` + source registry (`config/omegafinal/ledger-live-sources.v1.yaml`):

| Level | Meaning |
|---|---|
| 0 | KoreNet internal intent |
| 1 | KoreNet instruction submitted |
| 2 | Connector acknowledgement |
| 3 | Bank agent acknowledgement |
| 4 | Bank posting-adapter acknowledgement |
| 5 | Bank ledger observation |
| 6 | Bank authoritative ledger event |
| 7 | External clearing/settlement confirmation |
| 8 | Destination-account credit evidence |
| 9 | Reconciled final financial state |

Claimed authority is **capped at the source's registered maximum**;
unregistered sources are capped at level 1. Both `ObservedState` and
`AuthoritativeState` persist. A lower-authority event can never masquerade
as a higher one.

## Ledger Truth Engine (§9)

`pcf/ledger_truth.py` — `LedgerTruthDecision`: `CurrentState`,
`AuthoritativeSource`, `AuthorityLevel`, `EvidenceSet`, `Confidence`,
`Conflicts`, `OutstandingEvidence`, `RecommendedAction`, `FinalityState`.
When no authoritative source exists: **AWAITING AUTHORITATIVE EVIDENCE**.
Never fabricated.

## Reconciliation (§10) and nostro (§11)

`pcf/ledger_recon.py` — deterministic tiers (UETR/ref → amount+ccy+date+account
→ partial/split/aggregate → probabilistic *proposals only* → manual). No
amount-only matching. `pcf/nostro.py` — expected-vs-reported nostro positions;
`NOSTRO_BREAK` above materiality.

## API (see `docs/openapi/ledger-live-bridge.openapi.json`)

`POST /ledger/events`, `POST /ledger/statements/swift`, `GET /ledger/events`,
`GET /ledger/events/{id}/lineage`, `GET /ledger/truth`,
`GET /payments/{id}/ledger-truth`, `POST /ledger/reconcile`,
`POST /nostro/positions/reconcile`, `GET /ledger/sources`,
`GET /ledger/topics`, `POST /ledger/outbox/flush`, `GET /ledger/health`.

Ingest requires verified fleet JWT (fail-closed: no key → 503).

## Events (§13)

`pcf/events.py` `LedgerOutbox` — durable idempotent outbox, Service Bus
transport (FQDN+DefaultAzureCredential or connection string), deterministic
message IDs, `DISABLED_FAIL_CLOSED` otherwise. Topic set in
`docs/schemas/ledger-live-events.v1.json`.

## Persistence

`ledger.LedgerEvents` (PK on `LedgerEventId` = DB-level idempotency),
`ledger.LedgerSources`, `ledger.LedgerTruthDecisions`, `ledger.LedgerConflicts`,
`reconciliation.*`. Writer uses a dedicated INSERT-only DSN
(`PCF_LEDGER_SQL_WRITER_CONNECTION_STRING`), separate from the read DSN.

## Hard rules

- Internal ledger rows are **not** external bank proof.
- Bare flags never satisfy finality.
- Conflicting/incomplete evidence stays UNKNOWN / PARTIAL / EXCEPTION.
