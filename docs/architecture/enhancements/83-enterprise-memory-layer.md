# Rank 82 · #71 — Enterprise Memory Layer

**TITLE:** Enterprise Memory Layer
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.40

## A. Business Value
A governed, shared memory substrate for agents — persistent, classified, provenance-tracked
(#74), zone-isolated (#76) — enabling continuity across sessions and agents while keeping
sensitive context controlled. Backbone for the fleet's institutional knowledge.

## B. Technical Purpose
Unify memory storage (structured + vector #72) behind a governed API with retention (#73),
zones (#76), provenance (#74), and consistency (#78).

## C. Architecture Design
- **Control plane:** memory service + policy.
- **Data plane:** structured + vector stores, zone-partitioned.
- **Security:** ABAC + zones.
- **Compliance:** retention + provenance.

```mermaid
C4Component
  title Enterprise Memory
  Container(mem,"Memory Service","","governed R/W")
  ContainerDb(kv,"Structured store","PG","facts/entities")
  ContainerDb(vec,"Vector store (#72)","","semantic")
  Container(zone,"Zones (#76)","","isolation")
  Rel(mem,kv,"R/W")
  Rel(mem,vec,"R/W")
  Rel(mem,zone,"enforce")
```

## D. Components
Memory service, structured + vector stores, zone enforcement (#76), provenance (#74), retention
(#73), consistency checks (#78), memory API.

## E. APIs
```
POST /api/v1/memory/write       # classified, provenance-tagged
POST /api/v1/memory/recall      # ABAC + zone-scoped retrieval
DELETE /api/v1/memory/{id}      # retention/erasure (gated)
```

## F. Event Contracts
`korenet.memory.written.v1`, `korenet.memory.recalled.v1`, `korenet.memory.expired.v1`.

## G. Data Models
Reuses `knowledge.memory_entry` (#76) + `knowledge.vector_meta` (#72) + provenance (#74).

## H. Security Controls
ABAC + zone isolation; classification mandatory; injection-tainted writes blocked (#67).

## I. Governance Controls
Retention (#73) + erasure honoured; provenance required; consistency validated (#78).

## J. Audit Controls
Memory operations anchored; provenance + lineage retained.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** structured memory with ABAC + classification.
**Phase 2 — Production:** vector memory (#72); zones (#76); provenance (#74).
**Phase 3 — Scale:** retention (#73) + consistency (#78); recall ranking.
**Phase 4 — Enterprise:** cross-agent institutional memory; per-tenant memory.

## L. Test Strategy
Recall respects zone/ABAC; expired memory not recalled; provenance present; tainted write blocked.

## M. Rollout Strategy
Structured → vector/zones → retention/consistency.

## N. Risk Analysis
Sensitive memory over-shared or stale-recalled — **MEDIUM/HIGH**.

## O. Safer Alternative
Zone + ABAC enforced at the memory boundary; provenance + freshness required for recall in
sensitive decisions; deletion cascades to vectors (#72).
