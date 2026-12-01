# KRPT INFINITY CATALOGUE

**Spec §60–§61.**

All QGM Infinity triggers are registered in `config/krpt/canonical-trigger-catalog.json`
under domain `QGM` (schema-validated), and emitted by `src/KoreNet.Qgm` through the
shared `IKsscpEventSink` pipeline. Constants live in
`src/KoreNet.Qgm/Events/QgmEvents.cs`. Names are UPPER_SNAKE per the catalog schema;
§61's mixed-case spellings map 1:1 (e.g. `KRPT.KoreID.Created` → `KRPT.KOREID.CREATED`,
`KRPT.Genesis.*` → `KRPT.GENESIS_RECORD.*` to avoid colliding with the existing
chain-genesis `KRPT.GENESIS.*` family).

| Trigger | Emitted by | When |
|---|---|---|
| KRPT.KOREID.CREATED | KoreIdFacetRegistry | canonical subject registered |
| KRPT.KOREID.FACET_REGISTERED / FACET_REVOKED | KoreIdFacetRegistry | facet bind/revoke |
| KRPT.PASSPORT.ACCESS_REQUESTED / GRANTED / DENIED / DISCLOSURE_PERFORMED | KorePassportPolicyEngine | access decisions + evidence |
| KRPT.GENESIS_RECORD.CREATED / TRANSFORMATION_RECORDED | KoreInformationGenesisFabric | provenance created / transformed |
| KRPT.ENTANGLEMENT.CREATED / OBSERVED / CHANGED / REVOKED / ANOMALY | KoreEntanglementFabric, EntanglementAnomalyDetector | relationship lifecycle + anomaly |
| KRPT.PRESENCE.DETECTED / CHANGED / LOST | KorePresenceFabric | presence transitions |
| KRPT.OBSERVATION.STARTED / COMPLETED / CONTRADICTED | KoreObservabilityFabric, KoreEntanglementFabric | observer registration / observation events |
| KRPT.AWARENESS.CONTEXT_CHANGED | KoreAwarenessEngine | awareness snapshot generation |
| KRPT.UNIFICATION.STARTED / COMPLETED | KoreUnificationFabric | unified-state builds |
| KRPT.CONVERGENCE.CONVERGED / PARTIAL / DIVERGENT / CONTRADICTED / STALE / REOBSERVE / REATTEST | KoreConvergenceEngine, KoreEntanglementFabric, KoreImpactResolver | convergence verdicts + re-attestation propagation |
| KRPT.COGNITION.PATTERN_DETECTED / ANOMALY_DETECTED / EVIDENCE_GAP_DETECTED / ROUTE_RECOMMENDATION / POLICY_RECOMMENDATION | Cognitive plane | advisory outputs (always PREDICTED) |

## Idempotency

All events are idempotent: entity IDs are deterministic (`KID-E-…` derived from
parents+type+purpose; alias IDs HMAC-derived), store writes are upserts into
keyed dictionaries, and re-delivery of a record produces the same stored state and
the same event type.
