# KoreNet Mobile — Settlement & Confirmation

## Settlement view

`SettlementRecord` (`Models/FinancialModels.cs`) exposes instruction id,
settlement id, source/destination, asset, amount, mechanism, status, UETR,
evidence and reconciliation status, with the full `StatusTransition` history.

These stages are **not interchangeable** and are rendered separately:
instruction accepted → ledger posted → settlement initiated → settlement
completed → external institution credited → beneficiary credited.

## Payment confirmation view

`PaymentConfirmation` carries four independent evidence slots:

| Slot | Proves |
|---|---|
| `sourceEvidence` | Payment left the source |
| `destinationEvidence` | Beneficiary credit / receiving-institution ack |
| `settlementEvidence` | Settlement occurred |
| `reconciliationEvidence` | Ledgers/statements matched |

Each slot is a `DataProvenance` — a missing slot renders as "no evidence",
not as the neighbouring slot's state.

## Endpoint surface (typed client)

- `GET confirmations/payments/{id}` → `PaymentConfirmation`
- `GET settlement/instructions/{id}` → `SettlementRecord`

## Blockchain transfers

A transfer is "broadcast" only when the backend returns a real transaction
hash; "confirmed" only at the network's required confirmation count
(`GET blockchain/{network}/confirmations/{hash}`). Null confirmation counts
render "confirmations unavailable", never 0.
