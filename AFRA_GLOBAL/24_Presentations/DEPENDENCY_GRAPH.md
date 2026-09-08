# Presentations — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Presentations — DEPENDENCY GRAPH |
| **Document ID** | AFRA-24-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `24_Presentations` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, 9.2, 9.3, App B |
| **Owner** | Communications Director |
| **Assurance** | Finance Director |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N24
    N00["00 Programme Governance"] --> N24["24 Presentations"]
    N03["03 White Paper"] --> N24["24 Presentations"]
    N08["08 Financial Models"] --> N24["24 Presentations"]
    N18["18 Atlas"] --> N24["24 Presentations"]
    N20["20 Brand System"] --> N24["24 Presentations"]
    N24["24 Presentations"] --> N22["22 Launch"]
    N24["24 Presentations"] --> N25["25 Investor Relations"]
    N24["24 Presentations"] --> N26["26 Country Proposals"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`03_WhitePaper`](../03_WhitePaper/README.md) — White Paper
- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
- [`20_Brand`](../20_Brand/README.md) — Brand System

## Downstream (affected by changes here)

- [`22_Launch`](../22_Launch/README.md) — Launch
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
