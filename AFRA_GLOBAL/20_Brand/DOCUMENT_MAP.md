# Brand System — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Brand System — DOCUMENT MAP |
| **Document ID** | AFRA-20-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `20_Brand` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, 9.3 |
| **Owner** | Brand Director |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, 9.3.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D20[Brand System]
    D20 --> X0[KORENATION_BRAND_GUIDE.md]
    D20 --> X1[AFRA_BRAND_GUIDE.md]
    D20 --> X2[BENJII_BRAND_GUIDE.md]
    D20 --> X3[NOMFC_BRAND_GUIDE.md]
    D20 --> X4[BRAND_ARCHITECTURE.md]
    D20 --> X5[ACCESSIBILITY_STANDARD.md]
    D20 --> X6[TEMPLATE_LIBRARY.md]
```

## Upstream flow

```mermaid
flowchart LR
    D20[Brand System] --> |consumes| U00[Programme Governance]
    D20[Brand System] --> |consumes| U01[Founding Documents]
```

## Downstream flow

```mermaid
flowchart LR
    W04[AFRA Bible] --> |consumes| D20[Brand System]
    W21[Media] --> |consumes| D20[Brand System]
    W22[Launch] --> |consumes| D20[Brand System]
    W23[Speeches] --> |consumes| D20[Brand System]
    W24[Presentations] --> |consumes| D20[Brand System]
    W25[Investor Relations] --> |consumes| D20[Brand System]
    W35[Dashboards] --> |consumes| D20[Brand System]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `KORENATION_BRAND_GUIDE.md` | Charter, upstream directories | Downstream directories |
| `AFRA_BRAND_GUIDE.md` | Charter, upstream directories | Downstream directories |
| `BENJII_BRAND_GUIDE.md` | Charter, upstream directories | Downstream directories |
| `NOMFC_BRAND_GUIDE.md` | Charter, upstream directories | Downstream directories |
| `BRAND_ARCHITECTURE.md` | Charter, upstream directories | Downstream directories |
| `ACCESSIBILITY_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `TEMPLATE_LIBRARY.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
