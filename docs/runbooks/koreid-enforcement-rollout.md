# Runbook — KoreID Enforcement Rollout (Warn → Enforce)

**Component:** `Common.Fabric.Messaging.KoreIdEnforcingMessageBus` +
`AddKoreIdEnforcement(mode, requirePredecessor)` DI helper +
`Common.Fabric.Messaging.KoreIdEventEnvelope<T>` canonical envelope.
**Goal:** enforce the doctrine "every event-bus message carries a KoreID, and its
sender's KoreID is the predecessor (lineage parent) of that message's KoreID" at the
single messaging seam, fail-closed, without dropping traffic during activation.

## KoreID lineage model

Everything in KoreNet — entities, actors, modules, components — has a KoreID. A message
is itself an entity, so it gets its own `KoreId`. The **sender** (publishing
module/component/actor) is the **predecessor** of that message's KoreID, recorded in
`SenderKoreId`. Chaining message KoreIDs back through their sender-predecessors yields a
complete, auditable provenance graph.

A fully-conformant message therefore carries three doctrine identifiers:
`correlationId` + its own `koreId` + a sender/predecessor `koreId`.

## Modes

| Mode | Behaviour on a publish missing a required KoreID field |
|---|---|
| `Off` | pass-through (no check) |
| `Warn` (default) | structured warning logged, **publish proceeds** (non-breaking) |
| `Enforce` | **throws before the inner publish** — the non-conformant envelope is never emitted |

`requirePredecessor` (bool): when true, the message must ALSO carry a sender/predecessor
KoreID so the lineage chain is never broken. When false, only the message's own KoreID is
required.

## Wiring (opt-in, per host)

Call **after** `AddCommonFabric` (and after `AddCorrelationEnforcement` if used, so the
decorators compose), in the host's service setup:

```csharp
services.AddCommonFabric(config);
services.AddCorrelationEnforcement(CorrelationEnforcementMode.Warn);          // correlationId
services.AddKoreIdEnforcement(KoreIdEnforcementMode.Warn, requirePredecessor: true); // koreId + predecessor
services.ValidateCommonFabricMessaging();                                     // stays green
```

`AddKoreIdEnforcement` **replaces** the single `IMessageBus` descriptor with a factory that
wraps the original bus, so `ValidateCommonFabricMessaging` still sees exactly one
factory-based `IMessageBus` registration (both invariants hold). Only `PublishAsync<T>` is
guarded; vault/security/request calls pass through. The two decorators stack — the
last-added (KoreID) is outermost and each publish is checked for correlationId, koreId, and
sender/predecessor koreId.

## Emitting a conformant message

Prefer the canonical envelope, which is schema- and lineage-complete by construction:

```csharp
var envelope = KoreIdEventEnvelope<MyPayload>.Create(
    senderKoreId: myModuleKoreId,       // the predecessor
    eventType:    "settlement.forced.completed",
    correlationId: ctx.CorrelationId,
    payload:      myPayload);
await bus.PublishAsync("settlement-events", envelope);
```

`Create` mints a fresh `KID-MSG-<guid>` message KoreID and records the sender as its
predecessor; it rejects a blank predecessor.

## Rollout stages

1. **Stage 0 — off.** No wiring. Baseline.
2. **Stage 1 — Warn (per service).** Add `AddKoreIdEnforcement(Warn, requirePredecessor:true)`
   to one service (pilot: `AtomicSettlement.Module`). Deploy. Watch the structured warning
   `KoreIdEnforcingMessageBus: publish to '{Topic}' ... has no koreId` /
   `... has no senderKoreId (predecessor)`.
3. **Observe.** KPIs: **KoreID-coverage %** and **predecessor-coverage %** = conformant
   publishes / total. Migrate publishers to `KoreIdEventEnvelope` (or add `KoreId` +
   `SenderKoreId`) driven by the Warn logs. Gate to advance: **100% coverage for the target
   service over a full business cycle with zero Warn logs.**
4. **Stage 2 — Enforce (per service).** Flip to
   `AddKoreIdEnforcement(KoreIdEnforcementMode.Enforce, requirePredecessor: true)`. Deploy.
   Now a non-conformant publish fails closed (`InvalidOperationException`) before emission.
5. **Fleet.** Repeat 1→4 per service; do **not** flip `AddCommonFabric`'s default —
   enforcement stays opt-in so activation is auditable and reversible per service.

## Rollback

- **Trigger:** KoreID/predecessor coverage < 100%, publish-error spike, or latency regression.
- **Action:** revert the mode to `Warn` (or remove the call) and redeploy — no data
  migration, the decorator holds no state. Non-conformant publishes resume.
- **Post-rollback:** none required (fail-closed only ever *prevented* an emit; it never
  half-published).

## Acceptance (per service)

- [ ] `AddKoreIdEnforcement` wired after `AddCommonFabric`; `ValidateCommonFabricMessaging` passes.
- [ ] Stage-1 Warn deployed; KoreID- and predecessor-coverage dashboards show 100% with zero Warn logs.
- [ ] Stage-2 Enforce deployed; synthetic non-conformant publish is refused (fail-closed) and logged.
- [ ] Rollback drill executed once (Enforce → Warn) with no dropped traffic.
