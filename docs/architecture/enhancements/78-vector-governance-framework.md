# Rank 77 · #72 — Vector Governance Framework

**TITLE:** Vector Governance Framework
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.45

## A. Business Value
Governs the vector database powering RAG/semantic-memory — access control, classification-aware
embeddings, deletion propagation (embeddings deleted when source is), and PII-in-embedding
protection. Prevents the vector store becoming an ungoverned shadow copy of sensitive data.

## B. Technical Purpose
Wrap the vector DB with classification tagging, ABAC-scoped search, source-linked lifecycle
(delete source → delete vectors), and embedding-content policy (no raw secrets/PII embedded).

## C. Architecture Design
- **Control plane:** vector governance layer.
- **Data plane:** governed embed/search over vector DB.
- **Security:** ABAC search + classification.
- **Compliance:** deletion + residency propagation.

```mermaid
C4Component
  title Vector Governance
  Container(vg,"Vector Gov Layer","","tag/scope/lifecycle")
  ContainerDb(vdb,"Vector DB","","embeddings")
  Container(prov,"Provenance (#74)","","source link")
  Rel(vg,vdb,"governed R/W")
  Rel(vg,prov,"source lifecycle")
```

## D. Components
Vector governance layer, classification tagger, ABAC search filter, source-vector link,
deletion propagator, embedding-content policy checker.

## E. APIs
```
POST /api/v1/vectors/embed             # governed ingest (classification + provenance)
POST /api/v1/vectors/search            # ABAC-scoped semantic search
DELETE /api/v1/vectors/source/{id}     # cascade delete source's vectors (gated)
```

## F. Event Contracts
`korenet.vector.embedded.v1`, `korenet.vector.deleted.v1`,
`korenet.vector.policy.violation.v1`.

## G. Data Models
```sql
CREATE TABLE knowledge.vector_meta (
  vector_id UUID PRIMARY KEY, source_id UUID, classification TEXT, tenant TEXT,
  provenance_id UUID, embedded_at TIMESTAMPTZ);
```

## H. Security Controls
Search results filtered by classification + ABAC; no raw PII/secret in embedded text; tenant
isolation in vector space.

## I. Governance Controls
Deleting a source deletes its vectors (no orphaned sensitive embeddings); residency-bound
vector placement (#50); retention (#47) propagates.

## J. Audit Controls
Embed/search/delete anchored; orphan-vector detector; classification coverage metric.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** classification + provenance tags on embed; ABAC search filter.
**Phase 2 — Production:** source-vector link; cascade delete; embedding-content policy.
**Phase 3 — Scale:** tenant isolation; retention propagation; orphan detection.
**Phase 4 — Enterprise:** residency-partitioned vector stores; encrypted embeddings.

## L. Test Strategy
Search respects classification/ABAC; source delete removes vectors; PII-in-text blocked;
tenant isolation holds.

## M. Rollout Strategy
Tagged embed/scoped search → lifecycle → tenant/residency.

## N. Risk Analysis
Orphaned sensitive embeddings survive source deletion — **HIGH**.

## O. Safer Alternative
Source→vector link mandatory so deletion always cascades; embedding-content policy blocks raw
sensitive data pre-embed; ABAC filter applied server-side to every search.
