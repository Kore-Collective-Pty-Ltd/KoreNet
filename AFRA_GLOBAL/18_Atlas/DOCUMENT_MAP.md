# Atlas — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Atlas — DOCUMENT MAP |
| **Document ID** | AFRA-18-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `18_Atlas` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 9.1.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D18[Atlas]
    D18 --> X0[GLOBAL_ATLAS.md]
    D18 --> X1[AFRICA_ATLAS.md]
    D18 --> X2[ASIA_ATLAS.md]
    D18 --> X3[EUROPE_ATLAS.md]
    D18 --> X4[AMERICAS_ATLAS.md]
    D18 --> X5[OCEANIA_ATLAS.md]
    D18 --> X6[MIDDLE_EAST_ATLAS.md]
    D18 --> X7[ATLAS_DATA_STANDARD.md]
    D18 --> X8[SOURCE_LICENCE_REGISTER.md]
```

## Upstream flow

```mermaid
flowchart LR
    D18[Atlas] --> |consumes| U00[Programme Governance]
    D18[Atlas] --> |consumes| U19[Geographic Information Systems]
    D18[Atlas] --> |consumes| U34[Data]
```

## Downstream flow

```mermaid
flowchart LR
    W08[Financial Models] --> |consumes| D18[Atlas]
    W24[Presentations] --> |consumes| D18[Atlas]
    W26[Country Proposals] --> |consumes| D18[Atlas]
    W27[Provincial Models] --> |consumes| D18[Atlas]
    W35[Dashboards] --> |consumes| D18[Atlas]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `GLOBAL_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `AFRICA_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `ASIA_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `EUROPE_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `AMERICAS_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `OCEANIA_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `MIDDLE_EAST_ATLAS.md` | Charter, upstream directories | Downstream directories |
| `ATLAS_DATA_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `SOURCE_LICENCE_REGISTER.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
