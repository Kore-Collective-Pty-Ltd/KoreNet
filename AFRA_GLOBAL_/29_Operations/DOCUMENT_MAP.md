# Operations — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Operations — DOCUMENT MAP |
| **Document ID** | AFRA-29-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `29_Operations` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 3, 4.8, 6 |
| **Owner** | Chief Operating Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 3, 4.8, 6.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D29[Operations]
    D29 --> X0[OPERATIONS_MANUAL.md]
    D29 --> X1[SERVICE_LEVELS.md]
    D29 --> X2[INCIDENT_MANAGEMENT.md]
    D29 --> X3[WORKFORCE_POLICY.md]
    D29 --> X4[BUSINESS_CONTINUITY.md]
    D29 --> X5[SUPPLIER_MANAGEMENT.md]
```

## Upstream flow

```mermaid
flowchart LR
    D29[Operations] --> |consumes| U00[Programme Governance]
    D29[Operations] --> |consumes| U02[Strategy]
    D29[Operations] --> |consumes| U09[Operational Governance]
```

## Downstream flow

```mermaid
flowchart LR
    W10[Healthcare] --> |consumes| D29[Operations]
    W11[Education] --> |consumes| D29[Operations]
    W12[Economic Development] --> |consumes| D29[Operations]
    W13[Infrastructure] --> |consumes| D29[Operations]
    W14[Housing] --> |consumes| D29[Operations]
    W15[Agriculture and Food Security] --> |consumes| D29[Operations]
    W35[Dashboards] --> |consumes| D29[Operations]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `OPERATIONS_MANUAL.md` | Charter, upstream directories | Downstream directories |
| `SERVICE_LEVELS.md` | Charter, upstream directories | Downstream directories |
| `INCIDENT_MANAGEMENT.md` | Charter, upstream directories | Downstream directories |
| `WORKFORCE_POLICY.md` | Charter, upstream directories | Downstream directories |
| `BUSINESS_CONTINUITY.md` | Charter, upstream directories | Downstream directories |
| `SUPPLIER_MANAGEMENT.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
