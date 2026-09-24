# Compliance — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Compliance — DOCUMENT MAP |
| **Document ID** | AFRA-32-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `32_Compliance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 5.2, 7.1, App B |
| **Owner** | Chief Compliance Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 5.2, 7.1, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D32[Compliance]
    D32 --> X0[COMPLIANCE_FRAMEWORK.md]
    D32 --> X1[REGULATORY_MAP.md]
    D32 --> X2[LICENSING_REGISTER.md]
    D32 --> X3[AML_CFT_POLICY.md]
    D32 --> X4[SANCTIONS_POLICY.md]
    D32 --> X5[DATA_PROTECTION_COMPLIANCE.md]
    D32 --> X6[REGULATORY_REPORTING.md]
```

## Upstream flow

```mermaid
flowchart LR
    D32[Compliance] --> |consumes| U00[Programme Governance]
    D32[Compliance] --> |consumes| U30[Policies]
    D32[Compliance] --> |consumes| U31[Legal]
```

## Downstream flow

```mermaid
flowchart LR
    W07[Prospectus] --> |consumes| D32[Compliance]
    W12[Economic Development] --> |consumes| D32[Compliance]
    W16[Digital Transformation] --> |consumes| D32[Compliance]
    W25[Investor Relations] --> |consumes| D32[Compliance]
    W26[Country Proposals] --> |consumes| D32[Compliance]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `COMPLIANCE_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |
| `REGULATORY_MAP.md` | Charter, upstream directories | Downstream directories |
| `LICENSING_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `AML_CFT_POLICY.md` | Charter, upstream directories | Downstream directories |
| `SANCTIONS_POLICY.md` | Charter, upstream directories | Downstream directories |
| `DATA_PROTECTION_COMPLIANCE.md` | Charter, upstream directories | Downstream directories |
| `REGULATORY_REPORTING.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
