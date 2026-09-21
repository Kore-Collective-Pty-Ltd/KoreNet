# Data Platform

| Field | Value |
|---|---|
| **Title** | Data Platform — Storage, Lineage and Residency |
| **Document ID** | AFRA-28-DATA-PLATFORM |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document where programme data lives, how a published figure traces to source, and what the platform demonstrably does not hold. |
| **Scope** | Platform architecture, lineage and residency. Excludes source inventory ([../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3–4.5, 5.1, 5.2, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-07 |

---

## 1. STORES

| Store | Holds | Access |
|---|---|---|
| PostgreSQL estate (51 databases) | Operational, settlement, ledger, CRM | Workload Identity, read-only for programme use |
| KoreChain | Hash-chained decision and anchor record | Append-only |
| VectorMesh | Sovereign memory, KoreID-gated corpus | Gated |
| Knowledge graph | Entities and relations | `knowledge-graph-mcp` |
| Genesis anchors | Canonical truth, immutable hash chain | Append-only |
| Document estate | AFRA Global markdown and PDF | Filesystem, generated |

### 1.1 Verified coverage

A direct read-only survey on 2026-09-07 established:

| Finding | Classification |
|---|---|
| 51 databases; largest `korenet_fabric` at ≈355 GB | `VERIFIED` |
| **Zero** tables matching country / population / GDP / census / indicator terms holding rows, across the 18 largest databases | `VERIFIED` |

The platform holds **no** national population, economic or development data. Gap
E6 remains open, and the Atlas and country models cannot be populated from it.

Recorded as a measured fact rather than assumed either way.

---

## 2. LINEAGE

Every published figure traces to a source record (Charter REP-03):

```mermaid
flowchart LR
    S[Source record] --> I[Ingest + classify]
    I --> T[Transform - method recorded]
    T --> A[Aggregate]
    A --> P[Published figure]
    P -.->|resolves back to| S
```

| Requirement | Rule |
|---|---|
| Every figure resolves to source | REP-03 |
| Every transform records its method | ATL-07 |
| Classification propagates; weakest link governs | Article 3.3 |
| Broken lineage invalidates the figure | Not a warning |

A figure whose lineage breaks is withdrawn, not footnoted.

---

## 3. MISSING DATA

Missing data is represented as **missing** end to end — ingest, storage,
aggregation and render (Charter ATL-08).

| Layer | Representation |
|---|---|
| Ingest | Null, distinguished from zero |
| Storage | Null, never defaulted |
| Aggregation | Excluded, with count reported |
| Render | Hatched "not yet licensed" panel |

Zero is a value. Null is an absence. Collapsing the two produces confident,
false output — and it is the single most common way a data platform misleads the
people relying on it.

---

## 4. RESIDENCY AND PROTECTION

| Rule | Basis |
|---|---|
| Residency follows national law | Charter S4 |
| No cross-border transfer without lawful basis | Charter S4 |
| Personal data minimised to necessity | Charter P5 |
| Never sold | Charter P5 |
| Right to see and correct | Charter P6 |
| Retention per national law, then erased | Charter MEM-04 |
| Credentials from Key Vault / Workload Identity only | Never inline |

---

## 5. ACCESS

| Path | Use |
|---|---|
| Direct connection | **Preferred** — rewrite database per query |
| `postgres` MCP wrapper | Limited — pinned to a single database |

The wrapper is pinned to `korenet_fabric`. Across 51 databases it returns false
negatives: a table existing elsewhere reports as absent, and that is
indistinguishable from a genuine "no data" result. Programme queries go direct.

Recorded because a false negative here would silently corrupt any catalogue,
model or atlas built on it.

---

## 6. QUALITY

| Check | Enforcement |
|---|---|
| Every dataset has licence, owner, retention rule | Catalogue entry required |
| Every figure cites publisher, series, vintage | ATL-02 |
| Duplicates detected and auditable | MEM-03 |
| Conflicts reported, not resolved | Article 3.3 `DISPUTED` |
| Freshness surfaced to consumers | `35_Dashboards` |
| Unknown freshness treated as stale | RISK-07 |

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Source inventory | [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md) |
| Graph model | [KNOWLEDGE_GRAPH.md](KNOWLEDGE_GRAPH.md) |
| Chart enforcement | `../_tooling/brand.py` |
| Parameter registers | Charter Article 4 |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)
3. [../00_Programme_Governance/MASTER_ATLAS_MAP.md](../00_Programme_Governance/MASTER_ATLAS_MAP.md)
4. [Knowledge Graph](KNOWLEDGE_GRAPH.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |
| Chief Compliance Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft; §1.1 from direct survey |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../18_Atlas/README.md](../18_Atlas/README.md) | Blocked by §1.1 |
| [../08_Financial_Models/README.md](../08_Financial_Models/README.md) | Blocked by §1.1 |
| [PERFORMANCE_ENGINE.md](PERFORMANCE_ENGINE.md) | Consumes platform metrics |

## APPENDIX A — WHAT WOULD CLOSE E6

| # | Action | Nature |
|---|---|---|
| 1 | Licence a population dataset | Procurement |
| 2 | Licence an economic indicator series | Procurement |
| 3 | Select one authoritative boundary provider | Procurement |
| 4 | Approve an IPS setting `INV-01` | Governance decision |

None requires engineering. None can be substituted by inference.
