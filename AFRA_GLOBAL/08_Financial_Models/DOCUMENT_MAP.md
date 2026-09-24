# Financial Models — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Financial Models — DOCUMENT MAP |
| **Document ID** | AFRA-08-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `08_Financial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 |
| **Owner** | Finance Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D08[Financial Models]
    D08 --> X0[GLOBAL_MODEL.md]
    D08 --> X1[AFRICA_MODEL.md]
    D08 --> X2[ASIA_MODEL.md]
    D08 --> X3[EUROPE_MODEL.md]
    D08 --> X4[AMERICAS_MODEL.md]
    D08 --> X5[OCEANIA_MODEL.md]
    D08 --> X6[MIDDLE_EAST_MODEL.md]
    D08 --> X7[COUNTRY_MODEL_TEMPLATE.md]
    D08 --> X8[PROVINCIAL_MODEL_TEMPLATE.md]
    D08 --> X9[CITY_MODEL_TEMPLATE.md]
    D08 --> X10[DISTRICT_MODEL_TEMPLATE.md]
    D08 --> X11[COMMUNITY_MODEL_TEMPLATE.md]
    D08 --> X12[BENJII_GLOBAL_ENDOWMENT.md]
    D08 --> X13[MODEL_GOVERNANCE.md]
    D08 --> X14[STRESS_TEST_LIBRARY.md]
```

## Upstream flow

```mermaid
flowchart LR
    D08[Financial Models] --> |consumes| U00[Programme Governance]
    D08[Financial Models] --> |consumes| U02[Strategy]
    D08[Financial Models] --> |consumes| U34[Data]
```

## Downstream flow

```mermaid
flowchart LR
    W07[Prospectus] --> |consumes| D08[Financial Models]
    W12[Economic Development] --> |consumes| D08[Financial Models]
    W25[Investor Relations] --> |consumes| D08[Financial Models]
    W26[Country Proposals] --> |consumes| D08[Financial Models]
    W27[Provincial Models] --> |consumes| D08[Financial Models]
    W35[Dashboards] --> |consumes| D08[Financial Models]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `GLOBAL_MODEL.md` | Charter, upstream directories | Downstream directories |
| `AFRICA_MODEL.md` | Charter, upstream directories | Downstream directories |
| `ASIA_MODEL.md` | Charter, upstream directories | Downstream directories |
| `EUROPE_MODEL.md` | Charter, upstream directories | Downstream directories |
| `AMERICAS_MODEL.md` | Charter, upstream directories | Downstream directories |
| `OCEANIA_MODEL.md` | Charter, upstream directories | Downstream directories |
| `MIDDLE_EAST_MODEL.md` | Charter, upstream directories | Downstream directories |
| `COUNTRY_MODEL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `PROVINCIAL_MODEL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `CITY_MODEL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `DISTRICT_MODEL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `COMMUNITY_MODEL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `BENJII_GLOBAL_ENDOWMENT.md` | Charter, upstream directories | Downstream directories |
| `MODEL_GOVERNANCE.md` | Charter, upstream directories | Downstream directories |
| `STRESS_TEST_LIBRARY.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
