---
name: golive-orchestration
description: Orchestrate KoreNet go-live, deployment, and rollout operations via the mcp-golive-server tools plus the governed runbook-executor gate. Use when checking go-live readiness (PNR-armed / kill-switch), reading deployment image + replica/rollout health per service, or proposing a health-gated image rollout with auto-rollback. Covers the apex agents (Sovereign Cloud, KoreNet Prime, The Commander) and Benjii Prime.
---

# Go-Live & Deployment Orchestration

## Overview

Enterprise toolset for orchestrating **go-live**, **deployment**, and **rollout**
across the KoreNet fleet. Read-only observability is served by `mcp-golive-server`;
every state-changing action flows through the governed **runbook-executor**
confirmation gate. Nothing here executes a rollout directly — the MCP server
*proposes*, a human *confirms*, the executor *acts*.

## Authorized agents

- Sovereign Cloud, KoreNet Prime (apex)
- The Commander (sovereign ops tactical orchestration)
- Benjii Prime (merged PRIME identity — strategic orchestration + Q.U.E.S.T. arming)

Any other agent must add the `golive.*` tools to its own `.agent.md` in a separate PR.

## Tools (mcp-golive-server)

| Tool | Access | Use it to… |
|---|---|---|
| `golive.getGoLiveReadiness` | READ | Get a `READY` / `NOT-READY` verdict from PNR armed-state + kill-switch |
| `golive.getDeploymentStatus` | READ | List image + replica status per service (optional `service` filter) with a per-deployment health gate |
| `golive.getRolloutHealth` | READ | Check whether one service's rollout is fully healthy (updated/ready/available == desired) |
| `golive.proposeRolloutRunbook` | PROPOSE (gated) | Build a LICK-signed health-gated rollout proposal (image promote + auto-rollback) and return the exact confirmation phrase |

## Golden path: promote an image to a service

1. **Readiness** — `golive.getGoLiveReadiness`. Abort unless `verdict == "READY"`
   (PNR armed, kill-switch clear).
2. **Baseline** — `golive.getDeploymentStatus { service }`. Record the current
   image + `healthGate` so you have a known-good to roll back to.
3. **Propose** — `golive.proposeRolloutRunbook { service, image, namespace?, healthTimeoutSeconds? }`.
   This returns:
   - `runbookId` (e.g. `RB-GOLIVE-ROLLOUT-KORENET-INFRASTRUCTURE-FASTAPI`)
   - `parameters` (health-gated rolling strategy, `autoRollbackOnFailure: true`)
   - `confirmationPhrase` = `CONFIRM RUNBOOK EXECUTION: <runbookId>`
   - a `lick` envelope (signature / timestamp / nonce)
4. **Human confirmation gate** — present the proposal to the operator. The agent
   MUST NOT self-supply the phrase. Only when the human returns the EXACT phrase
   do you call the runbook-executor:
   `runbooks.execute(runbookId, parameters, confirmationPhrase, correlationId)`.
5. **Verify** — after execution, `golive.getRolloutHealth { service }` until
   `healthy == true`. If the executor reports the health gate was missed, it has
   already auto-rolled-back to the previous ready ReplicaSet; re-read
   `getDeploymentStatus` to confirm the known-good image is serving.

## Fail-closed rules

- If `golive.getGoLiveReadiness` is `NOT-READY`, do not propose or execute any rollout.
- A proposal is advisory only; it changes nothing. Treat a missing/short
  confirmation phrase as a hard stop (the executor rejects it and publishes a
  `RUNBOOK_EXECUTION_REJECTED` event to `korenet-infrastructure-errors`).
- Every step carries a `correlationId`; thread it through readiness → status →
  proposal → execution → verification so the whole go-live is auditable.
- Never bypass the runbook-executor. Never use `kubectl set image` / `rollout`
  directly from an agent — that is the executor's job under the confirmation gate.

## Doctrine cross-refs

- Confirmation gate + PNR preflight: `AGENTS.md` → "Confirmation Gate Protocol",
  "PNR Preflight Gate (Slice E)".
- Error routing: infrastructure failures → `korenet-infrastructure-errors`.
- The `golive.*` tools are LICK-HMAC signed and PNR-preflight gated exactly like
  `koreoracle.*` / `runbooks.*`.
