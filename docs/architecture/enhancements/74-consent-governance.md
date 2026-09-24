# Rank 73 · #49 — Consent Governance

**TITLE:** Consent Governance
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.50

## A. Business Value
Captures, versions, and enforces data-subject consent (GDPR/POPIA) — processing only proceeds
where valid consent (or another lawful basis) exists, and withdrawal is honoured across the
platform. Prevents unlawful-processing penalties.

## B. Technical Purpose
A consent registry with purpose-scoped, versioned consent records, checked at every processing
boundary and integrated with retention (#47) + cross-border (#50).

## C. Architecture Design
- **Control plane:** consent registry + checker.
- **Data plane:** consent check gates processing.
- **Compliance:** dominant.
- **Security:** withdrawal propagates immediately.

```mermaid
sequenceDiagram
  participant Proc as Processing action
  participant CG as Consent Governance
  Proc->>CG: check(subject, purpose)
  alt valid consent / lawful basis
    CG-->>Proc: ALLOW
  else none/withdrawn
    CG-->>Proc: DENY (fail-closed)
  end
```

## D. Components
Consent registry, purpose taxonomy, consent-capture UI/API, processing-boundary checker,
withdrawal propagator, lawful-basis fallback resolver.

## E. APIs
```
POST /api/v1/consent                     # record consent
POST /api/v1/consent/{id}/withdraw
GET  /api/v1/consent/check?subject=..&purpose=..
```

## F. Event Contracts
`korenet.consent.granted.v1`, `korenet.consent.withdrawn.v1`,
`korenet.consent.processing.denied.v1`.

## G. Data Models
```sql
CREATE TABLE compliance.consent (
  consent_id UUID PRIMARY KEY, subject_ref TEXT, purpose TEXT, basis TEXT, version TEXT,
  granted_at TIMESTAMPTZ, withdrawn_at TIMESTAMPTZ, state TEXT);
```

## H. Security Controls
Subject identity verified; consent records immutable per version; withdrawal immediate + propagated.

## I. Governance Controls
No processing without valid consent/basis (fail-closed); purpose limitation enforced;
withdrawal triggers retention review (#47).

## J. Audit Controls
Consent lifecycle anchored; processing-denials logged; demonstrable-consent report for regulators.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** consent registry + check at one processing boundary.
**Phase 2 — Production:** purpose taxonomy; withdrawal propagation; lawful-basis fallback.
**Phase 3 — Scale:** all processing boundaries; retention integration (#47); cross-border (#50).
**Phase 4 — Enterprise:** subject self-service portal; consent receipts; automated DPIA linkage.

## L. Test Strategy
Processing without consent denied; withdrawal stops processing immediately; purpose mismatch
denied; lawful-basis fallback works.

## M. Rollout Strategy
One boundary → all boundaries → self-service.

## N. Risk Analysis
Processing after withdrawal → unlawful processing — **HIGH**.

## O. Safer Alternative
Fail-closed on missing/ambiguous consent; withdrawal checked live at each processing boundary
(not cached stale); purpose-limitation strictly enforced.
