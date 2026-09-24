# Country Proposals — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Country Proposals — DEPENDENCY GRAPH |
| **Document ID** | AFRA-26-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `26_Country_Proposals` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7.1, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N26
    N00["00 Programme Governance"] --> N26["26 Country Proposals"]
    N02["02 Strategy"] --> N26["26 Country Proposals"]
    N06["06 Treaties and Instruments"] --> N26["26 Country Proposals"]
    N08["08 Financial Models"] --> N26["26 Country Proposals"]
    N18["18 Atlas"] --> N26["26 Country Proposals"]
    N26["26 Country Proposals"] --> N27["27 Provincial Models"]
    N26["26 Country Proposals"] --> N31["31 Legal"]
    N26["26 Country Proposals"] --> N32["32 Compliance"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`06_Treaties`](../06_Treaties/README.md) — Treaties and Instruments
- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`18_Atlas`](../18_Atlas/README.md) — Atlas

## Downstream (affected by changes here)

- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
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
