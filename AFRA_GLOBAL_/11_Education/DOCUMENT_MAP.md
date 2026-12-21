# Education — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Education — DOCUMENT MAP |
| **Document ID** | AFRA-11-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `11_Education` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.3, 7, 8.2 |
| **Owner** | Education Director |
| **Assurance** | Safeguarding Committee |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.3, 7, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D11[Education]
    D11 --> X0[EDUCATION_STRATEGY.md]
    D11 --> X1[CURRICULUM_ALIGNMENT.md]
    D11 --> X2[ACCREDITATION_POLICY.md]
    D11 --> X3[SAFEGUARDING_POLICY.md]
    D11 --> X4[LEARNER_DATA_POLICY.md]
    D11 --> X5[OUTCOME_FRAMEWORK.md]
```

## Upstream flow

```mermaid
flowchart LR
    D11[Education] --> |consumes| U00[Programme Governance]
    D11[Education] --> |consumes| U02[Strategy]
    D11[Education] --> |consumes| U05[Global Constitution]
```

## Downstream flow

```mermaid
flowchart LR
    W24[Presentations] --> |consumes| D11[Education]
    W26[Country Proposals] --> |consumes| D11[Education]
    W27[Provincial Models] --> |consumes| D11[Education]
    W32[Compliance] --> |consumes| D11[Education]
    W35[Dashboards] --> |consumes| D11[Education]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `EDUCATION_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `CURRICULUM_ALIGNMENT.md` | Charter, upstream directories | Downstream directories |
| `ACCREDITATION_POLICY.md` | Charter, upstream directories | Downstream directories |
| `SAFEGUARDING_POLICY.md` | Charter, upstream directories | Downstream directories |
| `LEARNER_DATA_POLICY.md` | Charter, upstream directories | Downstream directories |
| `OUTCOME_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
