# Rank 75 · #74 — Knowledge Provenance Tracking

**TITLE:** Knowledge Provenance Tracking
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.45

## A. Business Value
Tracks the origin, authority, and freshness of every piece of knowledge agents rely on (RAG
documents, memory entries, reference data) — so decisions cite trustworthy sources and stale/
unauthorized knowledge is detectable. Trust foundation for enterprise RAG (#75) and memory (#71).

## B. Technical Purpose
Attach provenance metadata (source, author, ingest time, authority level, hash) to every
knowledge artifact and propagate it through retrieval into agent context + decisions.

## C. Architecture Design
- **Control plane:** provenance registry.
- **Data plane:** provenance tags on knowledge + retrieval results.
- **Compliance:** decision-source traceability.
- **Security:** unauthorized-source knowledge blocked.

```mermaid
C4Component
  title Knowledge Provenance
  Container(pr,"Provenance Registry","","source/authority/hash/freshness")
  Container(rag,"RAG/Memory","","tagged artifacts")
  Container(agent,"Agent","","cites provenance in decision")
  Rel(rag,pr,"tag on ingest")
  Rel(agent,pr,"resolve provenance")
```

## D. Components
Provenance registry, ingest tagger, retrieval propagator (carries provenance to context),
freshness monitor, authority classifier.

## E. APIs
```
GET  /api/v1/provenance/{artifactId}
POST /api/v1/provenance                # register on ingest
GET  /api/v1/provenance/stale          # past-freshness artifacts
```

## F. Event Contracts
`korenet.knowledge.ingested.v1`, `korenet.knowledge.stale.v1`,
`korenet.knowledge.unauthorized_source.v1`.

## G. Data Models
```sql
CREATE TABLE knowledge.provenance (
  artifact_id UUID PRIMARY KEY, source TEXT, author TEXT, authority_level TEXT,
  content_hash BYTEA, ingested_at TIMESTAMPTZ, fresh_until TIMESTAMPTZ);
```

## H. Security Controls
Only authorized sources ingested; content hashed (tamper detection); low-authority knowledge
flagged for sensitive decisions.

## I. Governance Controls
Sensitive decisions require sufficient-authority sources; stale knowledge excluded (fail-closed
for money/compliance decisions).

## J. Audit Controls
Provenance propagated into decision records + explanations (#44); anchored.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** provenance tags on RAG document ingest; retrieval carries source.
**Phase 2 — Production:** authority classification; freshness monitor; unauthorized-source block.
**Phase 3 — Scale:** memory (#71) provenance; decision citation; stale exclusion.
**Phase 4 — Enterprise:** full knowledge lineage (#80); source-trust scoring.

## L. Test Strategy
Retrieved knowledge carries provenance; stale excluded from money decisions; unauthorized
source blocked; decision cites sources.

## M. Rollout Strategy
RAG docs → memory → decision citation.

## N. Risk Analysis
Decision based on stale/unauthorized knowledge — **MEDIUM/HIGH**.

## O. Safer Alternative
Fail-closed: no provenance ⇒ not usable for sensitive decisions; freshness enforced with
max-age; authority floor per decision class.
