# Rank 11 · #27 — Human-in-the-Loop Governance

**TITLE:** Human-in-the-Loop (HITL) Governance Gate
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.30

## A. Business Value
Guarantees a qualified human confirms every high-consequence action before execution —
the operational realization of KoreNet MACHINE LAW ("no silent execution"). Prevents
autonomous agents from moving money or arming go-live without accountable human intent.

## B. Technical Purpose
Insert an auditable human-decision checkpoint (Teams adaptive card / portal) between an
agent's proposal and the gated runbook, tied to the Approval Matrix (#25) and the
`CONFIRM RUNBOOK EXECUTION: <id>` phrase + PNR preflight.

## C. Architecture Design
- **Control plane:** HITL orchestration service.
- **Data plane:** proposal → human decision → runbook token.
- **Governance:** dominant — the confirmation gate.
- **Security/Compliance:** human identity bound to decision + anchored.

```mermaid
sequenceDiagram
  participant Agent
  participant HITL as HITL Service
  participant Graph as MS Graph (Teams)
  participant Op as Human Operator
  participant RBX as Runbook Executor
  Agent->>HITL: propose(action, evidence, correlationId)
  HITL->>Graph: adaptive card (context + confirm phrase)
  Op->>Graph: types CONFIRM RUNBOOK EXECUTION: <id>
  Graph-->>HITL: signed decision (operator identity)
  HITL->>RBX: execute(runbookId, phrase, token) [PNR preflight]
```

## D. Components
HITL orchestrator, Teams card renderer (MS Graph), confirmation-phrase validator,
decision recorder, runbook-executor bridge.

## E. APIs
```
POST /api/v1/hitl/proposals                # open a HITL decision
POST /api/v1/hitl/proposals/{id}/confirm   # operator confirmation (phrase-validated)
GET  /api/v1/hitl/proposals/{id}
```

## F. Event Contracts
`korenet.hitl.proposed.v1`, `korenet.hitl.confirmed.v1`, `korenet.hitl.rejected.v1`,
`korenet.hitl.timeout.v1`.

## G. Data Models
```sql
CREATE TABLE governance.hitl_proposal (
  proposal_id UUID PRIMARY KEY, correlation_id UUID, action TEXT, runbook_id TEXT,
  evidence_ref TEXT, state TEXT, proposed_by TEXT, confirmed_by TEXT,
  confirm_phrase_ok BOOLEAN, opened_at TIMESTAMPTZ, decided_at TIMESTAMPTZ, expires_at TIMESTAMPTZ);
```

## H. Security Controls
Operator authenticated (JWT); exact confirmation-phrase match required (mismatch → reject +
audit); PNR preflight enforced by runbook-executor.

## I. Governance Controls
No auto-confirm; timeout → reject (fail-closed); proposer ≠ confirmer (SoD #28).

## J. Audit Controls
Proposal, card content, operator identity, phrase-match result all anchored (#70).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** proposal API + Teams card + phrase validation for one runbook class.
**Phase 2 — Production:** Approval Matrix (#25) integration; timeout/reject; anchoring.
**Phase 3 — Scale:** all gated runbooks; portal UI alternative to Teams.
**Phase 4 — Enterprise:** delegation (#26) + escalation (#39); tenant operator pools.

## L. Test Strategy
Wrong phrase → rejected + audited; timeout → fail-closed; proposer=confirmer → blocked;
PNR not-armed → runbook refused.

## M. Rollout Strategy
Single runbook class → all money/settlement runbooks → all state-changing runbooks.

## N. Risk Analysis
Alert fatigue → rubber-stamp confirmations — **MEDIUM**.

## O. Safer Alternative
Card must show decision-relevant evidence + risk score (#5); high-risk actions require
quorum (#25) not a single confirmer; periodic confirmation-quality review.
