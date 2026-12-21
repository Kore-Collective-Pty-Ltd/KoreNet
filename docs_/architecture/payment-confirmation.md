# Payment Confirmation

See also: [Payment Finality Through a Nostro Account With Further Credit](payment-finality-nostro-ffc.md).

> How ledger evidence becomes lifecycle state. Payment Confirmation Fabric
> (`services/payment-confirmation-fabric`) + Universal Payment Confirmation
> + Incoming Confirmation.

## Evidence aggregation

A confirmation aggregates evidence from: ledger events, bank posting,
statement ingestion, clearing confirmation, settlement confirmation,
destination credit evidence, beneficiary evidence — each carrying its own
authority level (see financial-state-authority.md).

## Lifecycle (§12)

```
CREATED → VALIDATED → AUTHORIZED → SUBMITTED → ACCEPTED → POSTED →
IN_CLEARING → SETTLED → CREDITED → AVAILABLE → RECONCILED → FINAL

plus: REJECTED | FAILED | RETURNED | REVERSED | ON_HOLD | INVESTIGATION_REQUIRED
```

A lifecycle state is only *displayed* / *asserted* when the evidence's
authority level meets the configured threshold for that state:

| State | Min authority |
|---|---|
| ACCEPTED | 2 (connector ack) |
| POSTED | 4–5 (posting-adapter / bank ledger observation) |
| SETTLED | 7 (external clearing) |
| CREDITED / AVAILABLE | 8 (destination credit) |
| RECONCILED / FINAL | 9 (reconciled) |

## Dimensioned report

`GET /payments/{id}/confirmation` returns per-dimension states
(source-proof, nostro, destination-proof, reconciliation) with evidence and
exceptions — not a collapsed boolean.

## Read surfaces

`GET /payments/{id}/confirmation | /source-proof | /nostro |
/destination-proof | /reconciliation | /evidence | /convergence | /twin`.

## Honesty

- No bank-originated evidence → the dimension reports the gap, not a guess.
- Ingest of ledger events requires verified fleet JWT — unauthenticated
  claims are refused.
- The fabric is read-mostly: it reports state; it does not confer it.
