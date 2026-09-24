# Runbook — Correlation Enforcement Rollout (Warn → Enforce)

**Component:** `Common.Fabric.Messaging.CorrelationEnforcingMessageBus` +
`AddCorrelationEnforcement(mode)` DI helper.
**Goal:** enforce the doctrine "all operations include correlationId" at the single
messaging seam, fail-closed, without dropping traffic during activation.

## Modes

| Mode | Behaviour on a publish with no `correlationId` |
|---|---|
| `Off` | pass-through (no check) |
| `Warn` (default) | structured warning logged, **publish proceeds** (non-breaking) |
| `Enforce` | **throws before the inner publish** — the uncorrelated envelope is never emitted |

## Wiring (opt-in, per host)

Call **after** `AddCommonFabric`, in the host's service setup:

```csharp
services.AddCommonFabric(config);
services.AddCorrelationEnforcement(CorrelationEnforcementMode.Warn);   // stage 1
services.ValidateCommonFabricMessaging();                             // stays green
```

`AddCorrelationEnforcement` **replaces** the single `IMessageBus` descriptor with a
factory that wraps the original bus, so `ValidateCommonFabricMessaging` still sees
exactly one factory-based `IMessageBus` registration (both invariants hold). Only
`PublishAsync<T>` is guarded; vault/security/request calls pass through.

## Rollout stages

1. **Stage 0 — off.** No wiring. Baseline.
2. **Stage 1 — Warn (per service).** Add `AddCorrelationEnforcement(Warn)` to one service.
   Deploy. Watch the structured warning
   `CorrelationEnforcingMessageBus: publish to '{Topic}' ... has no correlationId`.
3. **Observe.** KPI: **correlation-coverage %** = publishes with correlationId / total.
   Gate to advance: **100% coverage for the target service over a full business cycle**
   with zero Warn logs.
4. **Stage 2 — Enforce (per service).** Flip to
   `AddCorrelationEnforcement(CorrelationEnforcementMode.Enforce)`. Deploy. Now an
   uncorrelated publish fails closed (`InvalidOperationException`) before emission.
5. **Fleet.** Repeat 1→4 per service; do **not** flip `AddCommonFabric`'s default —
   enforcement stays opt-in so activation is auditable and reversible per service.

## Rollback

- **Trigger:** correlation-coverage < 100%, publish-error spike, or latency regression.
- **Action:** revert the mode to `Warn` (or remove the call) and redeploy — no data
  migration, the decorator holds no state. Missing-correlation publishes resume.
- **Post-rollback:** none required (fail-closed only ever *prevented* an emit; it never
  half-published).

## Acceptance (per service)

- [ ] `AddCorrelationEnforcement` wired after `AddCommonFabric`; `ValidateCommonFabricMessaging` passes.
- [ ] Stage-1 Warn deployed; correlation-coverage dashboard shows 100% with zero Warn logs.
- [ ] Stage-2 Enforce deployed; synthetic uncorrelated publish is refused (fail-closed) and logged.
- [ ] Rollback drill executed once (Enforce → Warn) with no dropped traffic.
