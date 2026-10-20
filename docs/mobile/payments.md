# KoreNet Mobile — Payments

## Submission safety (non-negotiable)

1. The composer produces a `PaymentDraft` with a stable `DraftId`.
2. `DraftId` → idempotency scope `payment-create:{DraftId}` → `Idempotency-Key`
   header, persisted in secure storage so it survives process death.
3. The same draft can be resubmitted safely; a **new** draft is only minted
   after a definitive result. Double-taps, retries and restarts collapse to
   one instruction server-side.
4. Client-set `Status`/`CreatedAt` are stripped — the backend owns lifecycle.

## Ambiguous outcomes

A timeout/network failure *after* submission returns `Indeterminate`:
"The instruction was sent but its final status could not be confirmed.
Do not resubmit — refresh status or contact operations." This is the single
most important error class in a payments app and is never collapsed into
generic failure.

## Status model

`PaymentLifecycleStatus` (`Models/PaymentLifecycle.cs`) — Draft → AwaitingApproval
→ Approved → Queued → Reserved → Debited → Dispatched → Acknowledged →
InProcessing → CreditedInternalEvidence / CreditedBankConfirmed →
SettlementPending → Settled → Reconciled → Final; plus Rejected/Returned/
Reversed/Failed/Cancelled/Exception.

`CreditedInternalEvidence` explicitly means *KoreNet records only*. Only
`CreditedBankConfirmed`, `Settled`, `Reconciled`, `Final` are externally
verified. Legacy wire strings map via `PaymentStatusCatalog.FromWire`;
unrecognised values map to `Unknown`, never a nearest guess.

## Approval

`POST payments/{id}/approve` through the decision endpoint with its own
idempotency scope. The previous approach (client mutates `Status="Approved"`
and PUTs the object back) recorded no approver and enforced nothing — removed.

## Receipts

Server-issued documents download via `DownloadDocumentAsync`. Locally rendered
PDFs are watermarked "INTERNAL RECORD COPY" and state they are not bank
confirmation, settlement proof or compliance evidence.
