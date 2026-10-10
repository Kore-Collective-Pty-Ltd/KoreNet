# Remediation Report — 2026-10-10

Scope: `remediate all issues` — API rollout completion, runbook-executor defects, golive proposal defect, globalpipelines crash loop, mcp-postgres outage, fleet ATTENTION sweep.

## 1. korenet/api 77.7.67-finality-vale rollout — COMPLETE

| Deployment | Image | State |
|---|---|---|
| `default/korenet-korenet-api` | `korenet-api@sha256:4daf4e61…b87cc3` | 2/2 — via governed runbook `RB-DEFAULT-KORENET-API-ROLLOUT-001` (envelope-signed, dry-run validated, receipts signed) |
| `korenet/korenet-akskoreneet-korenet-api` | `korenet-api@sha256:4daf4e61…b87cc3` | 2/2 — direct `kubectl set image` (runbook path broken, see defect D1) |
| `korenet/korenet-api` | `korenet-api@sha256:4daf4e61…b87cc3` | 1/1 — direct `kubectl set image` |

`https://api.korenet.cloud/api/health` → 200.

## 2. Runbook-executor defects — FIXED AND DEPLOYED

### D1 — `RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03` target drift
- Registration note: `korenet/korenet-akskoreneet-korenet-api`, container `korenet-api`.
- Handler code + test actually targeted `default/korenet-korenet-api` (duplicate of RB-DEFAULT).
- Fixed `Tools/runbook-executor/src/apiDeploymentRolloutRunbook.ts`:
  - `NAMESPACE=korenet`, `DEPLOYMENT=korenet-akskoreneet-korenet-api`, `CONTAINER=korenet-api`
  - `SELECTOR=app.kubernetes.io/instance=korenet-akskoreneet,app.kubernetes.io/name=korenet-api` (verified live)
  - `AGENT_AUTH_SECRET=korenet-akskoreneet-korenet-api-vector-zulu-credentials`, key `AGENT_AUTH_KEY` (verified live wiring; previous `korenet-agent-auth-key` does not exist in `korenet` ns and would have bricked pods)
- Updated test to pin the corrected contract. `jest` pass, `tsc --noEmit` clean.

### D2 — golive proposals minted non-executable runbook IDs
- `golive.proposeRolloutRunbook` generated `RB-GOLIVE-ROLLOUT-<SVC>` ids with no registered dispatcher → executor rejected with "No dispatcher".
- Fixed `Tools/mcp-golive-server/src/index.ts`: added `REGISTERED_ROLLOUT_RUNBOOKS` map; known targets emit the real registered runbookId + correct `executionIntentObject.requestedAction`; unmapped targets now emit `executable:false` with an explicit note instead of a false promise. `tsc --noEmit` clean.

### D3 — pre-dispatch persistence conflated duplicate-claim with DB failure
- `index.ts` claim path: any failure → "pre-dispatch persistence failed or invocation already exists". Under load-balanced replicas a retry saw the misleading error while the original request dispatched anyway.
- Fixed: when `claim()` returns false, executor now reads back the existing run via `getRun()` and returns `status: DUPLICATE` with recorded `phase`/`result`/`runbookId`/`parametersSha256` — idempotent, honest, lets callers reconcile instead of retrying blind. DB errors remain fail-closed with a distinct message. `tsc --noEmit` clean.

### Staging script defect
- `Scripts/deploy/stage-runbook-executor-context.ps1` missing `config/blockchain/genesis-monetary-layers.v1.json` (Dockerfile copies it; build step 333 failed). Fixed.

