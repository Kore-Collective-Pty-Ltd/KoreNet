# Treaties and Instruments — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Treaties and Instruments — DEPENDENCY GRAPH |
| **Document ID** | AFRA-06-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `06_Treaties` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 5.2, 7 |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N06
    N00["00 Programme Governance"] --> N06["06 Treaties and Instruments"]
    N05["05 Global Constitution"] --> N06["06 Treaties and Instruments"]
    N31["31 Legal"] --> N06["06 Treaties and Instruments"]
    N06["06 Treaties and Instruments"] --> N26["26 Country Proposals"]
    N06["06 Treaties and Instruments"] --> N27["27 Provincial Models"]
    N06["06 Treaties and Instruments"] --> N32["32 Compliance"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution
- [`31_Legal`](../31_Legal/README.md) — Legal

## Downstream (affected by changes here)

- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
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
