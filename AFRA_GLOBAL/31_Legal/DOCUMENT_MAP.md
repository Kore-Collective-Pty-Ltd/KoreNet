# Legal — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Legal — DOCUMENT MAP |
| **Document ID** | AFRA-31-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `31_Legal` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2.4, 3.5, 5.2, App B |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2.4, 3.5, 5.2, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D31[Legal]
    D31 --> X0[LEGAL_STRUCTURE.md]
    D31 --> X1[ENTITY_REGISTER.md]
    D31 --> X2[CONTRACT_STANDARD.md]
    D31 --> X3[IP_POLICY.md]
    D31 --> X4[DISPUTE_MANAGEMENT.md]
    D31 --> X5[LEGAL_OPINION_REGISTER.md]
```

## Upstream flow

```mermaid
flowchart LR
    D31[Legal] --> |consumes| U00[Programme Governance]
    D31[Legal] --> |consumes| U01[Founding Documents]
    D31[Legal] --> |consumes| U05[Global Constitution]
```

## Downstream flow

```mermaid
flowchart LR
    W06[Treaties and Instruments] --> |consumes| D31[Legal]
    W07[Prospectus] --> |consumes| D31[Legal]
    W26[Country Proposals] --> |consumes| D31[Legal]
    W32[Compliance] --> |consumes| D31[Legal]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `LEGAL_STRUCTURE.md` | Charter, upstream directories | Downstream directories |
| `ENTITY_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `CONTRACT_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `IP_POLICY.md` | Charter, upstream directories | Downstream directories |
| `DISPUTE_MANAGEMENT.md` | Charter, upstream directories | Downstream directories |
| `LEGAL_OPINION_REGISTER.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
