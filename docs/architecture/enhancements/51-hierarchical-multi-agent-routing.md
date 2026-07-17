# Rank 50 · #11 — Hierarchical Multi-Agent Routing

**TITLE:** Hierarchical Multi-Agent Routing
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
Routes work through a governed agent hierarchy (apex orchestrators → domain commanders →
specialist agents) so complex tasks decompose to the right specialist while authority and
gates are enforced at each tier. Matches KoreNet's existing fleet command structure.

## B. Technical Purpose
Tier-aware routing where each hop enforces the authority-tier policy
(`docs/governance/agent-authority-tiers.md`), and Tier-2 (money/settlement) work always
escalates to a gated path — never actioned autonomously by a lower tier.

## C. Architecture Design
- **Control plane:** routing orchestrator + hierarchy model.
- **Data plane:** task delegation between tiers.
- **Governance:** tier authority enforced per hop.
- **Observability:** routing tree + per-hop latency.

```mermaid
C4Component
  title Hierarchical Routing
  Container(apex,"Apex Orchestrator","","Sovereign Cloud / Commander")
  Container(dom,"Domain Commander","","Admiral Togo / Lord Vader")
  Container(spec,"Specialist Agents","","fleet")
  Rel(apex,dom,"delegate (tier-checked)")
  Rel(dom,spec,"delegate (tier-checked)")
  Note right of spec: Tier-2 work -> gated runbook, never autonomous
```

## D. Components
Routing orchestrator, hierarchy/authority model (from AGENTS.md + tiers doc), per-hop authz
(#61), escalation to gated path for Tier-2, delegation tracing.

## E. APIs
```
POST /api/v1/routing/hierarchical      # task -> routing plan
GET  /api/v1/routing/{taskId}/tree     # delegation tree
```

## F. Event Contracts
`korenet.routing.delegated.v1`, `korenet.routing.escalated.v1` (tier-2 → gate).

## G. Data Models
```sql
CREATE TABLE orchestration.routing_delegation (
  task_id UUID, hop INT, from_agent TEXT, to_agent TEXT, tier TEXT, at TIMESTAMPTZ,
  PRIMARY KEY(task_id, hop));
```

## H. Security Controls
Each hop re-authorized (#61); an agent cannot delegate authority it doesn't hold; Tier-2
never actioned without the gate.

## I. Governance Controls
Authority-tier policy enforced per hop; money/settlement escalates to HITL (#27) + runbook.

## J. Audit Controls
Full delegation tree anchored per task; correlationId threads the whole tree.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** two-tier routing (apex → specialist) with per-hop authz.
**Phase 2 — Production:** three-tier hierarchy; tier-2 escalation to gate.
**Phase 3 — Scale:** dynamic hierarchy from fleet registry; delegation tracing/tree.
**Phase 4 — Enterprise:** cross-tenant routing; load-aware tier selection.

## L. Test Strategy
Tier-2 work never auto-executed (always escalates); agent can't delegate beyond authority;
delegation tree complete; correlationId threaded.

## M. Rollout Strategy
Two-tier → full hierarchy → dynamic.

## N. Risk Analysis
A lower-tier agent actions money work autonomously — **CRITICAL**.

## O. Safer Alternative
Tier-2 capability is not grantable to routing at all — it can only *propose* to the runbook
gate; per-hop authz + boundaries (#69) enforce authority ceilings independently of routing logic.
