# Rank 35 · #35 — Approval Routing Engine

**TITLE:** Approval Routing Engine
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.85

## A. Business Value
Routes each approval to the right approver(s) automatically — by role, availability, workload,
delegation (#26), and escalation (#39) — so approvals don't stall on absent or overloaded
individuals. Cuts deal cycle time while preserving control.

## B. Technical Purpose
Given an approval requirement from the Approval Matrix (#25), resolve concrete approver
identities, dispatch via MS Graph/Teams, track responses, and re-route on timeout.

## C. Architecture Design
- **Control plane:** routing engine.
- **Data plane:** approval dispatch + response tracking.
- **Governance:** routing cannot reduce required quorum/SoD.
- **Observability:** approval latency + bottleneck analytics.

```mermaid
sequenceDiagram
  participant AM as Approval Matrix (#25)
  participant RE as Routing Engine
  participant Dir as Directory (roles/avail)
  participant Graph as Teams
  AM->>RE: requirement {roles, quorum}
  RE->>Dir: resolve eligible approvers (excl. SoD conflicts)
  RE->>Graph: dispatch to selected approvers
  Note over RE: timeout -> escalate (#39) / re-route
```

## D. Components
Routing engine, approver directory (roles/availability), eligibility filter (SoD #28 +
delegation #26), dispatcher (MS Graph), timeout/escalation handler.

## E. APIs
```
POST /api/v1/routing/dispatch      # requirement -> selected approvers
GET  /api/v1/routing/{requestId}   # routing state
POST /api/v1/routing/{requestId}/reroute
```

## F. Event Contracts
`korenet.approval.routed.v1`, `korenet.approval.rerouted.v1`, `korenet.approval.escalated.v1`.

## G. Data Models
```sql
CREATE TABLE governance.approval_routing (
  request_id UUID, candidate_sub TEXT, dispatched_at TIMESTAMPTZ, responded_at TIMESTAMPTZ,
  status TEXT, PRIMARY KEY(request_id, candidate_sub));
```

## H. Security Controls
Only eligible, non-conflicted approvers selected; routing never lowers quorum.

## I. Governance Controls
SoD (#28) filters candidates; delegation (#26) honoured; escalation (#39) on timeout.

## J. Audit Controls
Routing decisions + dispatches + responses logged; bottleneck reports for governance review.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** static role→approver routing with Teams dispatch.
**Phase 2 — Production:** eligibility filter (SoD/delegation); response tracking; timeout re-route.
**Phase 3 — Scale:** availability/workload balancing; escalation (#39); analytics.
**Phase 4 — Enterprise:** tenant approver pools; ML load prediction.

## L. Test Strategy
SoD-conflicted candidate excluded; quorum preserved; timeout triggers escalation; delegate
receives routed request.

## M. Rollout Strategy
Static routing → eligibility filtering → load balancing.

## N. Risk Analysis
Routing to wrong/ineligible approver — **MEDIUM**.

## O. Safer Alternative
Eligibility computed server-side from authoritative directory + SoD; if no eligible approver,
escalate (never auto-approve); quorum invariant enforced by #25 not routing.
