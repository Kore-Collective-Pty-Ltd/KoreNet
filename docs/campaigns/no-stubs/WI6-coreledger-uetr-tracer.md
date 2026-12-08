# WI6 — Read-only CoreLedger / UETR evidence tracer

`GET /api/v1/finality/trace/{reference}` (KoreNet.API, `[Authorize]`), backed by
`Common.Fabric/Finality/NostroFfc/CoreLedgerEvidenceTracer.cs`.

## Read-only guarantee

- Sources only read: `EvidenceDirectoryTraceSource` (file read) and
  `HttpEvidenceTraceSource` (HTTP GET only, test-asserted). PCF is read via the
  existing `IPaymentFinalityVectorClient` GET.
- Evaluation uses the pure `LedgerFinalityRules.Evaluate` (WI5). The tracer never
  calls `LedgerFinalityMesh`, so it opens no Sentinel case, writes no ULL record,
  queries no retry and posts nothing.

## Evidence collected

| Dimension | Source |
|---|---|
| trace key, route rules, CoreLedger instruction, TRN, RTN, Booking A, Booking B, availability, DLT, Ledger Truth, Oracle, ULL | `coreledger-trace-evidence.v1` documents from the evidence directory and/or URL template |
| PCF | `payment-finality-vector.v1` (only when `PaymentConfirmationFabric:BaseUrl` is configured) |
| finality decision | re-evaluated from the merged evidence |

## Reporting rules

- `StrongestSupportedStatus` = the WI5 operator label of the re-evaluated decision; `No evidence` without a valid trace key.
- Missing route rules → strict defaults (`UNSPECIFIED-STRICT`, DLT + availability required) and a `Missing` entry.
- Conflicts reported, never resolved silently: two sources disagreeing on a dimension; PCF `FINAL` while the nostro/FFC chain does not prove it; ULL recording a stronger status, or a different decision hash, than the evidence supports.
- References with path or URL metacharacters are refused.

## Configuration

| Key | Meaning |
|---|---|
| `CoreLedgerTrace:EvidenceDirectory` | Directory of `{reference}.json` evidence exports |
| `CoreLedgerTrace:EvidenceUrlTemplate` | GET URL containing `{reference}` |
| `PaymentConfirmationFabric:BaseUrl` | PCF base URL; unset = PCF reported `NotConfigured` |

Unset sources report `NotConfigured`; nothing is defaulted or inferred.

## Not done

CoreLedger, TRN/RTN stores, KoreChain, Oracle and ULL do not currently expose a
per-reference evidence read API, so the tracer consumes exported
`coreledger-trace-evidence.v1` documents rather than calling each system directly.
Per-system read adapters are listed in the WI8 plan.
