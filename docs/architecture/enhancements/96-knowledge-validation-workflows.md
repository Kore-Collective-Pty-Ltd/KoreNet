# Rank 95 · #79 — Knowledge Validation Workflows

**TITLE:** Knowledge Validation Workflows
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.05

## A. Business Value
Ensures knowledge entering the enterprise memory/RAG (#71/#75) is reviewed, verified, and
approved before agents rely on it — no unverified or low-quality knowledge drives decisions.
Human + automated validation gate on institutional knowledge.

## B. Technical Purpose
A gated workflow to validate new/updated knowledge (source authority, accuracy, consistency,
classification) before it becomes retrievable, with periodic revalidation.

## C. Architecture Design
- **Control plane:** validation workflow.
- **Data plane:** knowledge staged → validated → published.
- **Compliance:** knowledge quality gate.

```mermaid
stateDiagram-v2
  [*] --> Staged
  Staged --> AutoChecked: DQ (#77) + provenance (#74)
  AutoChecked --> HumanReview: sensitive/low-confidence
  HumanReview --> Published: approved
  AutoChecked --> Published: high-confidence + authoritative
  Published --> Revalidation: periodic
  HumanReview --> Rejected: rejected
```

## D. Components
Validation workflow engine, auto-checks (DQ #77, provenance #74, consistency #78), human-review
task (HITL), publication gate, revalidation scheduler.

## E. APIs
```
POST /api/v1/knowledge/validate        # submit for validation
POST /api/v1/knowledge/{id}/approve    # gated (reviewer)
GET  /api/v1/knowledge/{id}/status
```

## F. Event Contracts
`korenet.knowledge.validation.started.v1`, `korenet.knowledge.published.v1`,
`korenet.knowledge.rejected.v1`.

## G. Data Models
```sql
CREATE TABLE knowledge.validation (
  knowledge_id UUID PRIMARY KEY, state TEXT, auto_checks JSONB, reviewer_sub TEXT,
  decision TEXT, submitted_at TIMESTAMPTZ, decided_at TIMESTAMPTZ, revalidate_at TIMESTAMPTZ);
```

## H. Security Controls
Only published knowledge retrievable (#75); source authority verified (#74); classification set
before publish.

## I. Governance Controls
Sensitive/low-confidence knowledge requires human review; unverified knowledge not retrievable
(fail-closed); periodic revalidation.

## J. Audit Controls
Validation decisions anchored; provenance retained; revalidation tracked.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** staging + auto-checks (provenance/DQ) + publish gate.
**Phase 2 — Production:** human review for sensitive; classification; RAG (#75) reads only published.
**Phase 3 — Scale:** revalidation scheduler; consistency (#78); bulk validation.
**Phase 4 — Enterprise:** SME review routing; knowledge freshness SLAs.

## L. Test Strategy
Unvalidated knowledge not retrievable; sensitive requires review; auto-checks gate publish;
revalidation triggers.

## M. Rollout Strategy
Auto-checks → human review → revalidation.

## N. Risk Analysis
Unverified knowledge relied upon in a decision — **MEDIUM**.

## O. Safer Alternative
Fail-closed: only Published knowledge is retrievable by agents; sensitive knowledge always
human-reviewed; stale-past-revalidation knowledge auto-unpublished pending re-review.
