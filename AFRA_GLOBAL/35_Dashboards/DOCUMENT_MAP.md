# Dashboards — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Dashboards — DOCUMENT MAP |
| **Document ID** | AFRA-35-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `35_Dashboards` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 9.2 |
| **Owner** | Data Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 9.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D35[Dashboards]
    D35 --> X0[DASHBOARD_ARCHITECTURE.md]
    D35 --> X1[METRIC_DICTIONARY.md]
    D35 --> X2[EXECUTIVE_DASHBOARD.md]
    D35 --> X3[PUBLIC_TRANSPARENCY_DASHBOARD.md]
    D35 --> X4[DATA_FRESHNESS_STANDARD.md]
```

## Upstream flow

```mermaid
flowchart LR
    D35[Dashboards] --> |consumes| U00[Programme Governance]
    D35[Dashboards] --> |consumes| U34[Data]
    D35[Dashboards] --> |consumes| U35[Dashboards]
```

## Downstream flow

```mermaid
flowchart LR
    W09[Operational Governance] --> |consumes| D35[Dashboards]
    W25[Investor Relations] --> |consumes| D35[Dashboards]
    W29[Operations] --> |consumes| D35[Dashboards]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `DASHBOARD_ARCHITECTURE.md` | Charter, upstream directories | Downstream directories |
| `METRIC_DICTIONARY.md` | Charter, upstream directories | Downstream directories |
| `EXECUTIVE_DASHBOARD.md` | Charter, upstream directories | Downstream directories |
| `PUBLIC_TRANSPARENCY_DASHBOARD.md` | Charter, upstream directories | Downstream directories |
| `DATA_FRESHNESS_STANDARD.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
