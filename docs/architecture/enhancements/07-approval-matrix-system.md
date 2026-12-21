# Rank 06 · #25 — Approval Matrix System

**TITLE:** Declarative Approval Matrix & Authority Resolution
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.40

## A. Business Value
Codifies who must approve what, at which amount/risk thresholds, with how many approvers —
the authority backbone for deal pipelines, policy publishing, and every gated runbook.
Removes ad-hoc approval logic scattered across services.

## B. Technical Purpose
Resolve, for a given action + context (amount, corridor, risk tier), the required approver
roles, quorum, ordering, and SoD constraints; drive Human-in-the-Loop (#27).

## C. Architecture Design
- **Control plane:** matrix definition + resolver service.
- **Data plane:** consulted before any gated runbook executes.
- **Governance:** the authority source-of-truth; integrates the tiered-authority policy (`docs/governance/agent-authority-tiers.md`).
- **Security/Compliance:** enforces quorum + SoD; every approval anchored.

```mermaid
sequenceDiagram
  participant Svc as Requesting Service
  participant AM as Approval Matrix
  participant Graph as MS Graph (Teams)
  participant RBX as Runbook Executor
  Svc->>AM: resolve(action, context) -> {roles, quorum, sod}
  AM->>Graph: request approvals (Teams adaptive card)
  Graph-->>AM: approvals collected (distinct approvers)
  AM-->>Svc: APPROVED (all constraints met)
  Svc->>RBX: propose runbook (with approval token)
```

## D. Components
Matrix registry, authority resolver, quorum tracker, MS Graph approval requester,
approval-token issuer (short-lived, signed).

## E. APIs
```
POST /api/v1/approvals/resolve       # action+context -> requirement
POST /api/v1/approvals               # open an approval request
POST /api/v1/approvals/{id}/decision # approver casts decision (authn required)
GET  /api/v1/approvals/{id}          # status + collected approvals
```

## F. Event Contracts
`korenet.approval.requested.v1`, `korenet.approval.granted.v1`,
`korenet.approval.denied.v1`, `korenet.approval.expired.v1`.

## G. Data Models
```sql
CREATE TABLE governance.approval_rule (
  rule_id UUID PRIMARY KEY, action TEXT, min_amount NUMERIC, max_amount NUMERIC,
  risk_tier TEXT, required_roles TEXT[], quorum INT, sod_distinct BOOLEAN, ordered BOOLEAN);
CREATE TABLE governance.approval_request (
  request_id UUID PRIMARY KEY, correlation_id UUID, action TEXT, context JSONB,
  rule_id UUID, state TEXT, opened_at TIMESTAMPTZ, expires_at TIMESTAMPTZ);
CREATE TABLE governance.approval_decision (
  request_id UUID, approver_sub TEXT, role TEXT, decision TEXT, at TIMESTAMPTZ,
  PRIMARY KEY(request_id, approver_sub));  -- distinct approver enforced by PK
```

## H. Security Controls
Approver authenticated via unified JWT; approval token short-lived + LICK-signed;
self-approval blocked (requester ∉ approvers).

## I. Governance Controls
Matrix changes are themselves gated (they are policy); quorum + SoD enforced in-DB.

## J. Audit Controls
Every request/decision anchored; approval token bound to a single runbook execution +
correlationId (single-use).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** rule schema + resolver; single-approver actions.
**Phase 2 — Production:** MS Graph Teams approval cards; quorum + SoD; token issuance to runbook-executor.
**Phase 3 — Scale:** amount/risk-tier bands; ordered approvals; delegation (#26).
**Phase 4 — Enterprise:** tenant-scoped matrices; escalation (#39) integration.

## L. Test Strategy
Resolver returns correct requirement per band; self-approval rejected; quorum-not-met →
runbook rejected; expired request → denied.

## M. Rollout Strategy
Shadow (resolve + log) → enforce on policy-publish → enforce on all gated runbooks.

## N. Risk Analysis
Misconfigured matrix under-requires approvals on money paths — **HIGH**.

## O. Safer Alternative
Default rule = highest quorum + SoD when no rule matches (fail-closed); matrix changes
require the matrix's own top-tier approval; dry-run diff on every matrix change.
