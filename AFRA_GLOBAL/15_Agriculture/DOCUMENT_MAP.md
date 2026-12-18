# Agriculture and Food Security — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Agriculture and Food Security — DOCUMENT MAP |
| **Document ID** | AFRA-15-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `15_Agriculture` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7, 8.2 |
| **Owner** | Agriculture Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D15[Agriculture and Food Security]
    D15 --> X0[FOOD_SECURITY_STRATEGY.md]
    D15 --> X1[SMALLHOLDER_PROGRAMME.md]
    D15 --> X2[INPUTS_AND_BIOSECURITY_POLICY.md]
    D15 --> X3[WATER_AND_LAND_USE.md]
    D15 --> X4[MARKET_ACCESS.md]
    D15 --> X5[NUTRITION_OUTCOMES.md]
```

## Upstream flow

```mermaid
flowchart LR
    D15[Agriculture and Food Security] --> |consumes| U00[Programme Governance]
    D15[Agriculture and Food Security] --> |consumes| U02[Strategy]
    D15[Agriculture and Food Security] --> |consumes| U13[Infrastructure]
    D15[Agriculture and Food Security] --> |consumes| U17[Climate and Environment]
```

## Downstream flow

```mermaid
flowchart LR
    W12[Economic Development] --> |consumes| D15[Agriculture and Food Security]
    W26[Country Proposals] --> |consumes| D15[Agriculture and Food Security]
    W27[Provincial Models] --> |consumes| D15[Agriculture and Food Security]
    W35[Dashboards] --> |consumes| D15[Agriculture and Food Security]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `FOOD_SECURITY_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `SMALLHOLDER_PROGRAMME.md` | Charter, upstream directories | Downstream directories |
| `INPUTS_AND_BIOSECURITY_POLICY.md` | Charter, upstream directories | Downstream directories |
| `WATER_AND_LAND_USE.md` | Charter, upstream directories | Downstream directories |
| `MARKET_ACCESS.md` | Charter, upstream directories | Downstream directories |
| `NUTRITION_OUTCOMES.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
