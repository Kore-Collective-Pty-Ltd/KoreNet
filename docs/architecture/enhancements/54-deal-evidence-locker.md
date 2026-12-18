# Rank 53 · #38 — Deal Evidence Locker

**TITLE:** Deal Evidence Locker
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
A per-deal, tamper-evident bundle of all supporting evidence (KYC, AML/sanctions results,
approvals, contracts, settlement confirmations) — one-click defensible file for audit, dispute,
or regulator. Specialization of the Evidence Fabric (#41) for deals.

## B. Technical Purpose
Assemble deal-scoped evidence from the Evidence Fabric (#41), indexed by deal state (#40), with
completeness checks per deal type and export packaging.

## C. Architecture Design
- **Control plane:** deal evidence assembler.
- **Data plane:** reads evidence fabric; deal-scoped index.
- **Compliance:** dominant.
- **Security:** locker access ABAC + JIT for auditors.

```mermaid
C4Component
  title Deal Evidence Locker
  Container(asm,"Evidence Assembler","","deal-scoped bundle")
  Container(ef,"Evidence Fabric (#41)","","source records")
  Container(sm,"Deal State (#40)","","required evidence per state")
  Rel(asm,ef,"gather by correlationId")
  Rel(asm,sm,"completeness check")
```

## D. Components
Deal evidence assembler, completeness checker (per deal type), export packager (signed PDF/ZIP),
locker access control.

## E. APIs
```
GET  /api/v1/deals/{id}/evidence                # bundle + completeness
POST /api/v1/deals/{id}/evidence/export         # signed pack (gated)
GET  /api/v1/deals/{id}/evidence/gaps           # missing required evidence
```

## F. Event Contracts
`korenet.deal.evidence.assembled.v1`, `korenet.deal.evidence.gap.v1`.

## G. Data Models
```sql
CREATE TABLE deals.deal_evidence (
  deal_id UUID, evidence_id UUID, category TEXT, required BOOLEAN, present BOOLEAN,
  PRIMARY KEY(deal_id, evidence_id));
```
Sources point into `compliance.evidence` (#41).

## H. Security Controls
Locker read ABAC + classification-gated; exports SAS-scoped + signed; auditor access via JIT (#62).

## I. Governance Controls
Deal cannot reach Settled (#40) with missing required evidence (gap = block); export gated.

## J. Audit Controls
Assembly + exports anchored; gaps tracked; integrity proofs via #70.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** gather evidence by correlationId; list per deal.
**Phase 2 — Production:** per-deal-type completeness rules; gap → block state transition (#40).
**Phase 3 — Scale:** signed export packs; auditor JIT access; #43 integration.
**Phase 4 — Enterprise:** deal-type templates; automated regulator submission linkage (#46).

## L. Test Strategy
All evidence gathered; missing-required detected + blocks Settled; export verifies; access gated.

## M. Rollout Strategy
Assemble/list → completeness gate → export.

## N. Risk Analysis
Deal settles with incomplete evidence → audit/dispute failure — **HIGH**.

## O. Safer Alternative
Completeness is a hard guard on the #40 Executing→Settled transition; gaps block, never warn-only,
on regulated deal types.
