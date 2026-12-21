# Rank 33 · #8 — Agent Lifecycle Management

**TITLE:** Agent Lifecycle Management
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.90

## A. Business Value
Governs the full lifecycle of every fleet agent — onboard, activate, suspend, upgrade,
retire — with controls at each transition. No orphaned, stale, or ungoverned agents; clean
retirement removes all access.

## B. Technical Purpose
A state machine for agent existence integrated with the Identity Registry (#7), permission
boundaries (#69), and version governance (#9), enforcing gated transitions.

## C. Architecture Design
- **Control plane:** lifecycle service.
- **Data plane:** agent state + transition log.
- **Governance:** each transition gated.
- **Security:** retirement revokes identity + grants + certs.

```mermaid
stateDiagram-v2
  [*] --> Onboarding
  Onboarding --> Active: attested (#7) + boundary set (#69)
  Active --> Suspended: incident / policy
  Suspended --> Active: cleared (gated)
  Active --> Upgrading: version change (#9)
  Upgrading --> Active
  Active --> Retiring: decommission
  Retiring --> Retired: revoke identity/grants/certs
  Retired --> [*]
```

## D. Components
Lifecycle state machine, onboarding workflow, suspension handler, retirement revoker (identity
#7, grants, certs, CRL), version-change hook (#9).

## E. APIs
```
POST /api/v1/agents/{id}/lifecycle/transition   # gated {toState}
GET  /api/v1/agents/{id}/lifecycle
```

## F. Event Contracts
`korenet.agent.onboarded.v1`, `korenet.agent.suspended.v1`, `korenet.agent.retired.v1`.

## G. Data Models
```sql
CREATE TABLE identity.agent_lifecycle (
  agent_id TEXT PRIMARY KEY, state TEXT, since TIMESTAMPTZ);
CREATE TABLE identity.agent_lifecycle_log (
  agent_id TEXT, seq INT, from_state TEXT, to_state TEXT, actor_sub TEXT, at TIMESTAMPTZ,
  PRIMARY KEY(agent_id, seq));
```

## H. Security Controls
Retirement is complete (identity revoked, certs invalidated, grants removed, CRL updated);
suspension immediately blocks all authz.

## I. Governance Controls
Every transition gated (#25); onboarding requires attestation + boundary definition first.

## J. Audit Controls
Lifecycle log anchored; orphaned-agent detector reconciles against fleet YAML (#7).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** state model + onboard/activate/retire with identity revocation on retire.
**Phase 2 — Production:** suspension (immediate authz block); gated transitions.
**Phase 3 — Scale:** upgrade hook (#9); orphan detector; lifecycle dashboards.
**Phase 4 — Enterprise:** automated onboarding pipeline; tenant agent pools.

## L. Test Strategy
Retire revokes all access (no residual grant/cert); suspend blocks immediately; illegal
transition rejected; orphan detected.

## M. Rollout Strategy
Onboard/retire → suspend → upgrade automation.

## N. Risk Analysis
Incomplete retirement leaves residual access — **HIGH**.

## O. Safer Alternative
Retirement runs a revocation checklist verified by an independent reconciler; residual access
detection alerts until zero; suspend defaults to full block, not partial.
