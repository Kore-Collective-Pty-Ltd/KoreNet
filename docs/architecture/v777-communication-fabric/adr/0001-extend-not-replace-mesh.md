# ADR 0001 — Extend the Quantum Sovereign Mesh, do not replace it

**Status:** Accepted · 2026-07-21

## Context

KoreNet already runs a live nervous system: `quantum-sovereign-mesh-topology.option3.yaml`
declares meshCore, commsFabric, eventingSurfaces, persistenceFabric, controlPlanes and
orchestrators. A greenfield "V777 fabric" would duplicate all of it, drift from reality,
and risk contradicting production wiring.

## Decision

V777 is a **wiring + posture + governance layer on top of** the existing mesh. The
canonical spec (`communication-fabric.v777.yaml`) references the mesh topology and only
adds what is genuinely new: the 20-pattern QoS contract, the four-tier redundancy ladder,
the channel↔topic map, the catalogue/package contract, tool consolidation, and the six
control planes. It never re-declares meshCore/eventingSurfaces/persistenceFabric.

## Consequences

- No duplication or drift; V777 tracks the mesh as source of truth.
- `verify-fabric.ps1` cross-checks V777 references against the mesh + registries.
- A change to the mesh may require a matching V777 reference update (caught by verify).
