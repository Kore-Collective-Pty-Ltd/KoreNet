# Prospectus — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Prospectus — DEPENDENCY GRAPH |
| **Document ID** | AFRA-07-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `07_Prospectus` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 4.1, 4.2, 8, App B |
| **Owner** | Finance Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N07
    N00["00 Programme Governance"] --> N07["07 Prospectus"]
    N02["02 Strategy"] --> N07["07 Prospectus"]
    N03["03 White Paper"] --> N07["07 Prospectus"]
    N08["08 Financial Models"] --> N07["07 Prospectus"]
    N07["07 Prospectus"] --> N25["25 Investor Relations"]
    N07["07 Prospectus"] --> N24["24 Presentations"]
    N07["07 Prospectus"] --> N31["31 Legal"]
    N07["07 Prospectus"] --> N32["32 Compliance"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`03_WhitePaper`](../03_WhitePaper/README.md) — White Paper
- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models

## Downstream (affected by changes here)

- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`24_Presentations`](../24_Presentations/README.md) — Presentations
- [`31_Legal`](../31_Legal/README.md) — Legal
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
