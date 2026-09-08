# Treaties and Instruments — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Treaties and Instruments — DOCUMENT MAP |
| **Document ID** | AFRA-06-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `06_Treaties` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 5.2, 7 |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 5.2, 7.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D06[Treaties and Instruments]
    D06 --> X0[TREATY_FRAMEWORK.md]
    D06 --> X1[COUNTRY_ACCESSION_TEMPLATE.md]
    D06 --> X2[PROVINCIAL_AGREEMENT_TEMPLATE.md]
    D06 --> X3[INSTITUTIONAL_MOU_TEMPLATE.md]
    D06 --> X4[RATIFICATION_PROCEDURE.md]
    D06 --> X5[DEPOSITARY_REGISTER.md]
```

## Upstream flow

```mermaid
flowchart LR
    D06[Treaties and Instruments] --> |consumes| U00[Programme Governance]
    D06[Treaties and Instruments] --> |consumes| U05[Global Constitution]
    D06[Treaties and Instruments] --> |consumes| U31[Legal]
```

## Downstream flow

```mermaid
flowchart LR
    W26[Country Proposals] --> |consumes| D06[Treaties and Instruments]
    W27[Provincial Models] --> |consumes| D06[Treaties and Instruments]
    W32[Compliance] --> |consumes| D06[Treaties and Instruments]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `TREATY_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |
| `COUNTRY_ACCESSION_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `PROVINCIAL_AGREEMENT_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `INSTITUTIONAL_MOU_TEMPLATE.md` | Charter, upstream directories | Downstream directories |
| `RATIFICATION_PROCEDURE.md` | Charter, upstream directories | Downstream directories |
| `DEPOSITARY_REGISTER.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
