# Global Constitution — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Global Constitution — DOCUMENT MAP |
| **Document ID** | AFRA-05-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `05_Constitution` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 2.5, 5, 10 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 2.5, 5, 10.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D05[Global Constitution]
    D05 --> X0[GLOBAL_CONSTITUTION.md]
    D05 --> X1[GOVERNANCE_BRANCHES.md]
    D05 --> X2[VOTING_SYSTEM.md]
    D05 --> X3[REPRESENTATION_MODEL.md]
    D05 --> X4[JUDICIAL_FRAMEWORK.md]
    D05 --> X5[AMENDMENT_PROCESS.md]
```

## Upstream flow

```mermaid
flowchart LR
    D05[Global Constitution] --> |consumes| U00[Programme Governance]
    D05[Global Constitution] --> |consumes| U01[Founding Documents]
```

## Downstream flow

```mermaid
flowchart LR
    W06[Treaties and Instruments] --> |consumes| D05[Global Constitution]
    W09[Operational Governance] --> |consumes| D05[Global Constitution]
    W26[Country Proposals] --> |consumes| D05[Global Constitution]
    W27[Provincial Models] --> |consumes| D05[Global Constitution]
    W30[Policies] --> |consumes| D05[Global Constitution]
    W31[Legal] --> |consumes| D05[Global Constitution]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `GLOBAL_CONSTITUTION.md` | Charter, upstream directories | Downstream directories |
| `GOVERNANCE_BRANCHES.md` | Charter, upstream directories | Downstream directories |
| `VOTING_SYSTEM.md` | Charter, upstream directories | Downstream directories |
| `REPRESENTATION_MODEL.md` | Charter, upstream directories | Downstream directories |
| `JUDICIAL_FRAMEWORK.md` | Charter, upstream directories | Downstream directories |
| `AMENDMENT_PROCESS.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
