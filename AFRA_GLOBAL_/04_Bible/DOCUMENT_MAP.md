# AFRA Bible — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | AFRA Bible — DOCUMENT MAP |
| **Document ID** | AFRA-04-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `04_Bible` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, 9.3 |
| **Owner** | Editorial Director |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, 9.3.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D04[AFRA Bible]
    D04 --> X0[AFRA_BIBLE.md]
    D04 --> X1[BIBLE_EDITORIAL_STANDARD.md]
    D04 --> X2[BIBLE_PRODUCTION_SPEC.md]
```

## Upstream flow

```mermaid
flowchart LR
    D04[AFRA Bible] --> |consumes| U00[Programme Governance]
    D04[AFRA Bible] --> |consumes| U01[Founding Documents]
    D04[AFRA Bible] --> |consumes| U03[White Paper]
```

## Downstream flow

```mermaid
flowchart LR
    W20[Brand System] --> |consumes| D04[AFRA Bible]
    W21[Media] --> |consumes| D04[AFRA Bible]
    W24[Presentations] --> |consumes| D04[AFRA Bible]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `AFRA_BIBLE.md` | Charter, upstream directories | Downstream directories |
| `BIBLE_EDITORIAL_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `BIBLE_PRODUCTION_SPEC.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
