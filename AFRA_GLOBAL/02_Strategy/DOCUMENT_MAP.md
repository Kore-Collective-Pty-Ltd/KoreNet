# Strategy — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Strategy — DOCUMENT MAP |
| **Document ID** | AFRA-02-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `02_Strategy` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2, 4, 7 |
| **Owner** | Programme Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2, 4, 7.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D02[Strategy]
    D02 --> X0[STRATEGIC_PLAN.md]
    D02 --> X1[OPERATING_MODEL.md]
    D02 --> X2[PRIORITISATION_FRAMEWORK.md]
    D02 --> X3[PARTNERSHIP_STRATEGY.md]
    D02 --> X4[STRATEGIC_OPTIONS.md]
    D02 --> X5[THEORY_OF_CHANGE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D02[Strategy] --> |consumes| U00[Programme Governance]
    D02[Strategy] --> |consumes| U01[Founding Documents]
```

## Downstream flow

```mermaid
flowchart LR
    W07[Prospectus] --> |consumes| D02[Strategy]
    W12[Economic Development] --> |consumes| D02[Strategy]
    W22[Launch] --> |consumes| D02[Strategy]
    W25[Investor Relations] --> |consumes| D02[Strategy]
    W26[Country Proposals] --> |consumes| D02[Strategy]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `STRATEGIC_PLAN.md` | Charter, upstream directories | Downstream directories |
| `OPERATING_MODEL.md` | Charter, upstream directories | Downstream directories |
| `PRIORITISATION_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |
| `PARTNERSHIP_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `STRATEGIC_OPTIONS.md` | Charter, upstream directories | Downstream directories |
| `THEORY_OF_CHANGE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
