# INFINITY RUNBOOK

Operational guide for the QGM Infinity fabric (`src/KoreNet.Qgm`).

## Wiring a host

```csharp
services.AddSingleton<IKsscpEventSink>(myEventBusSink); // required — fail closed without it
services.AddKoreNetKsscp(registryFactory);              // KSSCP core first
services.AddKoreNetQgm();                               // QGM Infinity fabric
```

## Normal flows

- **Onboard a subject**: `IKoreIdFacetRegistry.RegisterKoreIdAsync` then
  `RegisterFacetAsync` per external identifier.
- **Grant observation**: create a `Mandate` (KSSCP) + `EntanglementRecord`
  (`MayObserve`, allowed facets) → observers now resolve permitted facets.
- **Record an observation**: push an `ObservationRecord` through
  `KoreInfinityLoop.RunPassAsync` — returns unified state + convergence certificate
  + KoreIDs to re-evaluate.
- **Presence**: `ReportPresenceAsync` on registration; `HeartbeatAsync` on telemetry;
  `SweepStaleAsync` on a timer.

## Interpreting convergence certificates

| State | Action |
|---|---|
| CONVERGED | nothing — schedule next pass |
| PARTIALLY_CONVERGED | run `ObservationPlanner` on `MissingConditions` |
| DIVERGENT | inspect `Verdicts` reasons; gather the missing leg |
| CONTRADICTED | raise anomaly; freeze reliance on that state |
| STALE | refresh presence/observations |
| REQUIRES_REOBSERVATION | query an authorised source |
| REQUIRES_REATTESTATION | re-attest entanglements flagged by `KoreImpactResolver` |

## Incident handling

- **Certificate revocation**: call `KoreImpactResolver.ResolveAsync(nodeKoreId,
  "certificate-revoked", correlationId)` — dependent entanglements move to
  RequiresReattestation; historical truth stays intact.
- **Entanglement anomaly**: treat `KRPT.ENTANGLEMENT.ANOMALY` as a verification
  requirement, not fraud evidence.
- **Cognitive recommendations**: `KRPT.COGNITION.POLICY_RECOMMENDATION` items go to
  governance review — never applied automatically.
- **Cross-boundary access attempt**: `KRPT.PASSPORT.ACCESS_DENIED` with reason
  `jurisdiction-mismatch` / `no-trust-relationship` — expected; alert only on
  repeated pattern.

## Errors

All failures emit KRPT events with correlationId; hosts route them to EventBus +
Teams per MACHINE LAW. In-memory stores are process-local — restart = rehydrate
from event replay or durable store (host wave).
