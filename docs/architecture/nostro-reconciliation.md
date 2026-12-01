# Nostro Reconciliation

> `services/payment-confirmation-fabric/pcf/nostro.py` + `ledger_recon.py`
> position endpoint. First-class §11 behaviour.

## Tracked state

Per `(institution, account, currency)` — `reconciliation.NostroAccounts`:
opening balance, debits, credits, pending entries, unmatched entries,
intraday balance, available balance, reserved balance, closing balance.

Entries (`reconciliation.NostroEntries`) are `EXPECTED` (KoreNet's view of
what should post) vs `REPORTED` (bank-reported nostro). Matched
deterministically — never amount-only.

## Breaks

`POST /nostro/positions/reconcile` compares expected vs reported per
account. Difference above `MaterialityThreshold` → `NOSTRO_BREAK`:

- `ledger.nostro.break` event emitted.
- `operations.Exceptions` case opened (kind `NOSTRO_BREAK`).
- Arena nostro workspace shows the break; the account is not shown as
  balanced.

## Sources

`EXPECTED` entries derive from KoreNet settlement/ledger records.
`REPORTED` entries require an actual bank channel — MT940/942/950/949,
camt, or bank API. Where no credentialed channel exists, reported side is
honestly empty and positions show as unreconciled, not reconciled.
