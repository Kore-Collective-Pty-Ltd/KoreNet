# Research — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Research — DOCUMENT MAP |
| **Document ID** | AFRA-33-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `33_Research` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8 |
| **Owner** | Research Lead |
| **Assurance** | Independent Ethics Committee |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D33[Research]
    D33 --> X0[RESEARCH_AGENDA.md]
    D33 --> X1[EVIDENCE_BASE.md]
    D33 --> X2[RESEARCH_ETHICS.md]
    D33 --> X3[EVALUATION_STANDARD.md]
    D33 --> X4[PEER_REVIEW_PROCESS.md]
    D33 --> X5[PUBLICATION_POLICY.md]
```

## Upstream flow

```mermaid
flowchart LR
    D33[Research] --> |consumes| U00[Programme Governance]
    D33[Research] --> |consumes| U34[Data]
```

## Downstream flow

```mermaid
flowchart LR
    W03[White Paper] --> |consumes| D33[Research]
    W10[Healthcare] --> |consumes| D33[Research]
    W11[Education] --> |consumes| D33[Research]
    W12[Economic Development] --> |consumes| D33[Research]
    W18[Atlas] --> |consumes| D33[Research]
    W35[Dashboards] --> |consumes| D33[Research]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `RESEARCH_AGENDA.md` | Charter, upstream directories | Downstream directories |
| `EVIDENCE_BASE.md` | Charter, upstream directories | Downstream directories |
| `RESEARCH_ETHICS.md` | Charter, upstream directories | Downstream directories |
| `EVALUATION_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `PEER_REVIEW_PROCESS.md` | Charter, upstream directories | Downstream directories |
| `PUBLICATION_POLICY.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
