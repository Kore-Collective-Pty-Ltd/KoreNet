# RTN webhook remediation and verification

## Implemented path

- Controller: `KoreNet.API/Controllers/SettlementCallbacksController.RtnEvidence.cs`.
- Existing verifier: `KoreNet.API/Services/Rtn/RtnCorridorSignature.cs`.
- Existing authority policy: `PaymentFinality.Module/Services/RtnEvidenceAuthority.cs`.
- Startup wiring and pre-model-binding request buffering: `KoreNet.API/Program.cs`.

The repaired callback reads the original buffered body and uses the existing corridor-signature verifier. It does not validate a reserialized DTO or substitute an ordinary SHA-256 digest for a keyed signature. The credential must be tied to the instruction's expected institution, and evidence economics must be explicit and match the instruction/transfer scope.

Startup registers `IRtnCorridorSignatureVerifier` and binds `RtnCorridorTrustOptions`. Existing middleware enables buffering before controller model binding. Missing verifier/body support or insufficient attestation fails closed. The request is size-bounded and correlation fallback is preserved.

## Callback behavior

- Posting acceptance invokes the existing ledger acknowledgment integration, not settlement release.
- Credit invokes settlement posting only after required verification and scope checks.
- Rejection invokes the existing reversal integration after the same applicable trust checks.
- Conflicting terminal evidence is rejected; delayed acknowledgments cannot release terminal transfers.
- A sequential duplicate credit can retry a failed ledger posting without appending a second beneficiary-credit anchor in the tested case.
- Posting failures are surfaced, audited and routed through the existing settlement error topic; accepted, skipped or unavailable broker delivery is distinguished.

## Executed security/regression checks

The latest selected C# run passed **191 cases**, zero failures/skips. Coverage includes generated local certificate chains, exact-body verification, changed-body rejection, missing/invalid credentials, issuer/role/economics mismatch, duplicate/reordered callbacks, canonical accounting prerequisites, storage failures and error-bus outcomes. The gateway rerun passed **18 cases** in 4.57s.

`RtnAckProjectionConsumer` now rethrows failed processing in a sanitized wrapper, so the existing `MessageBus` abandonment path is reached. A missing correlated record is retryable rather than silently completed. Permanent/non-promoting observations against an existing record are audited without asserting credit. Failure events have correlation/causation/timestamp metadata and stable IDs; accepted, skipped and failed notifications and audit outages are tested with doubles. QGM events carry correlation metadata, and the consumer does not substitute a source label for it. These tests do not establish physical broker delivery or process-restart recovery.

Tests do not contact real bank or messaging endpoints. No callback probe carrying a production transaction was sent.

## Remaining deployment and protocol evidence

- The actual member's callback authentication specification must match the configured corridor mechanism. If a member requires HMAC-SHA256, implement/validate that documented keyed raw-body contract; do not claim the existing certificate protocol is a provider's HMAC protocol.
- Production certificate validity, rotation, timestamps and expected institution mapping were not established by synthetic credentials.
- No Cloudflare/WAF or ingress setting was changed. Callback reachability/challenge behavior was not established with a live institutional request.
- Sequential terminal deduplication is not durable replay protection or exactly-once processing across concurrent instances.
- RTN durable persistence/retry/backoff/dead-letter/restart recovery is unfinished. The existing Ops inbox and unrelated UETR outbox require ownership/caller review before reuse.
- A mocked accepted error-bus result is not evidence that Teams received a live alert. Live notification delivery remains NOT VERIFIED.

No security policy, authorization boundary, institutional certificate, API secret or production transaction record was changed.
