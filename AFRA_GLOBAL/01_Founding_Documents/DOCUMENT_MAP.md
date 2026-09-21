# Founding Documents — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Founding Documents — DOCUMENT MAP |
| **Document ID** | AFRA-01-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `01_Founding_Documents` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2, 3, 5.2 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2, 3, 5.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D01[Founding Documents]
    D01 --> X0[FOUNDERS_CHARTER.md]
    D01 --> X1[FOUNDERS_DECLARATION.md]
    D01 --> X2[GLOBAL_MISSION.md]
    D01 --> X3[VISION_2050.md]
    D01 --> X4[VISION_2100.md]
    D01 --> X5[KORENATION_MANIFESTO.md]
    D01 --> X6[AFRA_FOUNDATION_DOCUMENT.md]
    D01 --> X7[NOMFC_PHILOSOPHY.md]
    D01 --> X8[UNITED_AFRICAN_KINGDOM_ROLE.md]
    D01 --> X9[KINGDOM_OF_THE_PHILIPPINE_ISLANDS_ROLE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D01[Founding Documents] --> |consumes| U00[Programme Governance]
```

## Downstream flow

```mermaid
flowchart LR
    W02[Strategy] --> |consumes| D01[Founding Documents]
    W05[Global Constitution] --> |consumes| D01[Founding Documents]
    W07[Prospectus] --> |consumes| D01[Founding Documents]
    W20[Brand System] --> |consumes| D01[Founding Documents]
    W23[Speeches] --> |consumes| D01[Founding Documents]
    W31[Legal] --> |consumes| D01[Founding Documents]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `FOUNDERS_CHARTER.md` | Charter, upstream directories | Downstream directories |
| `FOUNDERS_DECLARATION.md` | Charter, upstream directories | Downstream directories |
| `GLOBAL_MISSION.md` | Charter, upstream directories | Downstream directories |
| `VISION_2050.md` | Charter, upstream directories | Downstream directories |
| `VISION_2100.md` | Charter, upstream directories | Downstream directories |
| `KORENATION_MANIFESTO.md` | Charter, upstream directories | Downstream directories |
| `AFRA_FOUNDATION_DOCUMENT.md` | Charter, upstream directories | Downstream directories |
| `NOMFC_PHILOSOPHY.md` | Charter, upstream directories | Downstream directories |
| `UNITED_AFRICAN_KINGDOM_ROLE.md` | Charter, upstream directories | Downstream directories |
| `KINGDOM_OF_THE_PHILIPPINE_ISLANDS_ROLE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
