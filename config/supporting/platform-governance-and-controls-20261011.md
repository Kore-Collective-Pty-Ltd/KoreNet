# SUPPORTING DOCUMENT — Platform Governance and Controls Statement

KoreNet Treasury Operations · 11 October 2026

For counterparty banks, central banks and regulators reviewing the
program: this summarises the controls under which every payment and
tranche executes.

## Execution controls

- **Fail-closed** — no payment dispatches unless every precondition passes: funding verified, destination verified, screening cleared, persistence written, approval signed. Any failure stops before the bank call.
- **Signed approvals** — every execution requires a short-lived RS256 approval envelope from a registered authority plus an exact confirmation phrase.
- **Persistence first** — the run record is written to the execution ledger before any dispatcher call; a persistence failure means no bank call occurred.
- **Idempotent** — every payment carries a single idempotency identity (UETR for SWIFT gpi legs); retries cannot double-pay.
- **Audit** — immutable events to the persistence ledger and Service Bus on every call, success or failure; correlation-ID tagged end to end.
- **No synthetic evidence** — bank-issued evidence only; fabricated or simulated responses are rejected and do not mark a payment sent.

## Screening and compliance

- Beneficiary screening and compliance clearance required per leg; attested in the signed approval.
- Releases only to verified receiving entities — for institutions in resolution, only to the administrator, resolution vehicle, or designated entity.
- Source-of-funds documentation provided per tranche.

## Valuation and provenance

- Canonical FX/price source: KoreOracle control plane, 60s cadence; stale feeds (>300s) fail closed.
- Per-vault provenance events to Service Bus and KoreOracle.

## Evidence available on request

Facility instrument, tranche schedules, authorised signatory list, audit trail extracts, run receipts and bank confirmations.
