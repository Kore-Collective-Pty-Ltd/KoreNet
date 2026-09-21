# White Paper — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | White Paper — DOCUMENT MAP |
| **Document ID** | AFRA-03-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `03_WhitePaper` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, 6, 8, 9.3 |
| **Owner** | Programme Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4, 6, 8, 9.3.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D03[White Paper]
    D03 --> X0[AFRA_GLOBAL_WHITEPAPER.md]
    D03 --> X1[WHITEPAPER_EVIDENCE_REGISTER.md]
    D03 --> X2[WHITEPAPER_PEER_REVIEW.md]
```

## Upstream flow

```mermaid
flowchart LR
    D03[White Paper] --> |consumes| U00[Programme Governance]
    D03[White Paper] --> |consumes| U01[Founding Documents]
    D03[White Paper] --> |consumes| U02[Strategy]
```

## Downstream flow

```mermaid
flowchart LR
    W04[AFRA Bible] --> |consumes| D03[White Paper]
    W07[Prospectus] --> |consumes| D03[White Paper]
    W24[Presentations] --> |consumes| D03[White Paper]
    W25[Investor Relations] --> |consumes| D03[White Paper]
    W33[Research] --> |consumes| D03[White Paper]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `AFRA_GLOBAL_WHITEPAPER.md` | Charter, upstream directories | Downstream directories |
| `WHITEPAPER_EVIDENCE_REGISTER.md` | Charter, upstream directories | Downstream directories |
| `WHITEPAPER_PEER_REVIEW.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
