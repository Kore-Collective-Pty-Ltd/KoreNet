# Data — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Data — DOCUMENT MAP |
| **Document ID** | AFRA-34-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `34_Data` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D34[Data]
    D34 --> X0[DATA_GOVERNANCE.md]
    D34 --> X1[DATA_CATALOGUE.md]
    D34 --> X2[SOURCE_LICENSING.md]
    D34 --> X3[DATA_QUALITY_STANDARD.md]
    D34 --> X4[DATA_LINEAGE.md]
    D34 --> X5[DATA_RESIDENCY_POLICY.md]
    D34 --> X6[REFERENCE_DATA_STANDARD.md]
```

## Upstream flow

```mermaid
flowchart LR
    D34[Data] --> |consumes| U00[Programme Governance]
```

## Downstream flow

```mermaid
flowchart LR
    W08[Financial Models] --> |consumes| D34[Data]
    W16[Digital Transformation] --> |consumes| D34[Data]
    W18[Atlas] --> |consumes| D34[Data]
    W19[Geographic Information Systems] --> |consumes| D34[Data]
    W28[AI Operating System] --> |consumes| D34[Data]
    W33[Research] --> |consumes| D34[Data]
    W35[Dashboards] --> |consumes| D34[Data]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `DATA_GOVERNANCE.md` | Charter, upstream directories | Downstream directories |
| `DATA_CATALOGUE.md` | Charter, upstream directories | Downstream directories |
| `SOURCE_LICENSING.md` | Charter, upstream directories | Downstream directories |
| `DATA_QUALITY_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `DATA_LINEAGE.md` | Charter, upstream directories | Downstream directories |
| `DATA_RESIDENCY_POLICY.md` | Charter, upstream directories | Downstream directories |
| `REFERENCE_DATA_STANDARD.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
