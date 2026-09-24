# Economic Development — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Economic Development — DOCUMENT MAP |
| **Document ID** | AFRA-12-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `12_Economic_Development` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 6.1, 7, 8.2 |
| **Owner** | Economic Development Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 6.1, 7, 8.2.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D12[Economic Development]
    D12 --> X0[ECONOMIC_DEVELOPMENT_STRATEGY.md]
    D12 --> X1[ENTERPRISE_PROGRAMME.md]
    D12 --> X2[EMPLOYMENT_PATHWAYS.md]
    D12 --> X3[LOCAL_PROCUREMENT_POLICY.md]
    D12 --> X4[UBI_IMPLEMENTATION.md]
    D12 --> X5[VALUE_CHAIN_ANALYSIS.md]
```

## Upstream flow

```mermaid
flowchart LR
    D12[Economic Development] --> |consumes| U00[Programme Governance]
    D12[Economic Development] --> |consumes| U02[Strategy]
    D12[Economic Development] --> |consumes| U08[Financial Models]
```

## Downstream flow

```mermaid
flowchart LR
    W15[Agriculture and Food Security] --> |consumes| D12[Economic Development]
    W16[Digital Transformation] --> |consumes| D12[Economic Development]
    W26[Country Proposals] --> |consumes| D12[Economic Development]
    W27[Provincial Models] --> |consumes| D12[Economic Development]
    W35[Dashboards] --> |consumes| D12[Economic Development]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `ECONOMIC_DEVELOPMENT_STRATEGY.md` | Charter, upstream directories | Downstream directories |
| `ENTERPRISE_PROGRAMME.md` | Charter, upstream directories | Downstream directories |
| `EMPLOYMENT_PATHWAYS.md` | Charter, upstream directories | Downstream directories |
| `LOCAL_PROCUREMENT_POLICY.md` | Charter, upstream directories | Downstream directories |
| `UBI_IMPLEMENTATION.md` | Charter, upstream directories | Downstream directories |
| `VALUE_CHAIN_ANALYSIS.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
