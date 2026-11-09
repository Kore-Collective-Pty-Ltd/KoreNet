# KoreNet Mobile — Reconciliation

## Model

`ReconciliationRecord` with `ReconciliationState`:

`Matched`, `Unmatched`, `AmountMismatch`, `DateMismatch`, `ReferenceMismatch`,
`MissingConfirmation`, `Duplicate`, `AgedBreak`, `Unknown`.

Each break records both sides' provenance (`ledgerSource`, `statementSource`)
and a `confidence` when heuristic matching was used — heuristic matches must
show their confidence, never present as certain.

## Conflicting-state rule

When sources disagree (e.g. KoreNet ledger = debited, bank statement = no
match) the app shows **RECONCILIATION EXCEPTION** — it never picks a winner
client-side.

## Endpoint surface

- `GET reconciliation/exceptions` → `List<ReconciliationRecord>`
- `GET ledger/entries?ledger=&correlationId=&uetr=` → `List<LedgerEntry>`
  across CommonLedger / ShadowLedger / SettlementLedger / ReconciliationLedger.
