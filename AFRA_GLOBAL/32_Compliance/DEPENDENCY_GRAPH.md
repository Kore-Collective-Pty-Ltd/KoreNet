# Compliance — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Compliance — DEPENDENCY GRAPH |
| **Document ID** | AFRA-32-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `32_Compliance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 5.2, 7.1, App B |
| **Owner** | Chief Compliance Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N32
    N00["00 Programme Governance"] --> N32["32 Compliance"]
    N30["30 Policies"] --> N32["32 Compliance"]
    N31["31 Legal"] --> N32["32 Compliance"]
    N32["32 Compliance"] --> N07["07 Prospectus"]
    N32["32 Compliance"] --> N12["12 Economic Development"]
    N32["32 Compliance"] --> N16["16 Digital Transformation"]
    N32["32 Compliance"] --> N25["25 Investor Relations"]
    N32["32 Compliance"] --> N26["26 Country Proposals"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`30_Policies`](../30_Policies/README.md) — Policies
- [`31_Legal`](../31_Legal/README.md) — Legal

## Downstream (affected by changes here)

- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`16_Digital_Transformation`](../16_Digital_Transformation/README.md) — Digital Transformation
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
