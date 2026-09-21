# Policies — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Policies — DOCUMENT MAP |
| **Document ID** | AFRA-30-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `30_Policies` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.7, 5.1, 6 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.7, 5.1, 6.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D30[Policies]
    D30 --> X0[POLICY_REGISTER.md]
    D30 --> X1[RISK_REGISTER.md]
    D30 --> X2[CODE_OF_CONDUCT.md]
    D30 --> X3[WHISTLEBLOWING_POLICY.md]
    D30 --> X4[ANTI_FRAUD_POLICY.md]
    D30 --> X5[ANTI_BRIBERY_POLICY.md]
    D30 --> X6[SAFEGUARDING_POLICY.md]
    D30 --> X7[DATA_PROTECTION_POLICY.md]
```

## Upstream flow

```mermaid
flowchart LR
    D30[Policies] --> |consumes| U00[Programme Governance]
    D30[Policies] --> |consumes| U05[Global Constitution]
    D30[Policies] --> |consumes| U09[Operational Governance]
```

## Downstream flow

```mermaid
flowchart LR
    D30[Policies]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `POLICY_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `RISK_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `CODE_OF_CONDUCT.md` | Charter, upstream directories | Downstream directories |
| `WHISTLEBLOWING_POLICY.md` | Charter, upstream directories | Downstream directories |
| `ANTI_FRAUD_POLICY.md` | Charter, upstream directories | Downstream directories |
| `ANTI_BRIBERY_POLICY.md` | Charter, upstream directories | Downstream directories |
| `SAFEGUARDING_POLICY.md` | Charter, upstream directories | Downstream directories |
| `DATA_PROTECTION_POLICY.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
