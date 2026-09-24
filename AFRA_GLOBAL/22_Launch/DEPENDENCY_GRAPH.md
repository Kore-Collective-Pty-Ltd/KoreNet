# Launch — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Launch — DEPENDENCY GRAPH |
| **Document ID** | AFRA-22-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `22_Launch` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 7, 9.2, App B |
| **Owner** | Programme Director |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N22
    N00["00 Programme Governance"] --> N22["22 Launch"]
    N02["02 Strategy"] --> N22["22 Launch"]
    N20["20 Brand System"] --> N22["22 Launch"]
    N21["21 Media"] --> N22["22 Launch"]
    N22["22 Launch"] --> N23["23 Speeches"]
    N22["22 Launch"] --> N24["24 Presentations"]
    N22["22 Launch"] --> N25["25 Investor Relations"]
    N22["22 Launch"] --> N26["26 Country Proposals"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`20_Brand`](../20_Brand/README.md) — Brand System
- [`21_Media`](../21_Media/README.md) — Media

## Downstream (affected by changes here)

- [`23_Speeches`](../23_Speeches/README.md) — Speeches
- [`24_Presentations`](../24_Presentations/README.md) — Presentations
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals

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
