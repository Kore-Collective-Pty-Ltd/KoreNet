# Launch — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Launch — DOCUMENT MAP |
| **Document ID** | AFRA-22-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `22_Launch` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 7, 9.2, App B |
| **Owner** | Programme Director |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 7, 9.2, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D22[Launch]
    D22 --> X0[GLOBAL_LAUNCH_PLAN.md]
    D22 --> X1[LAUNCH_READINESS_GATES.md]
    D22 --> X2[MEDIA_BRIEFING.md]
    D22 --> X3[PRESS_RELEASE.md]
    D22 --> X4[FAQ.md]
    D22 --> X5[VIDEO_SCRIPT.md]
    D22 --> X6[DOCUMENTARY_SCRIPT.md]
```

## Upstream flow

```mermaid
flowchart LR
    D22[Launch] --> |consumes| U00[Programme Governance]
    D22[Launch] --> |consumes| U02[Strategy]
    D22[Launch] --> |consumes| U20[Brand System]
    D22[Launch] --> |consumes| U21[Media]
```

## Downstream flow

```mermaid
flowchart LR
    W23[Speeches] --> |consumes| D22[Launch]
    W24[Presentations] --> |consumes| D22[Launch]
    W25[Investor Relations] --> |consumes| D22[Launch]
    W26[Country Proposals] --> |consumes| D22[Launch]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `GLOBAL_LAUNCH_PLAN.md` | Charter, upstream directories | Downstream directories |
| `LAUNCH_READINESS_GATES.md` | Charter, upstream directories | Downstream directories |
| `MEDIA_BRIEFING.md` | Charter, upstream directories | Downstream directories |
| `PRESS_RELEASE.md` | Charter, upstream directories | Downstream directories |
| `FAQ.md` | Charter, upstream directories | Downstream directories |
| `VIDEO_SCRIPT.md` | Charter, upstream directories | Downstream directories |
| `DOCUMENTARY_SCRIPT.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
