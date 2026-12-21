# AWARENESS · PRESENCE · OBSERVABILITY

**Spec §10–§16, §36–§37.**

## Presence — `KorePresenceFabric` (`src/KoreNet.Qgm/Presence/`)

Answers where a KoreID is currently represented: node, workload, institution,
transaction, session or tenant. States: `DORMANT, REGISTERED, PRESENT, ACTIVE,
AVAILABLE, DEGRADED, OFFLINE, REVOKED`.

- `ReportPresenceAsync` → `KRPT.PRESENCE.DETECTED | CHANGED | LOST`
- `HeartbeatAsync` — heartbeat for an unregistered presence registers it as
  `REGISTERED`, never silently `ACTIVE` (fail closed).
- `SweepStaleAsync` — heartbeat lapse degrades to `OFFLINE`; records are kept.

## Awareness — `KoreAwarenessEngine`

Scope-bounded snapshot (§11): active entanglements, presence, recent observations,
risk signals, pending finality — filtered so the `VisibleFacetTypes` are only what
the observer's entanglements grant ∩ what it requested. A node cannot become aware
of data outside its authorised purpose. Emits `KRPT.AWARENESS.CONTEXT_CHANGED`.

## Observability — `KoreObservabilityFabric`

Records who is observing a KoreID (`ObservationContext`: observerKoreId, observerType,
trust level, mandate, purpose, jurisdiction, node, tenant, requested facets, risk
state, timestamp). Observer classes (§13): BankNode, EdgeNode, SuperNode, Treasury,
Operations, Regulator, Audit, SettlementSystem, LedgerService, TrustedApplication,
Unknown.

Observer-dependent behaviour is policy (§14), via `ProjectBehaviour` /
`ProjectFacetsAsync`:

| Observer | Behaviour | Facet projection |
|---|---|---|
| UNOBSERVED / unknown | `MinimumDisclosure` | public facets only (BIC, LEI) |
| Trusted bank node | `DiscloseAuthorised` | banking facets ∩ entanglement grant |
| Treasury | `DiscloseAuthorised` | treasury facets |
| Settlement engine | `DiscloseAuthorised` | settlement facets |
| Regulator/Audit under mandate | `EvidenceDisclosure` | evidence facets |
| Elevated risk | `ChallengeRequired` | step-up attestation first |

## Combined — `KoreQuantumPresenceFabric` (§16)

Facade composing awareness engine, presence registry, observer registry,
observation policy engine, context resolution, facet projection, observation event
store, behaviour transitions and entanglement resolution.

## Hard rule (§15)

Observation may change disclosure, routing, risk posture, challenge level and
attestation requirements. Observation NEVER rewrites historical evidence, prior
transactions, finality or genesis records — enforced by append-only stores.
