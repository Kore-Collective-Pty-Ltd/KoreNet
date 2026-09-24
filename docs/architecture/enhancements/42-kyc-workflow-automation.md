# Rank 41 · #37 — KYC Workflow Automation

**TITLE:** KYC / CDD Workflow Automation
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.80

## A. Business Value
Automates Customer Due Diligence (CDD) and Enhanced DD (EDD) — identity verification,
beneficial-ownership resolution, PEP screening, document validation — as a governed workflow.
Faster onboarding, consistent standard, audit-ready evidence.

## B. Technical Purpose
Orchestrate KYC steps (ID verification, UBO discovery ≥25%, PEP/sanctions #34, risk rating #32)
as a checkpointed workflow (#20) producing a KYC decision + evidence pack.

## C. Architecture Design
- **Control plane:** KYC orchestrator.
- **Data plane:** verification steps + document store.
- **Compliance:** dominant.
- **Security:** PII heavily classified + minimized.

```mermaid
sequenceDiagram
  participant On as Onboarding
  participant KYC as KYC Orchestrator
  participant ID as ID Verify
  participant UBO as UBO/PEP
  participant Dec as Decision
  On->>KYC: start(customer)
  KYC->>ID: verify identity + docs
  KYC->>UBO: resolve owners + PEP/sanctions (#34)
  KYC->>Dec: risk rating (#32) -> APPROVE/EDD/REJECT
```

## D. Components
KYC orchestrator, ID-verification connector, document validator, UBO resolver, PEP/sanctions
hook (#34), EDD escalation (HITL #27), KYC evidence pack.

## E. APIs
```
POST /api/v1/kyc/cases                       # start
POST /api/v1/kyc/cases/{id}/documents        # upload (classified)
GET  /api/v1/kyc/cases/{id}                  # status + decision
POST /api/v1/kyc/cases/{id}/decision         # gated (analyst for EDD)
```

## F. Event Contracts
`korenet.kyc.started.v1`, `korenet.kyc.edd.required.v1`, `korenet.kyc.approved.v1`,
`korenet.kyc.rejected.v1` → compliance topic.

## G. Data Models
```sql
CREATE TABLE compliance.kyc_case (
  case_id UUID PRIMARY KEY, customer_ref TEXT, state TEXT, risk_rating TEXT,
  ubo JSONB, pep_flag BOOLEAN, decision TEXT, opened_at TIMESTAMPTZ, decided_at TIMESTAMPTZ);
```

## H. Security Controls
PII documents in classified WORM store (#41); field-level encryption; retrieval ABAC-gated;
data minimization enforced.

## I. Governance Controls
EDD (PEP/high-risk) requires analyst decision + SoD; no onboarding without KYC APPROVE.

## J. Audit Controls
Every step + decision + document hash anchored → KYC evidence pack (#38/#41).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** basic ID verification + document upload + manual decision.
**Phase 2 — Production:** UBO resolution + PEP/sanctions (#34); risk rating (#32); EDD escalation.
**Phase 3 — Scale:** checkpointed workflow (#20); evidence pack; periodic re-KYC scheduling.
**Phase 4 — Enterprise:** perpetual KYC (event-triggered refresh); jurisdiction-specific CDD; #50.

## L. Test Strategy
PEP → EDD path; missing doc blocks approval; UBO ≥25% resolved; onboarding blocked without
APPROVE; PII access ABAC-gated.

## M. Rollout Strategy
Manual-assisted → automated screening → perpetual KYC.

## N. Risk Analysis
Weak verification onboards bad actor — **HIGH**; PII breach — HIGH.

## O. Safer Alternative
Fail-closed on inconclusive verification (→ EDD, never auto-approve); strict PII
classification + minimization; independent re-KYC trigger on adverse events.
