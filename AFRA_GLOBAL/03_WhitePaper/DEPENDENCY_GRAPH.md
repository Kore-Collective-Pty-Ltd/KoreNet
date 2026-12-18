# White Paper — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | White Paper — DEPENDENCY GRAPH |
| **Document ID** | AFRA-03-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `03_WhitePaper` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, 6, 8, 9.3 |
| **Owner** | Programme Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N03
    N00["00 Programme Governance"] --> N03["03 White Paper"]
    N01["01 Founding Documents"] --> N03["03 White Paper"]
    N02["02 Strategy"] --> N03["03 White Paper"]
    N03["03 White Paper"] --> N04["04 AFRA Bible"]
    N03["03 White Paper"] --> N07["07 Prospectus"]
    N03["03 White Paper"] --> N24["24 Presentations"]
    N03["03 White Paper"] --> N25["25 Investor Relations"]
    N03["03 White Paper"] --> N33["33 Research"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents
- [`02_Strategy`](../02_Strategy/README.md) — Strategy

## Downstream (affected by changes here)

- [`04_Bible`](../04_Bible/README.md) — AFRA Bible
- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`24_Presentations`](../24_Presentations/README.md) — Presentations
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`33_Research`](../33_Research/README.md) — Research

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
