# Investor Relations — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Investor Relations — DOCUMENT MAP |
| **Document ID** | AFRA-25-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `25_Investor_Relations` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.6, 4.8, 8, App B |
| **Owner** | Finance Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.6, 4.8, 8, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D25[Investor Relations]
    D25 --> X0[IR_POLICY.md]
    D25 --> X1[REPORTING_CALENDAR.md]
    D25 --> X2[DISCLOSURE_STANDARD.md]
    D25 --> X3[INVESTOR_REGISTER.md]
    D25 --> X4[CAPITAL_CALL_PROCEDURE.md]
    D25 --> X5[MATERIAL_EVENT_PROCEDURE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D25[Investor Relations] --> |consumes| U00[Programme Governance]
    D25[Investor Relations] --> |consumes| U07[Prospectus]
    D25[Investor Relations] --> |consumes| U08[Financial Models]
    D25[Investor Relations] --> |consumes| U09[Operational Governance]
```

## Downstream flow

```mermaid
flowchart LR
    W29[Operations] --> |consumes| D25[Investor Relations]
    W32[Compliance] --> |consumes| D25[Investor Relations]
    W35[Dashboards] --> |consumes| D25[Investor Relations]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `IR_POLICY.md` | Charter, upstream directories | Downstream directories |
| `REPORTING_CALENDAR.md` | Charter, upstream directories | Downstream directories |
| `DISCLOSURE_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `INVESTOR_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `CAPITAL_CALL_PROCEDURE.md` | Charter, upstream directories | Downstream directories |
| `MATERIAL_EVENT_PROCEDURE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
