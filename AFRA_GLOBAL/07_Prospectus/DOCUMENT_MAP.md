# Prospectus — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Prospectus — DOCUMENT MAP |
| **Document ID** | AFRA-07-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `07_Prospectus` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 4.1, 4.2, 8, App B |
| **Owner** | Finance Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 3, 4.1, 4.2, 8, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D07[Prospectus]
    D07 --> X0[PROSPECTUS.md]
    D07 --> X1[RISK_DISCLOSURE.md]
    D07 --> X2[USE_OF_FUNDS.md]
    D07 --> X3[OFFERING_RESTRICTIONS.md]
    D07 --> X4[SUBSCRIPTION_PROCEDURE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D07[Prospectus] --> |consumes| U00[Programme Governance]
    D07[Prospectus] --> |consumes| U02[Strategy]
    D07[Prospectus] --> |consumes| U03[White Paper]
    D07[Prospectus] --> |consumes| U08[Financial Models]
```

## Downstream flow

```mermaid
flowchart LR
    W25[Investor Relations] --> |consumes| D07[Prospectus]
    W24[Presentations] --> |consumes| D07[Prospectus]
    W31[Legal] --> |consumes| D07[Prospectus]
    W32[Compliance] --> |consumes| D07[Prospectus]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `PROSPECTUS.md` | Charter, upstream directories | Downstream directories |
| `RISK_DISCLOSURE.md` | Charter, upstream directories | Downstream directories |
| `USE_OF_FUNDS.md` | Charter, upstream directories | Downstream directories |
| `OFFERING_RESTRICTIONS.md` | Charter, upstream directories | Downstream directories |
| `SUBSCRIPTION_PROCEDURE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
