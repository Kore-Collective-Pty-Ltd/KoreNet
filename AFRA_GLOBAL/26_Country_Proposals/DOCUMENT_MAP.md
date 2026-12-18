# Country Proposals — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Country Proposals — DOCUMENT MAP |
| **Document ID** | AFRA-26-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `26_Country_Proposals` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7.1, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7.1, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D26[Country Proposals]
    D26 --> X0[COUNTRY_PROPOSAL_TEMPLATE.md]
    D26 --> X1[COUNTRY_ELIGIBILITY_ASSESSMENT.md]
    D26 --> X2[GOVERNMENT_ENGAGEMENT_PROTOCOL.md]
    D26 --> X3[COUNTRY_RISK_STANDARD.md]
    D26 --> X4[COUNTRY_PIPELINE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D26[Country Proposals] --> |consumes| U00[Programme Governance]
    D26[Country Proposals] --> |consumes| U02[Strategy]
    D26[Country Proposals] --> |consumes| U06[Treaties and Instruments]
    D26[Country Proposals] --> |consumes| U08[Financial Models]
    D26[Country Proposals] --> |consumes| U18[Atlas]
```

## Downstream flow

```mermaid
flowchart LR
    W27[Provincial Models] --> |consumes| D26[Country Proposals]
    W31[Legal] --> |consumes| D26[Country Proposals]
    W32[Compliance] --> |consumes| D26[Country Proposals]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `COUNTRY_PROPOSAL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `COUNTRY_ELIGIBILITY_ASSESSMENT.md` | Charter, upstream directories | Downstream directories |
| `GOVERNMENT_ENGAGEMENT_PROTOCOL.md` | Charter, upstream directories | Downstream directories |
| `COUNTRY_RISK_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `COUNTRY_PIPELINE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
