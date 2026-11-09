# Failed Deployment Playbook

## Rollback / Roll-Forward Response

### Overview

Response to a deployment that fails readiness, degrades service, or introduces regressions.
Rollback is a decision, not a reflex — assess before reverting.

### Activation Criteria

- `deployment-health` critical failures post-rollout
- Error-rate or latency regression attributable to the new version
- Rollout stalled or partial

### Procedure

1. Freeze further rollout stages immediately
2. Assess: degraded vs broken; partial vs complete; state-touching vs stateless
3. Decide: rollback, roll-forward fix, or hold — decision recorded with correlationId
4. Execute the decision:
   - Rollback: previous known-good image; verify helm release + image digest
   - Roll-forward: hotfix through normal gates, expedited review
5. Verify `deployment-health` + `service-health` green post-action
6. Root-cause: why readiness checks passed (or were skipped)
7. `audit-write` the timeline; feed findings into deployment gates

### Hard Rules

- A deployment that touched data/schema has no trivial rollback — data compatibility is assessed first
- Never rollback over in-flight financial traffic without draining
- Post-mortem is mandatory for any customer-facing rollback
