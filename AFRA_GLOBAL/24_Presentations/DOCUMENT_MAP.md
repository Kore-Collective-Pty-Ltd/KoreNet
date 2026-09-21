# Presentations — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Presentations — DOCUMENT MAP |
| **Document ID** | AFRA-24-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `24_Presentations` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, 9.2, 9.3, App B |
| **Owner** | Communications Director |
| **Assurance** | Finance Director |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, 9.2, 9.3, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D24[Presentations]
    D24 --> X0[GLOBAL_LAUNCH_DECK.md]
    D24 --> X1[INVESTOR_DECK.md]
    D24 --> X2[GOVERNMENT_DECK.md]
    D24 --> X3[HEALTHCARE_DECK.md]
    D24 --> X4[EDUCATION_DECK.md]
    D24 --> X5[ATLAS_DECK.md]
    D24 --> X6[BRAND_DECK.md]
    D24 --> X7[ENDOWMENT_DECK.md]
    D24 --> X8[DECK_STANDARD.md]
```

## Upstream flow

```mermaid
flowchart LR
    D24[Presentations] --> |consumes| U00[Programme Governance]
    D24[Presentations] --> |consumes| U03[White Paper]
    D24[Presentations] --> |consumes| U08[Financial Models]
    D24[Presentations] --> |consumes| U18[Atlas]
    D24[Presentations] --> |consumes| U20[Brand System]
```

## Downstream flow

```mermaid
flowchart LR
    W22[Launch] --> |consumes| D24[Presentations]
    W25[Investor Relations] --> |consumes| D24[Presentations]
    W26[Country Proposals] --> |consumes| D24[Presentations]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `GLOBAL_LAUNCH_DECK.md` | Charter, upstream directories | Downstream directories |
| `INVESTOR_DECK.md` | Charter, upstream directories | Downstream directories |
| `GOVERNMENT_DECK.md` | Charter, upstream directories | Downstream directories |
| `HEALTHCARE_DECK.md` | Charter, upstream directories | Downstream directories |
| `EDUCATION_DECK.md` | Charter, upstream directories | Downstream directories |
| `ATLAS_DECK.md` | Charter, upstream directories | Downstream directories |
| `BRAND_DECK.md` | Charter, upstream directories | Downstream directories |
| `ENDOWMENT_DECK.md` | Charter, upstream directories | Downstream directories |
| `DECK_STANDARD.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
