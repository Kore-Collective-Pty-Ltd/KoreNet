# Rank 23 · #43 — Compliance Audit API

**TITLE:** Compliance Audit API (regulator & internal-audit query surface)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.05

## A. Business Value
A single, governed, read-only API for auditors and regulators to query the complete,
tamper-evident record of any decision, deal, approval, or event — turning audits from
document-hunts into API calls with cryptographic proofs.

## B. Technical Purpose
Expose the audit index (§5), evidence fabric (#41), and anchors (#70) through a query API
with integrity proofs, scoped access, and full request logging.

## C. Architecture Design
- **Control plane:** audit query service.
- **Data plane:** read-only over audit/evidence/anchor stores.
- **Compliance:** the auditor-facing surface.
- **Security:** scoped read tokens; every audit query itself audited.

```mermaid
C4Component
  title Compliance Audit API
  Container(api,"Audit API",".NET","read-only + proofs")
  ContainerDb(idx,"Audit Index (#5)","PG","")
  Container(evd,"Evidence (#41)","","")
  Container(anc,"Anchors (#70)","","")
  Rel(api,idx,"query")
  Rel(api,evd,"fetch artifact")
  Rel(api,anc,"integrity proof")
```

## D. Components
Audit query service, proof assembler (chain + ledger), export packager (PDF/JSON evidence
pack), auditor identity + scoping.

## E. APIs
```
GET  /api/v1/audit/events?correlationId=..&from=..&to=..
GET  /api/v1/audit/deals/{id}/trail
POST /api/v1/audit/export           # generate signed evidence pack
POST /api/v1/audit/verify           # verify a record's integrity proof
```

## F. Event Contracts
`korenet.audit.query.executed.v1` (every query logged), `korenet.audit.export.created.v1`.

## G. Data Models
Read model over §5 + `compliance.evidence` + `governance.audit_anchor`; adds:
```sql
CREATE TABLE compliance.audit_export (
  export_id UUID PRIMARY KEY, requested_by TEXT, scope JSONB, artifact_uri TEXT,
  sha256 BYTEA, created_at TIMESTAMPTZ);
```

## H. Security Controls
Read-only (no mutation surface); ABAC-scoped (auditor sees only granted scope); rate-limited;
exports SAS-scoped + signed.

## I. Governance Controls
Auditor access granted via JIT (#62) + PAA (#63); scope changes gated.

## J. Audit Controls
Every audit query + export is itself recorded and anchored (auditing the auditors).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** event/correlation query over audit index.
**Phase 2 — Production:** integrity proof assembler; deal trail; query logging.
**Phase 3 — Scale:** signed evidence-pack export; auditor scoping + JIT access.
**Phase 4 — Enterprise:** regulator-specific views; cross-border scoping (#50); #46 report hand-off.

## L. Test Strategy
Query returns complete trail; proof verifies; tampered record → proof fails; auditor scope
enforced; every query logged.

## M. Rollout Strategy
Internal audit → external auditor (scoped) → regulator portal.

## N. Risk Analysis
Over-broad access exposes sensitive data — **MEDIUM/HIGH**.

## O. Safer Alternative
Default-deny scope; field-level redaction by classification; JIT + PAA for every auditor
session; no bulk export without gated approval.
