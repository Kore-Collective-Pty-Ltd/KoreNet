# AFRA Bible — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | AFRA Bible — DEPENDENCY GRAPH |
| **Document ID** | AFRA-04-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `04_Bible` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, 9.3 |
| **Owner** | Editorial Director |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N04
    N00["00 Programme Governance"] --> N04["04 AFRA Bible"]
    N01["01 Founding Documents"] --> N04["04 AFRA Bible"]
    N03["03 White Paper"] --> N04["04 AFRA Bible"]
    N04["04 AFRA Bible"] --> N20["20 Brand System"]
    N04["04 AFRA Bible"] --> N21["21 Media"]
    N04["04 AFRA Bible"] --> N24["24 Presentations"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents
- [`03_WhitePaper`](../03_WhitePaper/README.md) — White Paper

## Downstream (affected by changes here)

- [`20_Brand`](../20_Brand/README.md) — Brand System
- [`21_Media`](../21_Media/README.md) — Media
- [`24_Presentations`](../24_Presentations/README.md) — Presentations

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
