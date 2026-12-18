# Rank 09 · #41 — Evidence Collection Fabric

**TITLE:** Compliance Evidence Collection Fabric
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.20

## A. Business Value
Automatically captures immutable, time-stamped evidence for every regulated action
(approvals, decisions, settlements, KYC/AML outcomes) into a tamper-evident locker — turning
audit-prep from weeks of manual collection into an on-demand query. Underpins Deal Evidence
Locker (#38) and Compliance Audit API (#43).

## B. Technical Purpose
Subscribe to governance/compliance events, normalize them into evidence records, hash-chain
and LICK-anchor them, and store with immutable retention (WORM).

## C. Architecture Design
- **Control plane:** evidence ingestion service (bus consumer).
- **Data plane:** WORM blob (immutable storage) + Postgres index.
- **Compliance:** dominant — the evidence-of-record.
- **Security:** write-once; read gated by ABAC classification.
- **Observability:** evidence-completeness metric per workflow.

```mermaid
C4Component
  title Evidence Collection Fabric
  ContainerQueue(sb,"Service Bus","","governance/compliance events")
  Container(ing,"Evidence Ingestor","","normalize + hash-chain")
  ContainerDb(idx,"Evidence Index","Postgres","searchable metadata")
  Container(worm,"WORM Store","Blob immutable","evidence artifacts")
  Container(lick,"LICK Anchor","","chain anchor")
  Rel(sb,ing,"consume (peek-lock)")
  Rel(ing,worm,"put (immutable)")
  Rel(ing,idx,"index")
  Rel(ing,lick,"anchor hash")
```

## D. Components
Evidence ingestor (peek-lock consumer), normalizer, WORM writer (Azure immutable blob with
time-based retention + legal-hold), evidence index, hash-chain anchor.

## E. APIs
```
GET  /api/v1/evidence/{id}                 # gated (ABAC) retrieval + integrity proof
GET  /api/v1/evidence?correlationId=..     # all evidence for a workflow
POST /api/v1/evidence/verify/{id}          # verify hash-chain + LICK anchor
```

## F. Event Contracts
Consumes `korenet.*.v1` governance/compliance events; emits
`korenet.evidence.captured.v1`, `korenet.evidence.integrity.failed.v1` (CRITICAL →
`korenet-compliance-errors`).

## G. Data Models
```sql
CREATE TABLE compliance.evidence (
  evidence_id UUID PRIMARY KEY, correlation_id UUID NOT NULL, source_event_type TEXT,
  artifact_uri TEXT NOT NULL, sha256 BYTEA NOT NULL, prev_sha256 BYTEA, anchor_id UUID,
  classification TEXT, captured_at TIMESTAMPTZ NOT NULL, retain_until TIMESTAMPTZ,
  legal_hold BOOLEAN NOT NULL DEFAULT false);
CREATE INDEX ix_evidence_corr ON compliance.evidence(correlation_id);
```

## H. Security Controls
WORM immutability; retrieval gated by ABAC + classification; artifact URIs are Key Vault /
SAS-scoped, never public.

## I. Governance Controls
Retention policy from Data Retention Engine (#47); legal hold (#48) overrides deletion.

## J. Audit Controls
Hash-chain (`prev_sha256`) + LICK anchor → any tampering detectable; verify endpoint returns
a cryptographic proof.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** ingest approval + policy-decision events → index + blob (non-WORM).
**Phase 2 — Production:** immutable WORM storage; hash-chain + LICK anchor; verify endpoint.
**Phase 3 — Scale:** all compliance events; classification-gated retrieval (ABAC #61).
**Phase 4 — Enterprise:** retention + legal-hold integration; cross-border storage zones (#50).

## L. Test Strategy
Tamper test (modify artifact → verify fails); completeness test (every gated action has
evidence); WORM delete-attempt rejected.

## M. Rollout Strategy
Index-only → WORM enforce → all event types.

## N. Risk Analysis
Evidence gap (dropped event) → audit failure — **HIGH**.

## O. Safer Alternative
Peek-lock consumption with dead-letter on failure (never `complete` unprocessed);
completeness reconciliation job cross-checks audit index (§5) vs evidence index and alerts on gaps.
