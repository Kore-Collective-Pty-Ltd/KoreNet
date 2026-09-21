# Housing — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Housing — DOCUMENT MAP |
| **Document ID** | AFRA-14-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `14_Housing` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.4, 7 |
| **Owner** | Housing Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.4, 7.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D14[Housing]
    D14 --> X0[HOUSING_STRATEGY.md]
    D14 --> X1[DESIGN_STANDARD.md]
    D14 --> X2[LAND_AND_TITLE_POLICY.md]
    D14 --> X3[TENURE_FRAMEWORK.md]
    D14 --> X4[HABITABILITY_STANDARD.md]
    D14 --> X5[RESETTLEMENT_POLICY.md]
```

## Upstream flow

```mermaid
flowchart LR
    D14[Housing] --> |consumes| U00[Programme Governance]
    D14[Housing] --> |consumes| U02[Strategy]
    D14[Housing] --> |consumes| U13[Infrastructure]
```

## Downstream flow

```mermaid
flowchart LR
    W26[Country Proposals] --> |consumes| D14[Housing]
    W27[Provincial Models] --> |consumes| D14[Housing]
    W31[Legal] --> |consumes| D14[Housing]
    W35[Dashboards] --> |consumes| D14[Housing]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `HOUSING_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `DESIGN_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `LAND_AND_TITLE_POLICY.md` | Charter, upstream directories | Downstream directories |
| `TENURE_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |
| `HABITABILITY_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `RESETTLEMENT_POLICY.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
