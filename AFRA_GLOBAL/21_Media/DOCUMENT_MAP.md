# Media — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Media — DOCUMENT MAP |
| **Document ID** | AFRA-21-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `21_Media` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, App B |
| **Owner** | Communications Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.2, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D21[Media]
    D21 --> X0[MEDIA_POLICY.md]
    D21 --> X1[SPOKESPERSON_PROTOCOL.md]
    D21 --> X2[FACT_CHECK_STANDARD.md]
    D21 --> X3[CHANNEL_STANDARD.md]
    D21 --> X4[CORRECTIONS_POLICY.md]
    D21 --> X5[CRISIS_COMMUNICATIONS.md]
```

## Upstream flow

```mermaid
flowchart LR
    D21[Media] --> |consumes| U00[Programme Governance]
    D21[Media] --> |consumes| U20[Brand System]
    D21[Media] --> |consumes| U22[Launch]
```

## Downstream flow

```mermaid
flowchart LR
    W23[Speeches] --> |consumes| D21[Media]
    W25[Investor Relations] --> |consumes| D21[Media]
    W32[Compliance] --> |consumes| D21[Media]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `MEDIA_POLICY.md` | Charter, upstream directories | Downstream directories |
| `SPOKESPERSON_PROTOCOL.md` | Charter, upstream directories | Downstream directories |
| `FACT_CHECK_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `CHANNEL_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `CORRECTIONS_POLICY.md` | Charter, upstream directories | Downstream directories |
| `CRISIS_COMMUNICATIONS.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
