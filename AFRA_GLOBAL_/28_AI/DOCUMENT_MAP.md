# AI Operating System — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | AI Operating System — DOCUMENT MAP |
| **Document ID** | AFRA-28-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `28_AI` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.4, 1.5, 1.6, 2.5, 3 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.4, 1.5, 1.6, 2.5, 3.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D28[AI Operating System]
    D28 --> X0[BENJII_PRIME.md]
    D28 --> X1[BENJII_MASS.md]
    D28 --> X2[AGENT_ARCHITECTURE.md]
    D28 --> X3[KNOWLEDGE_GRAPH.md]
    D28 --> X4[WORKFLOW_ENGINE.md]
    D28 --> X5[DECISION_ENGINE.md]
    D28 --> X6[AUTOMATION_ENGINE.md]
    D28 --> X7[DATA_PLATFORM.md]
    D28 --> X8[COMPLIANCE_ENGINE.md]
    D28 --> X9[RISK_ENGINE.md]
    D28 --> X10[PERFORMANCE_ENGINE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D28[AI Operating System] --> |consumes| U00[Programme Governance]
    D28[AI Operating System] --> |consumes| U34[Data]
```

## Downstream flow

```mermaid
flowchart LR
    W16[Digital Transformation] --> |consumes| D28[AI Operating System]
    W29[Operations] --> |consumes| D28[AI Operating System]
    W32[Compliance] --> |consumes| D28[AI Operating System]
    W35[Dashboards] --> |consumes| D28[AI Operating System]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `BENJII_PRIME.md` | Charter, upstream directories | Downstream directories |
| `BENJII_MASS.md` | Charter, upstream directories | Downstream directories |
| `AGENT_ARCHITECTURE.md` | Charter, upstream directories | Downstream directories |
| `KNOWLEDGE_GRAPH.md` | Charter, upstream directories | Downstream directories |
| `WORKFLOW_ENGINE.md` | Charter, upstream directories | Downstream directories |
| `DECISION_ENGINE.md` | Charter, upstream directories | Downstream directories |
| `AUTOMATION_ENGINE.md` | Charter, upstream directories | Downstream directories |
| `DATA_PLATFORM.md` | Charter, upstream directories | Downstream directories |
| `COMPLIANCE_ENGINE.md` | Charter, upstream directories | Downstream directories |
| `RISK_ENGINE.md` | Charter, upstream directories | Downstream directories |
| `PERFORMANCE_ENGINE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
