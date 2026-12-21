# Climate and Environment — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Climate and Environment — DOCUMENT MAP |
| **Document ID** | AFRA-17-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `17_Climate` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 7 |
| **Owner** | Sustainability Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 7.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D17[Climate and Environment]
    D17 --> X0[CLIMATE_STRATEGY.md]
    D17 --> X1[ENVIRONMENTAL_POLICY.md]
    D17 --> X2[CLIMATE_RISK_ASSESSMENT.md]
    D17 --> X3[EMISSIONS_ACCOUNTING.md]
    D17 --> X4[BIODIVERSITY_STANDARD.md]
    D17 --> X5[ENVIRONMENTAL_COMPLIANCE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D17[Climate and Environment] --> |consumes| U00[Programme Governance]
    D17[Climate and Environment] --> |consumes| U02[Strategy]
    D17[Climate and Environment] --> |consumes| U13[Infrastructure]
    D17[Climate and Environment] --> |consumes| U15[Agriculture and Food Security]
```

## Downstream flow

```mermaid
flowchart LR
    W26[Country Proposals] --> |consumes| D17[Climate and Environment]
    W27[Provincial Models] --> |consumes| D17[Climate and Environment]
    W32[Compliance] --> |consumes| D17[Climate and Environment]
    W35[Dashboards] --> |consumes| D17[Climate and Environment]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `CLIMATE_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `ENVIRONMENTAL_POLICY.md` | Charter, upstream directories | Downstream directories |
| `CLIMATE_RISK_ASSESSMENT.md` | Charter, upstream directories | Downstream directories |
| `EMISSIONS_ACCOUNTING.md` | Charter, upstream directories | Downstream directories |
| `BIODIVERSITY_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `ENVIRONMENTAL_COMPLIANCE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
