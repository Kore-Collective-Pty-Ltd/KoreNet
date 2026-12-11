# WI5 — ULL + Ledger Finality completeness (nostro / FFC)

Code and tests only. Implements the evidence contract in
`docs/architecture/payment-finality-nostro-ffc.md`. Nothing is posted, retried or settled.

## What existed

| Component | State before WI5 |
|---|---|
| PCF (`Common.Fabric/PaymentConfirmation`, `PaymentConfirmationFabric.Module`) | Real evidence-driven engine + `payment-finality-vector.v1`. No notion of Booking A vs Booking B. |
| `Common.Fabric/Finality/PaymentFinalityVector.cs` | Fail-closed PCF consumer. |
| ULL (`Common.Fabric/ULL`) | Liquidity/sync surface; no write path for reconciled finality outcomes. |
| Sentinel | Case read API only; no finality-case producer. |
| Query-before-retry | Not implemented anywhere. |

## Added (`Common.Fabric/Finality/NostroFfc/`)

| Piece | Behaviour |
|---|---|
| `NostroFfcModels.cs` | Trace key, CoreLedger instruction, TRN, RTN, Booking A, Booking B, availability, DLT proof, Ledger Truth reconciliation, route rules, §4 operator statuses, decision, Sentinel case. |
| `LedgerFinalityRules.Evaluate` | Highest **proved** status only. Booking A needs dispatch + booked + authenticated + nostro-mirror reconciliation → `Nostro funded · FFC pending`. Booking B needs proved Booking A, link to the Booking A reference, matching FFC reference, beneficiary account, amount and currency. Availability is a separate class (holds/partial block it). DLT proof is required only when the route says so. Contradictions → `EXCEPTION`. Decision is FINAL / PARTIAL / UNKNOWN / EXCEPTION with rule ID/version, decider, evidence references and a deterministic decision hash. |
| Sentinel case | Opened for `BOOKING_B_MISSING` (Booking A without Booking B), `BOOKING_B_UNLINKED`, `LEDGER_TRUTH_CONFLICT`, `DLT_COMMIT_MISSING`, `REJECTED_OR_RETURNED`. Required action is always `QUERY_EXISTING_INSTRUCTION_BY_IMMUTABLE_REFERENCE_BEFORE_ANY_RETRY`. Published to `sentinel-finality-cases` with the case key as broker message id. |
| ULL outcome writer | Records the reconciled outcome + evidence references (`ull-finality-outcomes`, schema `ull-finality-outcome.v1`, message id = decision hash). No balance movement. |
| `QueryBeforeRetryGuard` | Always queries the existing instruction first (`PcfInstructionStatusQuery`). Retry is only *considerable* (never issued) when the instruction is authoritatively rejected/returned and no booking exists. Unavailable, in-flight, booked or missing-beneficiary-evidence cases deny. |
| `AddNostroFfcLedgerFinality()` | DI registration. |

Broker refusal or publish failure is reported (`SentinelCaseOpened` / `UllRecorded` = false) and logged FAIL-CLOSED.

## Not done

- No host currently assembles a `NostroFfcEvidenceBundle` from live sources; the
  read-only tracer (WI6) builds the bundle and evaluates it without publishing.
- Sentinel/ULL consumers for the two new topics are not provisioned (WI8 lists them).
