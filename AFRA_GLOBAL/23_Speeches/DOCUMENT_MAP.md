# Speeches — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Speeches — DOCUMENT MAP |
| **Document ID** | AFRA-23-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `23_Speeches` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, App B |
| **Owner** | Communications Director |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, App B.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D23[Speeches]
    D23 --> X0[FOUNDER_SPEECH.md]
    D23 --> X1[CEO_SPEECH.md]
    D23 --> X2[INVESTOR_SPEECH.md]
    D23 --> X3[GOVERNMENT_SPEECH.md]
    D23 --> X4[AFRICA_LAUNCH_SPEECH.md]
    D23 --> X5[ASIA_LAUNCH_SPEECH.md]
    D23 --> X6[GLOBAL_LAUNCH_SPEECH.md]
    D23 --> X7[SPEECH_APPROVAL_STANDARD.md]
```

## Upstream flow

```mermaid
flowchart LR
    D23[Speeches] --> |consumes| U00[Programme Governance]
    D23[Speeches] --> |consumes| U01[Founding Documents]
    D23[Speeches] --> |consumes| U20[Brand System]
    D23[Speeches] --> |consumes| U21[Media]
    D23[Speeches] --> |consumes| U22[Launch]
```

## Downstream flow

```mermaid
flowchart LR
    W24[Presentations] --> |consumes| D23[Speeches]
    W25[Investor Relations] --> |consumes| D23[Speeches]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `FOUNDER_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `CEO_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `INVESTOR_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `GOVERNMENT_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `AFRICA_LAUNCH_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `ASIA_LAUNCH_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `GLOBAL_LAUNCH_SPEECH.md` | Charter, upstream directories | Downstream directories |
| `SPEECH_APPROVAL_STANDARD.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
