# Operational Governance — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Operational Governance — DOCUMENT MAP |
| **Document ID** | AFRA-09-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `09_Governance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 5, 8, 10 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 5, 8, 10.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D09[Operational Governance]
    D09 --> X0[COMMITTEE_STRUCTURE.md]
    D09 --> X1[DELEGATED_AUTHORITY_MATRIX.md]
    D09 --> X2[CONFLICT_OF_INTEREST_REGISTER.md]
    D09 --> X3[MEETING_STANDARD.md]
    D09 --> X4[ESCALATION_PROCEDURE.md]
    D09 --> X5[BOARD_CALENDAR.md]
```

## Upstream flow

```mermaid
flowchart LR
    D09[Operational Governance] --> |consumes| U00[Programme Governance]
    D09[Operational Governance] --> |consumes| U05[Global Constitution]
```

## Downstream flow

```mermaid
flowchart LR
    W25[Investor Relations] --> |consumes| D09[Operational Governance]
    W29[Operations] --> |consumes| D09[Operational Governance]
    W30[Policies] --> |consumes| D09[Operational Governance]
    W32[Compliance] --> |consumes| D09[Operational Governance]
    W35[Dashboards] --> |consumes| D09[Operational Governance]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `COMMITTEE_STRUCTURE.md` | Charter, upstream directories | Downstream directories |
| `DELEGATED_AUTHORITY_MATRIX.md` | Charter, upstream directories | Downstream directories |
| `CONFLICT_OF_INTEREST_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `MEETING_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `ESCALATION_PROCEDURE.md` | Charter, upstream directories | Downstream directories |
| `BOARD_CALENDAR.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
