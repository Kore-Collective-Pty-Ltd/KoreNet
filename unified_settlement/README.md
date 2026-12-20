# unified_settlement — ISO20022-DLT-UNIFIED-SETTLEMENT-001

Implements the unified beneficiary routing and settlement fix spec
(`spec/iso20022_dlt_unified_settlement_001.json`) for KoreNet.

## What it enforces

- **Schema-based pacs.008 parsing only.** Positional line parsing
  (e.g. "line 86" beneficiary assumptions) is prohibited.
- **Independent economic vs settlement party resolution.** `UltmtDbtr`/
  `UltmtCdtr` are economic parties; `Dbtr`/`Cdtr`/`CdtrAcct`/`CdtrAgt` are
  settlement parties. Ultimate parties never override immediate ones; a
  wallet address never overrides creditor identity.
- **Verified roots only.** Bank roots, DLT networks, assets, contracts and
  bridges must be present and verified in their registries — unknown means
  blocked.
- **Maker-checker authorization** bound to a fingerprint of every
  authorization-sensitive field; any change (route, rail, amount, currency,
  asset, network, beneficiary, account, wallet, contract) invalidates it.
- **Automatic route selection only.** No automatic submission, no
  cross-rail / cross-network / bank↔DLT fallback.
- **Settlement requires authenticated external confirmation + KoreLedger
  reconciliation.** Transaction hashes, mempool presence, internal ledger
  entries and Genesis enrollment never count as settlement.
- **DLV/PvP and bridge legs must be fully final** — one leg final is never
  settled.
- **Fail-closed.** Missing providers/registries block rather than approve;
  every block emits a structured error event to the correct Service Bus
  topic and Teams channel with the required error fields.

## Usage

```python
from unified_settlement import UnifiedSettlementEngine, SettlementInstruction, load_spec

engine = UnifiedSettlementEngine(
    spec=load_spec(),
    bank_registry=...,      # BankRootRegistry
    dlt_registry=...,       # DLTRegistry
    compliance=...,         # ComplianceProvider (required — fails closed)
    evidence_verifier=...,  # EvidenceVerifier (required for settlement)
    ledger=...,             # KoreLedger adapter (required for SETTLED)
    bank_gateway=...,
    dlt_gateway=...,
    finality_provider=...,
    event_bus=lambda topic, payload: publish_to_service_bus(topic, payload),
    teams=lambda channel, payload: post_to_teams(channel, payload),
)

res = engine.ingest(SettlementInstruction(origin="ISO20022", payload=pacs008_xml))
```

## Production gate

`paymentSubmission.enabled` and `scope.productionActivation` are both `false`
in the committed spec. The owner-scoped `liveFireActivation` actor list is an
exception encoded in the spec, but using it remains a governance act: the
productionGate checklist, signed approval and external operational authority
are still required. This repository does not enable financial dispatch by
itself.

## Persistence boundary

Production wiring uses canonical Azure SQL/MSSQL tables
`settlement.unified_settlement_state`, `settlement.unified_settlement_ledger`,
`settlement.unified_settlement_idempotency` and
`settlement.coreledger_bank_dispatches`. The schema migration is
`db/azure-sql/150_unified_settlement.sql`. If the SQL connection chain is
absent or unavailable, the API fails closed with 503 rather than silently using
process memory. Active wiring has no psycopg/PostgreSQL dependency. Legacy
snapshot documents can be migrated operator-side because the JSON state shape
is unchanged, but PostgreSQL is not a runtime fallback.

CoreLedger external dispatch writes a unique per-payment `DISPATCH_INTENT`
row before any financial submission. `DISPATCH_INTENT` and `UNKNOWN_OUTCOME`
are terminal for automation; authoritative bank inquiry and reconciliation are
required before any replacement instruction. `retry_blocked` applies only to
`BLOCKED_NO_EXTERNAL_RAIL`, a state explicitly recorded as no financial
submission attempted.

## Standard Bank on-us payroll pilot

The existing orchestrator accepts an ISO 20022 instruction with
`standard_bank_route` and `standard_bank_purpose` (`TRIAL` or `PAYROLL`).
Select a single route. The matching key under `standardBankOnUs.routes` must
be true in the deployment's settlement spec.

| Route flag | Adapter operation |
| --- | --- |
| `STANDARD_BANK_DLT_BROADCAST` | Commit a signed instruction on the approved permissioned DLT. The bank-controlled Node Desk consumes it and submits the internal book transfer. |
| `STANDARD_BANK_DLT_NATIVE` | Submit a transfer on the bank-authoritative deposit ledger. The bank account service reports availability for the mapped account. |
| `STANDARD_BANK_H2H` | Submit the transfer to the bank-approved Business Online profile. |

All route flags default to false. A flag selects a route only. The existing
maker-checker and production gates apply. The pilot also requires
`scope.realFundsAllowedUntilApproved`, authenticated bank approvals and an
adapter for the selected route. Supply `StandardBankPilot` to the engine
with bank-approved adapters, a bank evidence source and a durable journal.
The repository does not ship bank endpoint credentials or deploy adapters.

An approval binds the reference, route, purpose, debit and beneficiary
accounts, amount, currency, limits, mandate and expiry. The trial uses
ZAR 7,777.77. Payroll requires Standard Bank's approval attesting that the
trial for the same route and funding scope reached available balance.
The effective cap is the lower of the bank limit and ZAR 10,000,000.00.

Persist one journal across all enabled routes and keep the original
end-to-end reference across retries. The SQLite implementation is for one
durable Node Desk database. A multi-replica deployment must provide a
shared transactional journal and bank-side idempotency. Submission reserves
the reference before handoff. After an uncertain outcome, query availability
by the original reference. A repeated claim with matching terms allows
status recovery only. A competing route or changed terms is rejected.

Use `refresh_standard_bank_availability(payment_id)` or deliver bank events
to `record_external_settlement`. An authenticated transaction-linked
availability receipt and matching KoreLedger entry are required to reach
`SETTLED`. DLT commits and booking acknowledgements alone stay pending.
The receipt must carry both accounts and amount, debit and booking
references, and the standard external evidence fields.
