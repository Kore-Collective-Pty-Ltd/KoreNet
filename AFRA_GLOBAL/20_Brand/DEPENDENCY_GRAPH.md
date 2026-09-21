# Brand System — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Brand System — DEPENDENCY GRAPH |
| **Document ID** | AFRA-20-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `20_Brand` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, 9.3 |
| **Owner** | Brand Director |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N20
    N00["00 Programme Governance"] --> N20["20 Brand System"]
    N01["01 Founding Documents"] --> N20["20 Brand System"]
    N20["20 Brand System"] --> N04["04 AFRA Bible"]
    N20["20 Brand System"] --> N21["21 Media"]
    N20["20 Brand System"] --> N22["22 Launch"]
    N20["20 Brand System"] --> N23["23 Speeches"]
    N20["20 Brand System"] --> N24["24 Presentations"]
    N20["20 Brand System"] --> N25["25 Investor Relations"]
    N20["20 Brand System"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents

## Downstream (affected by changes here)

- [`04_Bible`](../04_Bible/README.md) — AFRA Bible
- [`21_Media`](../21_Media/README.md) — Media
- [`22_Launch`](../22_Launch/README.md) — Launch
- [`23_Speeches`](../23_Speeches/README.md) — Speeches
- [`24_Presentations`](../24_Presentations/README.md) — Presentations
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards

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
