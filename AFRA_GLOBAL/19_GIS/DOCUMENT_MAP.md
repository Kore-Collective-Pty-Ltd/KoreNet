# Geographic Information Systems — DOCUMENT MAP

| Field | Value |
|---|---|
| **Title** | Geographic Information Systems — DOCUMENT MAP |
| **Document ID** | AFRA-19-DOCUMENT_MAP |
| **Version** | 1.0.0 |
| **Purpose** | Show how documents here relate to each other and to the programme. |
| **Scope** | Directory `19_GIS` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Inheritance

Every document here inherits the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9.1.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D19[Geographic Information Systems]
    D19 --> X0[GIS_ARCHITECTURE.md]
    D19 --> X1[CRS_STANDARD.md]
    D19 --> X2[BOUNDARY_SOURCE_POLICY.md]
    D19 --> X3[CARTOGRAPHIC_STANDARD.md]
    D19 --> X4[GEOSPATIAL_PIPELINE.md]
```

## Upstream flow

```mermaid
flowchart LR
    D19[Geographic Information Systems] --> |consumes| U00[Programme Governance]
    D19[Geographic Information Systems] --> |consumes| U34[Data]
```

## Downstream flow

```mermaid
flowchart LR
    W18[Atlas] --> |consumes| D19[Geographic Information Systems]
    W26[Country Proposals] --> |consumes| D19[Geographic Information Systems]
    W27[Provincial Models] --> |consumes| D19[Geographic Information Systems]
    W35[Dashboards] --> |consumes| D19[Geographic Information Systems]
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
| `GIS_ARCHITECTURE.md` | Charter, upstream directories | Downstream directories |
| `CRS_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `BOUNDARY_SOURCE_POLICY.md` | Charter, upstream directories | Downstream directories |
| `CARTOGRAPHIC_STANDARD.md` | Charter, upstream directories | Downstream directories |
| `GEOSPATIAL_PIPELINE.md` | Charter, upstream directories | Downstream directories |

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
