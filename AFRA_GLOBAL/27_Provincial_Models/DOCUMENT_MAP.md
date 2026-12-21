# Provincial Models — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Provincial Models — DOCUMENT MAP |
| **Document ID** | AFRA-27-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `27_Provincial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 7.2, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 7.2, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D27[Provincial Models]
    D27 --> X0[PROVINCIAL_MODEL_TEMPLATE.md]
    D27 --> X1[PROVINCIAL_ELIGIBILITY_ASSESSMENT.md]
    D27 --> X2[DELIVERY_PARTNER_STANDARD.md]
    D27 --> X3[LOCAL_BASELINE_STANDARD.md]
    D27 --> X4[PROVINCIAL_MONITORING.md]
```

## Upstream flow

```mermaid
flowchart LR
    D27[Provincial Models] --> |consumes| U00[Programme Governance]
    D27[Provincial Models] --> |consumes| U18[Atlas]
    D27[Provincial Models] --> |consumes| U19[Geographic Information Systems]
    D27[Provincial Models] --> |consumes| U26[Country Proposals]
```

## Downstream flow

```mermaid
flowchart LR
    W10[Healthcare] --> |consumes| D27[Provincial Models]
    W11[Education] --> |consumes| D27[Provincial Models]
    W12[Economic Development] --> |consumes| D27[Provincial Models]
    W14[Housing] --> |consumes| D27[Provincial Models]
    W35[Dashboards] --> |consumes| D27[Provincial Models]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `PROVINCIAL_MODEL_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `PROVINCIAL_ELIGIBILITY_ASSESSMENT.md` | Charter, upstream directories | Downstream directories |
| `DELIVERY_PARTNER_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `LOCAL_BASELINE_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `PROVINCIAL_MONITORING.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