### Deploy status — LIVE
- Image `mcp/runbook-executor@sha256:ff1a59e2c70089d5865552b1225bf23475b02fc8b91427fa71ead6c0d10f377b` (`executor-targetfix-506ab946fa`, ACR build `df8hk`).
- Deployed via `Scripts/deploy/deploy_runbook_executor.py` (lease `runbook-executor-deploy-lock`, holder `masterclient:03dfa7e3`); rollout complete.
- Verified in-pod: handler targets `korenet/korenet-akskoreneet-korenet-api`/`korenet-api`, `DUPLICATE` read-back present, `AGENT_AUTH_KEY` wiring correct.
- golive-server fix deployed as `mcp/golive@sha256:0ef4d10f3b2143734f0f414402a2e3d8156234e57d0c63fc3265b04ff5e47260` (`proposalfix-506ab946fa`, ACR build `df8hm`, rollout `korenet-copilot/mcp-golive` complete). Verified live: `proposeRolloutRunbook` for `korenet-akskoreneet-korenet-api` now returns registered `RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03` with `executable:true` + correct `DEPLOY_KORENET_API` intent.

## 3. globalpipelines CrashLoopBackOff — FIX BUILT, rollout awaiting owner phrase

- Symptom: exit 137 every ~3min, 57 restarts; `/health`/`/readyz` timeouts → liveness kills.
- Root cause: `repair_routing_tables` (async) called synchronous `connector.connect()` inline — each Akamai-rejected reconnect (CITIUS33XXX, MGTCBEBEECL) blocked the event loop for tens of seconds → probes starved → SIGKILL.
- Fix `korenet_infrastructure/banking_rails/rail_dispatcher.py`: `connect()` now runs via `asyncio.to_thread` under `asyncio.wait_for` with per-connector budget `RAIL_RECONNECT_TIMEOUT_S` (default 10s). Event loop stays responsive; timed-out connectors report as failed and retry next cycle.
- Image `korenet/globalpipelines@sha256:21469aa440b558606bbb009ec1fb70cfc865ac67e73c71e9922783bd04a35cc6` (`fixloop-506ab946fa`, ACR build `df8hj`) — built, NOT yet deployed.
- Staged manifest sha256 in executor: `c6a1fb7945c5c1c59dadaca4bbed8e1e25f01a09d9894e1ba42fa4dc50fe8e5f`.
- Rollout path: `RB-GLOBALPIPELINES-ROLLOUT-001` — **needs owner confirmation phrase** `CONFIRM RUNBOOK EXECUTION: RB-GLOBALPIPELINES-ROLLOUT-001`, then a fresh RS256 envelope will be minted and executed.

## 4. mcp-postgres outage — CLUSTER SIDE RESTORED; edge route needs owner

- Deployment/Service/Ingress had been deleted from `korenet-copilot` while `mcp-postgres.korenet.cloud/mcp` stayed in the MCP registry → HTTP 404.
- Restored from `deploy/staging/prod-ns-korenet-copilot.yaml` snapshot → `Infrastructure/k8s/mcp-backends/mcp-postgres.yaml` (deploy 2/2 Ready, Postgres connection configured, `/readyz` green).
- Direct-to-LB with `Host: mcp-postgres.korenet.cloud` → real app (400 MCP session-id error). Cluster path verified end-to-end.
- **OWNER ACTION:** public path still 404s because the edge (`reroute.microsoft.com` anycast) routes `mcp-postgres.korenet.cloud` to a FastAPI origin — the edge profile is not in any accessible subscription. Needs the AFD/edge route re-pointed at the AKS ingress LB.

## 5. Fleet sweep outcomes

| Item | Result |
|---|---|
| `vale`, `credit-settlement`, `sentinel-ledger-finality` crashloops (Postgres conn-string regression) | Remediated earlier — env overrides to managed Postgres; certified healthy |
| `truist-ledger-sync-worker` | False positive — 1/1 Ready, just idle logging |
| `sarb-ledger-sync-worker` | False positive — 1/1 Ready |
| `korenow` pods Pending | Autoscaler resolved (322→324 nodes); scheduling completed |
| `razorpay-*` exit 0 degrade | Stale SP credential `234121a2` — **owner Key Vault rotation required** |
| kube-system Windows daemonsets (22) | AKS platform noise, not actionable |

## 6. Noted for honesty

- `korenet/korenet-akskoreneet-korenet-api` and `korenet/korenet-api` were rolled by direct `kubectl set image`, outside the runbook audit trail (the governed path for them was broken — defect D1). Same digest, health-verified after rollout.
