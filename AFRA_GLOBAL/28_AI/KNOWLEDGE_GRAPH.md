# Knowledge Graph

| Field | Value |
|---|---|
| **Title** | Knowledge Graph — Entities, Relations and Provenance |
| **Document ID** | AFRA-28-KNOWLEDGE-GRAPH |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document how the programme's entities and relationships are modelled, traversed and kept honest about what they assert. |
| **Scope** | Graph model, provenance and query. Excludes storage architecture ([DATA_PLATFORM.md](DATA_PLATFORM.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 3, 5.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-07 |

---

## 1. WHAT A GRAPH EDGE ASSERTS

An edge is a **claim about a relationship**, and inherits the evidence standard
like any other claim. `(NOMFC) —[registered_in]→ (Kingdom of the Philippine
Islands)` asserts something checkable.

Graphs make unsourced assertion easy and invisible: an edge looks like structure
rather than like a statement. Every edge therefore carries provenance, and an edge
without it is invalid — not merely low quality.

---

## 2. NODE TYPES

| Type | Examples |
|---|---|
| Institution | KoreNation, AFRA, UAK, ACB, NOMFC |
| Jurisdiction | Country, province, district |
| Person | Officer, participant (pseudonymised) |
| Agent | Benjii Prime, MASS, fleet agents |
| Document | Any AFRA Global document |
| Parameter | `INV-01`, `POP-01` and the rest of Article 4 |
| Obligation | Licence, treaty, commitment |
| Evidence | Source artefact |

## 3. RELATION TYPES

| Relation | Semantics |
|---|---|
| `governs` | Authority over |
| `subordinate_to` | Constituted under |
| `sister_of` | Peer institution |
| `registered_in` | Legal jurisdiction |
| `inherits` | Document inheritance |
| `supersedes` | Replaces a prior version |
| `evidences` | Supports a claim |
| `depends_on` | Requires |
| `blocks` | Prevents progress |

---

## 4. PROVENANCE — MANDATORY ON EVERY EDGE

| Field | Requirement |
|---|---|
| `source` | The artefact establishing the relation |
| `classification` | `VERIFIED` / `INTERNAL` / `ASSUMPTION` / `DISPUTED` |
| `confidence` | High / Moderate / Low |
| `asserted_by` | Who or what created it |
| `asserted_at` | Timestamp |
| `correlationId` | Trace |

Edges lacking provenance are rejected at write.

### 4.1 Disputed relations

Where sources conflict, both edges are retained and marked `DISPUTED`. The graph
does **not** silently pick a winner (Charter Article 3.3). A traversal crossing a
disputed edge carries that status through to the result.

---

## 5. THE PROGRAMME'S CORE GRAPH

```mermaid
flowchart TD
    KN[KoreNation]:::v -->|governs| UAK[United African Kingdom]
    KSD[Kore Society Sovereign DAO Cooperative]:::v -->|constitutional authority| UAK
    UAK -->|constitutes| AFRA[AFRA]:::v
    UAK -->|constitutes| ACB[African Central Bank]:::v
    AFRA -.->|sister_of| ACB
    NOMFC[NOMFC / 4one7 Movement NPO]:::i -->|registered_in| KPI[Kingdom of the Philippine Islands]:::u
    classDef v stroke:#163f34,stroke-width:2px
    classDef i stroke:#cda349,stroke-width:2px
    classDef u stroke:#b85c38,stroke-width:2px,stroke-dasharray:4 3
```

| Style | Meaning |
|---|---|
| Solid forest | Repository-evidenced, consistent |
| Gold | `INTERNAL` — Kore-issued records only |
| Dashed copper | Evidence gap open (E1–E3) |

The dashed nodes are the honest part. Charter gaps E1–E3 mean no constituting or
recognition instrument is present for UAK or the Kingdom of the Philippine
Islands, and no registration certificate for NOMFC. The graph shows that rather
than rendering them identically to evidenced nodes.

---

## 6. QUERY AND TRAVERSAL

| Operation | Tool | Note |
|---|---|---|
| Upsert node | `kg_upsertNode` | Provenance required |
| Relate | `kg_relate` | Provenance required |
| Get / query | `kg_getNode`, `kg_query` | Read |
| Neighbours | `kg_neighbors` | Read |
| Traverse | `kg_traverse` | Depth-bounded |
| Shortest path | `kg_findPath` | Read |
| Archive | `kg_archiveNode` | **Soft delete only** |

**Soft delete only.** Nodes are archived, never removed. A superseded relationship
remains part of the record (Charter DOC-05).

### 6.1 Traversal integrity

A path is only as strong as its weakest edge. Results report the **minimum**
classification and confidence across the path — a path crossing one `ASSUMPTION`
edge is an `ASSUMPTION` result, however many `VERIFIED` edges surround it.

Without this rule, multi-hop traversal launders weak claims into confident ones.

---

## 7. PRIVACY

| Rule | Basis |
|---|---|
| Participants pseudonymised; no direct identifiers as node keys | Charter P5 |
| Personal data minimised to what the relation requires | Charter P5 |
| Right to see and correct the record about oneself | Charter P6 |
| No cross-border edge export without lawful basis | Charter S4 |
| Graph never sold or published with personal data | Charter P5, MEM-06 |

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Entity definitions | Charter Article 1 |
| Evidence classification | Charter Article 3.3 |
| Graph service | `knowledge-graph-mcp` |
| Storage | [DATA_PLATFORM.md](DATA_PLATFORM.md) |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)
3. [Data Platform](DATA_PLATFORM.md)
4. [Decision Engine](DECISION_ENGINE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft; core graph reflects Charter Article 1 and gaps E1–E3 |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [DATA_PLATFORM.md](DATA_PLATFORM.md) | Storage and lineage |
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | Consumes relational evidence |
| [../31_Legal/ENTITY_REGISTER.md](../31_Legal/ENTITY_REGISTER.md) | Closes E1–E3 |

## APPENDIX A — CLASSIFICATION PROPAGATION

| Path | Result |
|---|---|
| `VERIFIED` → `VERIFIED` | `VERIFIED` |
| `VERIFIED` → `INTERNAL` | `INTERNAL` |
| `VERIFIED` → `ASSUMPTION` | `ASSUMPTION` |
| Any → `DISPUTED` | `DISPUTED` |
| Any → `UNSET` | Path invalid; not returned |

Weakest link governs, always. This is the rule that stops a graph becoming a
machine for manufacturing confidence.
