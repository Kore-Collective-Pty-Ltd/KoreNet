# Rank 52 · #13 — Skill Registry

**TITLE:** Skill Registry
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
Authoritative catalog of agent skills/capabilities (what each agent can do, with which tools,
at which authority tier) — the data behind capability routing (#12) and a governance view of
"what can the fleet actually do". Prevents capability drift and shadow skills.

## B. Technical Purpose
Register, version, and govern skill definitions (name, required tools, input/output contract,
authority tier) and bind them to agents via the Identity Registry (#7).

## C. Architecture Design
- **Control plane:** skill registry.
- **Data plane:** capability lookups for routing.
- **Governance:** skills mapped to authority tiers + tool grants.
- **Observability:** skill inventory + usage.

```mermaid
C4Component
  title Skill Registry
  ContainerDb(sr,"Skill Registry","PG","skill defs + bindings")
  Container(id,"Identity Registry (#7)","","agent<->skill binding")
  Container(cr,"Capability Routing (#12)","","consumes")
  Rel(sr,id,"bind")
  Rel(cr,sr,"lookup")
```

## D. Components
Skill registry, skill-definition schema, agent-skill binding, tool-requirement validator
(a skill can't require a tool the agent lacks), versioning.

## E. APIs
```
POST /api/v1/skills                    # register skill def (gated)
POST /api/v1/agents/{id}/skills        # bind skill to agent (validates tool grants)
GET  /api/v1/skills/{skill}/agents
```

## F. Event Contracts
`korenet.skill.registered.v1`, `korenet.skill.bound.v1`, `korenet.skill.unbound.v1`.

## G. Data Models
```sql
CREATE TABLE identity.skill (
  skill_id TEXT PRIMARY KEY, name TEXT, required_tools TEXT[], io_contract JSONB,
  authority_tier TEXT, version TEXT);
CREATE TABLE identity.agent_skill (
  agent_id TEXT, skill_id TEXT, bound_at TIMESTAMPTZ, PRIMARY KEY(agent_id, skill_id));
```

## H. Security Controls
Binding validates the agent holds all required tool grants (#7); skill authority tier ≤ agent tier.

## I. Governance Controls
Skill definitions gated + versioned; unbound/shadow capabilities flagged (reconcile with #7).

## J. Audit Controls
Registrations/bindings anchored; skill inventory auditable.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** skill registry + definitions; manual binding.
**Phase 2 — Production:** tool-requirement validation; authority-tier check; capability routing feed (#12).
**Phase 3 — Scale:** versioning; usage telemetry; shadow-skill detection.
**Phase 4 — Enterprise:** skill marketplace; per-tenant skill sets.

## L. Test Strategy
Binding rejected if agent lacks required tool; tier violation rejected; capability routing finds
bound skills; shadow skill detected.

## M. Rollout Strategy
Definitions → validated binding → routing integration.

## N. Risk Analysis
Skill bound without underlying tool grant → runtime failure or privilege gap — **MEDIUM**.

## O. Safer Alternative
Binding is only valid if grants + tier verified at bind time AND re-verified at use (grants can
be revoked); shadow-skill reconciliation continuous.
