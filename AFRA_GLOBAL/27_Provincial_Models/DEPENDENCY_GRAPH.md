# Provincial Models — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Provincial Models — DEPENDENCY GRAPH |
| **Document ID** | AFRA-27-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `27_Provincial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 7.2, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N27
    N00["00 Programme Governance"] --> N27["27 Provincial Models"]
    N18["18 Atlas"] --> N27["27 Provincial Models"]
    N19["19 Geographic Information Systems"] --> N27["27 Provincial Models"]
    N26["26 Country Proposals"] --> N27["27 Provincial Models"]
    N27["27 Provincial Models"] --> N10["10 Healthcare"]
    N27["27 Provincial Models"] --> N11["11 Education"]
    N27["27 Provincial Models"] --> N12["12 Economic Development"]
    N27["27 Provincial Models"] --> N14["14 Housing"]
    N27["27 Provincial Models"] --> N35["35 Dashboards"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals

## Downstream (affected by changes here)

- [`10_Healthcare`](../10_Healthcare/README.md) — Healthcare
- [`11_Education`](../11_Education/README.md) — Education
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`14_Housing`](../14_Housing/README.md) — Housing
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
