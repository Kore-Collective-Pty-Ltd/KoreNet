# Rank 92 · #75 — Enterprise RAG Infrastructure

**TITLE:** Enterprise RAG Infrastructure
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.15

## A. Business Value
A governed retrieval-augmented-generation platform so agents answer from authoritative,
current, access-controlled enterprise knowledge — not hallucination or stale data. Grounds AI
decisions in trusted sources with provenance (#74) and vector governance (#72).

## B. Technical Purpose
Ingestion → chunking → governed embedding (#72) → ABAC-scoped retrieval → grounded generation,
with provenance (#74), freshness, and citation in outputs.

## C. Architecture Design
- **Control plane:** RAG pipeline + governance.
- **Data plane:** ingestion + retrieval + generation.
- **Security:** ABAC-scoped retrieval + zones (#76).
- **Compliance:** provenance + citation.

```mermaid
C4Component
  title Enterprise RAG
  Container(ing,"Ingestion","","chunk + govern")
  Container(vec,"Vector Gov (#72)","","embed/search")
  Container(ret,"Retriever","","ABAC-scoped")
  Container(gen,"Grounded Generation","","cite provenance (#74)")
  Rel(ing,vec,"embed")
  Rel(ret,vec,"search")
  Rel(gen,ret,"context + citations")
```

## D. Components
Ingestion pipeline, chunker, governed embedder (#72), ABAC retriever, grounded generation with
citation, freshness + provenance (#74), zone enforcement (#76).

## E. APIs
```
POST /api/v1/rag/ingest                # governed ingest
POST /api/v1/rag/query                 # ABAC-scoped retrieval + grounded answer + citations
```

## F. Event Contracts
`korenet.rag.ingested.v1`, `korenet.rag.query.v1`, `korenet.rag.low_grounding.v1`.

## G. Data Models
Reuses `knowledge.vector_meta` (#72) + `knowledge.provenance` (#74); adds:
```sql
CREATE TABLE knowledge.rag_document (
  doc_id UUID PRIMARY KEY, source TEXT, classification TEXT, provenance_id UUID,
  ingested_at TIMESTAMPTZ, fresh_until TIMESTAMPTZ);
```

## H. Security Controls
Retrieval ABAC + zone-scoped (#76); no cross-tenant/cross-classification leakage; citations
verifiable (#74).

## I. Governance Controls
Answers must cite sufficient-authority, fresh sources; low grounding → refuse/flag (no
ungrounded assertion on sensitive topics).

## J. Audit Controls
Query + retrieved sources + citations logged; grounding score retained.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** ingest + embed + basic retrieval for one knowledge base.
**Phase 2 — Production:** ABAC-scoped retrieval; grounded generation with citations; provenance (#74).
**Phase 3 — Scale:** zones (#76); freshness; low-grounding refusal; multiple KBs.
**Phase 4 — Enterprise:** per-tenant KBs; hybrid search; continuous eval of grounding (#45).

## L. Test Strategy
Retrieval respects ABAC/zone; answer cites sources; stale source excluded; low grounding refused;
no cross-tenant leakage.

## M. Rollout Strategy
Single KB → governed retrieval → multi-tenant.

## N. Risk Analysis
Ungrounded/hallucinated answer or cross-tenant leak in a financial context — **HIGH**.

## O. Safer Alternative
Refuse to answer sensitive queries below a grounding threshold (fail-closed); mandatory
citations; ABAC + zone enforced at retrieval; provenance + freshness gating.
