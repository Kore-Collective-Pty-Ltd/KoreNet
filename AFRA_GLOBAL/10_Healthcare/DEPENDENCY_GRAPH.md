# Healthcare — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Healthcare — DEPENDENCY GRAPH |
| **Document ID** | AFRA-10-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `10_Healthcare` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.2, 7, 8.2 |
| **Owner** | Health Director |
| **Assurance** | Clinical Governance Committee |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N10
    N00["00 Programme Governance"] --> N10["10 Healthcare"]
    N02["02 Strategy"] --> N10["10 Healthcare"]
    N05["05 Global Constitution"] --> N10["10 Healthcare"]
    N10["10 Healthcare"] --> N24["24 Presentations"]
    N10["10 Healthcare"] --> N26["26 Country Proposals"]
    N10["10 Healthcare"] --> N27["27 Provincial Models"]
    N10["10 Healthcare"] --> N32["32 Compliance"]
    N10["10 Healthcare"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`05_Constitution`](../05_Constitution/README.md) — Global Constitution

## Downstream (affected by changes here)

- [`24_Presentations`](../24_Presentations/README.md) — Presentations
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`32_Compliance`](../32_Compliance/README.md) — Compliance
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
