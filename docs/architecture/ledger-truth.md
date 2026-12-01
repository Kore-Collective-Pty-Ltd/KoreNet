# Ledger Truth Engine

> `services/payment-confirmation-fabric/pcf/ledger_truth.py`

## Purpose

Evaluate potentially conflicting evidence across KoreNet ledger, bank agent,
bank core ledger, statements, payment/clearing rails, correspondent
confirmations, beneficiary events, destination posting, reconciliation and
DLT state — and produce an honest `LedgerTruthDecision`.

## Inputs

- `ledger.LedgerEvents` for the subject (UETR / paymentId / correlationId /
  instructionId / externalReference — related-event widening).
- Source registry caps (`ledger.LedgerSources`).

## Decision object

```
LedgerTruthDecision {
  DecisionId, SubjectKey,
  CurrentState,            # highest *proved* state
  ObservedState,           # highest *claimed* state (may exceed proved)
  AuthoritativeSource,     # SourceId that set CurrentState
  AuthorityLevel,          # capped level
  ConfidenceScore,
  Conflicts[],             # contradictory evidence pairs
  OutstandingEvidence[],   # what would raise the level
  RecommendedAction,
  FinalityState,           # FINAL | PARTIAL | UNKNOWN | EXCEPTION
  Supersedes[],            # earlier decisions this replaces
  DecidedAtUtc
}
```

## Behaviour

- No authoritative evidence → `AWAITING AUTHORITATIVE EVIDENCE`,
  `FinalityState=UNKNOWN`.
- Conflicts → recorded in `Conflicts` and `ledger.LedgerConflicts`;
  decision does not claim the disputed state.
- Re-evaluation emits `ledger.authority.changed` / `ledger.finality.changed`
  on transitions.
- Persisted to `ledger.LedgerTruthDecisions`; supersession recorded.

## Consumed by

- Arena (`GET /payments/{id}/ledger-truth`, display gating).
- Universal Settlement — a `LedgerTruthDecision` is required before finality
  where ledger evidence is required.
