# Media — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Media — DEPENDENCY GRAPH |
| **Document ID** | AFRA-21-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `21_Media` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, App B |
| **Owner** | Communications Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N21
    N00["00 Programme Governance"] --> N21["21 Media"]
    N20["20 Brand System"] --> N21["21 Media"]
    N22["22 Launch"] --> N21["21 Media"]
    N21["21 Media"] --> N23["23 Speeches"]
    N21["21 Media"] --> N25["25 Investor Relations"]
    N21["21 Media"] --> N32["32 Compliance"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`20_Brand`](../20_Brand/README.md) — Brand System
- [`22_Launch`](../22_Launch/README.md) — Launch

## Downstream (affected by changes here)

- [`23_Speeches`](../23_Speeches/README.md) — Speeches
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`32_Compliance`](../32_Compliance/README.md) — Compliance

## Change propagation

A material change here requires:

1. Reviewing every downstream directory listed above.
2. Notifying each downstream owner.
3. Logging the change and its propagation in `GENERATION_LOG.md`.
4. Re-review of downstream documents that relied on the changed content.

## Cycle check

The programme dependency graph is **acyclic** by construction. The Charter has no
upstream dependency; every other directory reaches it. If a change would create a
cycle, the dependency is wrong — resolve it by extracting the shared definition
upstream rather than creating a mutual dependency.

## Fail-closed rule

Where an upstream dependency's state is unknown, it is treated as **unsatisfied**
(Charter RISK-07). Downstream work does not proceed on an assumed dependency.
