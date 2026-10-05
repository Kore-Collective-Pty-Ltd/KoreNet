# Reconciliation

> `services/payment-confirmation-fabric/pcf/ledger_recon.py` — continuous
> matching across instruction → payment → settlement → ledger entry →
> nostro entry → bank posting → beneficiary credit → statement → DLT.

## Match tiers (deterministic-first, never amount-only)

1. **EXACT** — UETR / correlationId / paymentId / instructionId /
   externalReference equality.
2. **DETERMINISTIC** — amount + currency + value-date window + account +
   counterparty + rail.
3. **PARTIAL / SPLIT / AGGREGATE** — one instruction to many entries,
   many instructions to one settlement, fees, FX differences, timing windows.
4. **PROPOSED** — probabilistic; surfaced for human review, **never
   auto-matched**.
5. **MANUAL** — operator-recorded match with reason + audit.

Reversals and returns are matched against the forward entry.

## Runs

`POST /ledger/reconcile` produces a `ReconciliationRun`:
matched / unmatched / proposals / exceptions. Persisted to
`reconciliation.ReconciliationRuns` + `reconciliation.ReconciliationItems`
with `MatchTier`, `MatchKey`, variance, and review state.

## Events

`ledger.payment.matched`, `ledger.payment.unmatched`,
`ledger.reconciliation.completed`, `ledger.reconciliation.failed`,
`ledger.source.conflict` — emitted on transitions, idempotent.

## Honesty

Unmatched is a first-class result. A probabilistic candidate is a *proposal*,
not a match. Nothing reconciles itself.
