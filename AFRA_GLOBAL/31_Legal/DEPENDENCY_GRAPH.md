# Legal — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Legal — DEPENDENCY GRAPH |
| **Document ID** | AFRA-31-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `31_Legal` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2.4, 3.5, 5.2, App B |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N31
    N00["00 Programme Governance"] --> N31["31 Legal"]
    N01["01 Founding Documents"] --> N31["31 Legal"]
    N05["05 Global Constitution"] --> N31["31 Legal"]
    N31["31 Legal"] --> N06["06 Treaties and Instruments"]
    N31["31 Legal"] --> N07["07 Prospectus"]
    N31["31 Legal"] --> N26["26 Country Proposals"]
    N31["31 Legal"] --> N32["32 Compliance"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution

## Downstream (affected by changes here)

- [`06_Treaties`](../06_Treaties/README.md) — Treaties and Instruments
- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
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
