# Trigger Architecture

The implementation extends [KrptDispatcher](../../KoreNet.Common/Krpt/KrptDispatcher.cs),
[KrptTriggerRegistry](../../KoreNet.Common/Krpt/KrptTriggerRegistry.cs) and
[KrptEnvelope](../../KoreNet.Common/Krpt/KrptEnvelope.cs).
Canonical and legacy KRPT meanings remain distinct.

## UETR Path

```text
Authenticated HTTP request (ZeroTrust)
  -> exactly one authenticated tenant claim
  -> tenant-bound KrptUetrObservation
  -> canonical route contract check
  -> server correlation/causation envelope
  -> existing dispatcher and registered per-request handler
  -> existing UetrValidator
  -> redacted UETR audit sink
  -> existing EventBus publisher / Teams alerts
  -> assertion result or explicit refusal
```

Sources: [controller](../../KoreNet.API/Controllers/KrptUetrController.cs),
[field handlers](../../KoreReconcile.Core/Validation/KrptUetrMissingHandler.cs),
[validator](../../KoreReconcile.Core/Validation/UetrValidator.cs),
[audit sink](../../KoreNet.API/Services/Events/KrptUetrAuditSink.cs).

The HTTP request is the ingestion source. Caller-supplied source metadata does
not establish authenticity of a bank message. There is no new financial action,
ledger writer, automatic retry worker or message consumer in this path.

## Approval Lifecycle

For gated declarations the dispatcher inspects the signed-envelope contract,
checks tier rules and binding, resolves the handler and suppresses Observe
execution. It revalidates the approval and atomically consumes its nonce only
immediately before calling a handler. Refused preconditions do not burn it.
An invoked handler that fails retains a consumed nonce because execution may
already have had side effects. Such failures need reconciliation, not blind replay.

The existing nonce store is process-local. This ordering repair does not provide
cross-replica or restart-safe replay protection. A configured verifier is still
required, and this library is not the governed financial execution service.

## Unresolved Architecture

The complete EVENT-to-reconciliation model is not established across the catalog.
Source-specific ingest, durable inbox/outbox, policy/risk adapters, subscriptions,
acknowledgement and reconciliation evidence remain domain work. Existing Sentinel
escalation rules are in [triggers.yaml](../../config/krpt/triggers.yaml); no second
Sentinel or mapping of unrelated event meanings was introduced.