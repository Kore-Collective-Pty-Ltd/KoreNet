# Rank 49 · #9 — Agent Version Governance

**TITLE:** Agent Version Governance
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
Controls which agent versions (manifest, prompt, tool grants, model binding) run in
production, with gated promotion and instant rollback — no unreviewed agent change reaches
production, and any regression is reversible in seconds.

## B. Technical Purpose
Version every agent definition (manifest + prompt + config + model ref), promote through
environments via gated pipeline (#94), and pin/rollback the active production version.

## C. Architecture Design
- **Control plane:** agent version registry + promotion.
- **Data plane:** active-version resolution at agent start.
- **Governance:** promotion gated + reviewed.
- **Observability:** version-in-use map + change history.

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Reviewed: PR + tests
  Reviewed --> Staged: promote (gated)
  Staged --> Production: promote (gated #94)
  Production --> Rollback: regression -> pin prev
```

## D. Components
Agent version registry, manifest/prompt differ, gated promotion pipeline (#94), version pinning,
rollback, model-binding link (#45).

## E. APIs
```
POST /api/v1/agents/{id}/versions              # register
POST /api/v1/agents/{id}/versions/{v}/promote  # gated
POST /api/v1/agents/{id}/rollback              # to prev known-good
GET  /api/v1/agents/{id}/versions/active
```

## F. Event Contracts
`korenet.agent.version.promoted.v1`, `korenet.agent.version.rolledback.v1`.

## G. Data Models
```sql
CREATE TABLE identity.agent_version (
  agent_id TEXT, version TEXT, manifest_digest BYTEA, prompt_digest BYTEA, model_version TEXT,
  env TEXT, state TEXT, promoted_by TEXT, promoted_at TIMESTAMPTZ, PRIMARY KEY(agent_id, version, env));
```

## H. Security Controls
Manifests/prompts signed; only signed + approved versions run; model binding validated (#45).

## I. Governance Controls
Promotion gated (#25/#94); prompt changes reviewed (prompt is code); rollback always available.

## J. Audit Controls
Version promotions/rollbacks anchored; active-version map auditable; decisions link to version.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** version registry + manifest signing; active-version pin.
**Phase 2 — Production:** gated promotion (dev→stg→prod); rollback.
**Phase 3 — Scale:** prompt/config diffing; model-binding link; version-in-use map.
**Phase 4 — Enterprise:** canary agent versions; A/B with governed eval (#45).

## L. Test Strategy
Unapproved version won't start; rollback restores prev; prompt change triggers review;
active-version resolution correct.

## M. Rollout Strategy
Registry + pin → gated promotion → canary.

## N. Risk Analysis
Unreviewed prompt/tool change alters agent behaviour in prod — **HIGH**.

## O. Safer Alternative
Agent runtime refuses any version not signed + approved for its env (fail-closed); prompt
treated as code (mandatory review); instant rollback pre-wired.
