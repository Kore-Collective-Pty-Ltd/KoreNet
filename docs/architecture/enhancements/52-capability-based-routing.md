# Rank 51 · #12 — Capability-Based Routing

**TITLE:** Capability-Based Routing
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
Routes each task to the agent that declares (and is authorized for) the required capability —
not by hard-coded names — so the fleet adapts as agents are added/retired and tasks always
reach a capable, permitted handler.

## B. Technical Purpose
Match task-required capabilities against the Skill Registry (#13) + agent grants (#7),
filtered by permission boundaries (#69) and trust (#10), selecting the best eligible agent.

## C. Architecture Design
- **Control plane:** capability matcher.
- **Data plane:** task → capable-agent selection → dispatch.
- **Governance:** only authorized+bounded agents eligible.
- **Observability:** capability supply/demand map.

```mermaid
C4Component
  title Capability Routing
  Container(cm,"Capability Matcher","","required caps -> eligible agents")
  Container(sk,"Skill Registry (#13)","","agent capabilities")
  Container(bnd,"Boundaries (#69)","","eligibility filter")
  Rel(cm,sk,"lookup capable")
  Rel(cm,bnd,"filter authorized")
```

## D. Components
Capability matcher, capability→agent index (#13), eligibility filter (grants #7, boundary #69,
trust #10), selection strategy (load/latency), dispatcher.

## E. APIs
```
POST /api/v1/routing/capability       # {requiredCapabilities, context} -> selected agent
GET  /api/v1/routing/capabilities/{cap}/agents
```

## F. Event Contracts
`korenet.routing.capability.matched.v1`, `korenet.routing.no_capable_agent.v1`.

## G. Data Models
Reuses `identity.agent_tool_grant` (#7) + Skill Registry (#13); adds selection log:
```sql
CREATE TABLE orchestration.capability_route (
  task_id UUID PRIMARY KEY, required_caps TEXT[], selected_agent TEXT, candidates TEXT[], at TIMESTAMPTZ);
```

## H. Security Controls
Only agents with the granted capability AND within boundary selected; unauthorized capability
requests rejected.

## I. Governance Controls
Capability claims verified against grants (#7), not self-declared trust; no-capable-agent →
escalate (never force an unqualified agent).

## J. Audit Controls
Selection + candidate set logged; no-capable-agent events tracked.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** static capability→agent index; exact-match routing.
**Phase 2 — Production:** eligibility filter (grants/boundary); selection strategy.
**Phase 3 — Scale:** load/latency-aware selection; trust weighting (#10); supply/demand map.
**Phase 4 — Enterprise:** capability SLAs; auto-scale capability supply.

## L. Test Strategy
Task routed only to capable+authorized agent; boundary-excluded agent not selected; no capable
agent → escalate; selection deterministic given inputs.

## M. Rollout Strategy
Exact-match → filtered → load-aware.

## N. Risk Analysis
Routing to an agent lacking real capability → task failure — **MEDIUM**.

## O. Safer Alternative
Capability verified from authoritative grants + registry (never self-asserted); on ambiguity
prefer escalation over guessing; boundary filter is authoritative eligibility gate.
