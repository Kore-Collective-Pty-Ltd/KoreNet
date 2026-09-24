# Founding Documents — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Founding Documents — DEPENDENCY GRAPH |
| **Document ID** | AFRA-01-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `01_Founding_Documents` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2, 3, 5.2 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N01
    N00["00 Programme Governance"] --> N01["01 Founding Documents"]
    N01["01 Founding Documents"] --> N02["02 Strategy"]
    N01["01 Founding Documents"] --> N05["05 Global Constitution"]
    N01["01 Founding Documents"] --> N07["07 Prospectus"]
    N01["01 Founding Documents"] --> N20["20 Brand System"]
    N01["01 Founding Documents"] --> N23["23 Speeches"]
    N01["01 Founding Documents"] --> N31["31 Legal"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance

## Downstream (affected by changes here)

- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution
- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`20_Brand`](../20_Brand/README.md) — Brand System
- [`23_Speeches`](../23_Speeches/README.md) — Speeches
- [`31_Legal`](../31_Legal/README.md) — Legal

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
