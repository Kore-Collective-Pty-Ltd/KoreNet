# M03 API Rollout Gate Repair Evidence — 2026-12-12

## Scope

Mission M03 required the liveness image containing the Redis-backed fleet heartbeat store and Service Bus heartbeat consumer to roll out to `default/korenet-korenet-api` under the governed runbook path.

## First governed execution

- Runbook: `RB-DEFAULT-KORENET-API-ROLLOUT-001`
- Correlation ID: `c282b85f-ea89-428c-847c-2518a3b2c2be`
- Target image: `korenetsacr.azurecr.io/korenet-api@sha256:f9e6e35a5f196a2cce9f189d0cec8063d4aca0879f8da3806c36194d6fb4f8c1`
- Rollback image: `korenetsacr.azurecr.io/korenet-api@sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee`
- Approval: RS256 envelope accepted by the executor at `2026-12-12T09:46:48.683Z`; authorization logged at `09:46:51.423Z`.
- Executor outcome at `09:50:39.178Z`: `FAILED` after automatic rollback.

Executor-logged gate verdicts:

```json
{
  "rollout": "COMPLETED",
  "deploymentRead": "COMPLETED",
  "imageMatches": true,
  "bindingsVerified": true,
  "serviceHealth": "COMPLETED",
  "publicHealth": "FAILED",
  "rollbackSet": "COMPLETED",
  "rollbackRollout": "COMPLETED"
}
```

## Root cause

The rollout itself converged and the direct service health gate passed. The failed gate was the executor's hard-coded public URL `https://api.korenet.cloud/api/health`.

That URL is not the .NET API health surface in the currently verified split-brain topology. A live probe after rollback returned:

- `https://api.korenet.cloud/api/health` → HTTP 404, body `{"detail":"Not Found"}` (FastAPI-style response)
- `https://api.korenet.cloud/health` → HTTP 200 with .NET health entries including `korenet`, `sqlserver`, `redis`, and `teams-approval-persistence`

Thus the first execution did **not** evidence a defective liveness image. It evidenced a defective executor gate: the gate measured the wrong public path and rolled back a rollout whose Kubernetes rollout, image verification, binding verification, and direct service health checks had passed.

A later duplicate submission with the same approval envelope was correctly rejected as `APPROVAL_REPLAYED`; this is replay protection working as designed, not a second rollout attempt.

## Repair

Commit `09732ac3216` (`runbooks: probe canonical API health surface`) changed the API rollout adapters to probe:

```text
https://api.korenet.cloud/health
```

Files changed:

- `Tools/runbook-executor/src/defaultKoreNetApiRolloutRunbook.ts`
- `Tools/runbook-executor/src/defaultAppKoreNetApiRolloutRunbook.ts`
- `Tools/runbook-executor/src/apiDeploymentRolloutRunbook.ts`
- corresponding adapter tests

Verification before commit:

- `npm test -- --runTestsByPath src/defaultAppKoreNetApiRolloutRunbook.test.ts src/apiDeploymentRolloutRunbook.test.ts --runInBand` — 2 suites passed, 11 tests passed
- `npm run typecheck` — passed

## Evidence status

- Cluster evidence: executor logs, Kubernetes ReplicaSet/event state, live HTTP probes.
- No financial state changed.
- No credential or secret material is present in this evidence file.
- The first image was rolled back by design after the incorrect public-health gate failed; re-rollout requires the repaired executor image and a fresh approval envelope.
