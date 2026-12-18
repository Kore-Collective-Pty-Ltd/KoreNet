# Infrastructure — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Infrastructure — DOCUMENT MAP |
| **Document ID** | AFRA-13-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `13_Infrastructure` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.4, 7, 8.2 |
| **Owner** | Infrastructure Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.4, 7, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D13[Infrastructure]
    D13 --> X0[INFRASTRUCTURE_STRATEGY.md]
    D13 --> X1[PROJECT_STANDARD.md]
    D13 --> X2[PROCUREMENT_POLICY.md]
    D13 --> X3[ESIA_STANDARD.md]
    D13 --> X4[ASSET_REGISTER_STANDARD.md]
    D13 --> X5[LIFECYCLE_FUNDING.md]
```

## Upstream flow

```mermaid
flowchart LR
    D13[Infrastructure] --> |consumes| U00[Programme Governance]
    D13[Infrastructure] --> |consumes| U02[Strategy]
    D13[Infrastructure] --> |consumes| U08[Financial Models]
```

## Downstream flow

```mermaid
flowchart LR
    W14[Housing] --> |consumes| D13[Infrastructure]
    W15[Agriculture and Food Security] --> |consumes| D13[Infrastructure]
    W17[Climate and Environment] --> |consumes| D13[Infrastructure]
    W26[Country Proposals] --> |consumes| D13[Infrastructure]
    W27[Provincial Models] --> |consumes| D13[Infrastructure]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `INFRASTRUCTURE_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `PROJECT_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `PROCUREMENT_POLICY.md` | Charter, upstream directories | Downstream directories |
| `ESIA_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `ASSET_REGISTER_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `LIFECYCLE_FUNDING.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
