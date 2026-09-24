# Healthcare — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Healthcare — DOCUMENT MAP |
| **Document ID** | AFRA-10-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `10_Healthcare` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.2, 7, 8.2 |
| **Owner** | Health Director |
| **Assurance** | Clinical Governance Committee |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.2, 7, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D10[Healthcare]
    D10 --> X0[HEALTHCARE_STRATEGY.md]
    D10 --> X1[SERVICE_MODEL.md]
    D10 --> X2[PROVIDER_STANDARD.md]
    D10 --> X3[CLINICAL_GOVERNANCE.md]
    D10 --> X4[HEALTH_DATA_POLICY.md]
    D10 --> X5[OUTCOME_FRAMEWORK.md]
```

## Upstream flow

```mermaid
flowchart LR
    D10[Healthcare] --> |consumes| U00[Programme Governance]
    D10[Healthcare] --> |consumes| U02[Strategy]
    D10[Healthcare] --> |consumes| U05[Global Constitution]
```

## Downstream flow

```mermaid
flowchart LR
    W24[Presentations] --> |consumes| D10[Healthcare]
    W26[Country Proposals] --> |consumes| D10[Healthcare]
    W27[Provincial Models] --> |consumes| D10[Healthcare]
    W32[Compliance] --> |consumes| D10[Healthcare]
    W35[Dashboards] --> |consumes| D10[Healthcare]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `HEALTHCARE_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `SERVICE_MODEL.md` | Charter, upstream directories | Downstream directories |
| `PROVIDER_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `CLINICAL_GOVERNANCE.md` | Charter, upstream directories | Downstream directories |
| `HEALTH_DATA_POLICY.md` | Charter, upstream directories | Downstream directories |
| `OUTCOME_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
