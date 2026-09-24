# Global Constitution — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Global Constitution — DEPENDENCY GRAPH |
| **Document ID** | AFRA-05-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `05_Constitution` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 2.5, 5, 10 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N05
    N00["00 Programme Governance"] --> N05["05 Global Constitution"]
    N01["01 Founding Documents"] --> N05["05 Global Constitution"]
    N05["05 Global Constitution"] --> N06["06 Treaties and Instruments"]
    N05["05 Global Constitution"] --> N09["09 Operational Governance"]
    N05["05 Global Constitution"] --> N26["26 Country Proposals"]
    N05["05 Global Constitution"] --> N27["27 Provincial Models"]
    N05["05 Global Constitution"] --> N30["30 Policies"]
    N05["05 Global Constitution"] --> N31["31 Legal"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents

## Downstream (affected by changes here)

- [`06_Treaties`](../06_Treaties/README.md) — Treaties and Instruments
- [`09_Governance`](../09_Governance/README.md) — Operational Governance
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`30_Policies`](../30_Policies/README.md) — Policies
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
