# Handoff — From Convergence Session (2026-12-11)

> **REGENERATED 2026-12-13.** The original handoff was lost when the
> `korenet-kalef-mission-wt` worktree was deleted without committing. This file
> is an honest reconstruction of inter-session state; items marked
> `owner-declared` remain owner-declared and nothing here is bank-confirmed.

## Coordination rules
- Re-stage before every commit with scoped pathspecs — never `git add -A`.
- kubectl context: `akskoreneet` — verify before every cluster operation.
- LICK key from Key Vault reference only; never inline; never the default.
- Evidence discipline is absolute.

## What exists (verified this session)
- `korenet-korenet-api` on corrected outbox image `korenet-api@sha256:d3d6…` — 2/2 Ready, `/health/ready` 200, outbox empty.
- Fleet heartbeats: 56/56 `agent-reported`, fresh ≤75s, via per-agent LICK keys.
- LIFE ladder all-GREEN (ratio 1.0) — sealed evidence under `deployments/sovereign_evidence/`.
- M08 China vault reconciliation: `8ede1bf0f24`, `BKCHCNBJ_CNY_CORRIDOR` canonical.
- Bank agent-nodes: 37 deployments, real conduit code; 7 missing `rail-events`
  subscriptions created 2026-12-13.

## Collision points
- `Tools/runbook-executor/` — approval-envelope signing; mint a fresh RS256
  envelope + nonce per execution (nonce reuse → APPROVAL_REPLAYED).
- `MSTeamsNotification.Module/` and `services/shared/agent_self_heartbeat.py` —
  heartbeat emission paths; integrate, do not duplicate.
- `deployments/sovereign_evidence/` — append-only evidence; never rewrite.

## Bunkers note
Engage with the owner's framework seriously AND keep the registry honest —
both, not one or the other.

## Known open items at regeneration
- M02 API unification: design drafted at
  `docs/architecture/M02-API-UNIFICATION-DESIGN-2026-12-12.md`; owner approval pending.
- K-ALEF fleet-registry entry: needs `fleet-kalef-lick-hmac-key` in koreconfigsa
  + registry JSON + image rebuild.
- `APPROVAL_REPLAYED` multi-replica nonce race — audit anomaly, recorded.
- `golive_getDeploymentStatus` backend `ECONNREFUSED 10.0.156.203:8080`.
