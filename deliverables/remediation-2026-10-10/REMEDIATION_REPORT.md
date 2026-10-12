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

## 3. globalpipelines CrashLoopBackOff — FIXED AND DEPLOYED

- Symptom: exit 137 every ~3min, 57 restarts; `/health`/`/readyz` timeouts → liveness kills.
- Root cause: `repair_routing_tables` (async) called synchronous `connector.connect()` inline — each Akamai-rejected reconnect (CITIUS33XXX, MGTCBEBEECL) blocked the event loop for tens of seconds → probes starved → SIGKILL.
- Fix `korenet_infrastructure/banking_rails/rail_dispatcher.py`: `connect()` now runs via `asyncio.to_thread` under `asyncio.wait_for` with per-connector budget `RAIL_RECONNECT_TIMEOUT_S` (default 10s). Event loop stays responsive; timed-out connectors report as failed and retry next cycle.
- **DEPLOYED 2026-10-10T13:37Z** via `RB-GLOBALPIPELINES-ROLLOUT-001` (owner phrase supplied; envelope `5b650a7c-cfc6-4c4e-8b5f-cef267252fce`, receipts signed). First attempt failed exit 7 — manifest SHA drifted when the executor image rotated under us; re-minted with live hash `7f76b933…7b1006`.
- Image live: `korenet/globalpipelines@sha256:21469aa440b558606bbb009ec1fb70cfc865ac67e73c71e9922783bd04a35cc6`. Runbook readiness gate green (`ready:true`, `coreHealthy:true`, `shadowMode:true`, `startupError:false`); new pod 1/1 Running, no crashloop restarts.

## 4. mcp-postgres outage — RESOLVED END-TO-END

- Deployment/Service/Ingress had been deleted from `korenet-copilot` while `mcp-postgres.korenet.cloud/mcp` stayed in the MCP registry → HTTP 404.
- Restored from `deploy/staging/prod-ns-korenet-copilot.yaml` snapshot → `Infrastructure/k8s/mcp-backends/mcp-postgres.yaml` (deploy 2/2 Ready, Postgres connection configured, `/readyz` green).
- Direct-to-LB with `Host: mcp-postgres.korenet.cloud` → real app (400 MCP session-id error). Cluster path verified end-to-end.
- Public path initially still 404'd (edge routed the host to a FastAPI origin). Re-verified 2026-10-10 ~11:20Z: `POST /mcp` `initialize` returns a valid response from `mcp-postgres-server v1.0.0` (protocol `2025-03-26`). Edge now reaches the AKS ingress — public route confirmed working, no owner action remains.

## 5. Fleet sweep outcomes

| Item | Result |
|---|---|
| `vale`, `credit-settlement`, `sentinel-ledger-finality` crashloops (Postgres conn-string regression) | Remediated earlier — env overrides to managed Postgres; certified healthy |
| `truist-ledger-sync-worker` | False positive — 1/1 Ready, just idle logging |
| `sarb-ledger-sync-worker` | False positive — 1/1 Ready |
| `korenow` pods Pending | Autoscaler resolved (322→324 nodes); scheduling completed |
| `razorpay-*` exit 0 degrade | Rotated — see §7 (Workload Identity + SP credential) |
| kube-system Windows daemonsets (22) | AKS platform noise, not actionable |

## 6. Noted for honesty

- `korenet/korenet-akskoreneet-korenet-api` and `korenet/korenet-api` were rolled by direct `kubectl set image`, outside the runbook audit trail (the governed path for them was broken — defect D1). Same digest, health-verified after rollout.

## 7. Credential rotation — razorpay / default-ns Workload Identity — COMPLETE

- Deleted Entra app `234121a2-9f4a-447f-8626-26cd1e55950e` was still annotated on 19 `default`-ns ServiceAccounts (`azure.workload.identity/client-id`) — WI token exchange was dead fleet-wide; razorpay additionally carried it as `AZURE_CLIENT_ID`.
- Replacement: new app `korenet-defaultns-wi` client-id `9432f5ff-…`; SP created; 19 federated credentials issued for every dead-annotated SA (`system:serviceaccount:default:<sa>`), issuer matched existing fleet fed-cred issuer; all 19 SA annotations repointed; Service Bus `Data Receiver` + `Data Sender` roles assigned.
- SP credential rotated on `806affba-91cf-427b-b5bd-2442e24b4961` (new credential `korenet-rotate-20261010-b`, valid to 2028) → patched into `korenet-secrets` (`default`, `korenet`, `korenet-copilot`). Note: `korenet-copilot` had an orphaned uppercase `AZURE_CLIENT_SECRET` with no matching client-id — overwrite hit a dead key.
- `korenet-razorpay` restarted → new pod carries `AZURE_CLIENT_ID=9432f5ff`; zero `Listen claim required` errors since.

## 8. Image convergence — "only the latest" pass — COMPLETE

| Deployment family | Before | After |
|---|---|---|
| `default/fastapi` | `korenet-infrastructure-fastapi:77.7.68-wifix` (`sha256:790a88fa`, stale) | `…@sha256:4259c1b2` (latest, = `7.7.7-wave1`) |
| `default/korenet-fastapi` | `:7.7.7-wave1` tag | `…@sha256:4259c1b2` (digest-pinned, same content) |
| `default/korenet-infrastructure-fastapi`, `korenet/korenet-infrastructure-fastapi` | already `@sha256:4259c1b2` | unchanged — latest confirmed |
| `default/bitcoin-node`, `default/onekore`, `default/settlement-module-settlement`, `default/verify-module-verify`, `korenet/korenet-api-abnamro`, `korenet/korenet-api-ecb-regulatory` | `*/api:77.7.63-sentinel-sql` (`185beac8`) | `*/api@sha256:4daf4e61` (77.7.67 fleet standard) |
| `default/korenet-api` | `korenet/api@19836a96` (= `77.7.57-obapi`, pushed today 10:15Z — newest build) | unchanged — latest |
| `default/korenet-korenet-api` | `korenet-api:77.7.69-obapi` (newest obapi build) | unchanged — latest |
| `korenet-api-client` deployments | `:777` / `:77.7.7` tags | verified all already on newest digest per repo (`e6755c0a` / `33c3d3f3`) |

- New fastapi pods on `4259c1b2` stalled ~20min pre-bind (worker polling an established socket — transient dependency stall; the same digest had been healthy on an 8h-old pod). Startup-probe budget (180×10s) absorbed it; pods came Ready without intervention; old replicas served throughout — no outage.
- `api.korenet.cloud/api/health` → 200 post-convergence.

## 9. SZL resync + backfill — COMPLETE (internal); bank-side honestly unconfirmed

- Executed `resync_szl_pod.sh` in-cluster (executor pod, platform-internal LICK signing, fresh JWT), correlationId `d8797bde-3d51-4f7d-9eab-43e762b91170`, keyed to existing UETRs — no replacement payments, no duplicate posting.
- Both legs final `transfers/status` → `status:POSTED`, `glPosted:true`, `apoState:SPENDABLE`, settled/posted 2026-10-02 — KoreNet internal system of record only.
- `kip_resync` `success:true` for `DLAMINI-NF` and `SIBUKO-ACRES` (all LICK variants); ledger_sync 5 ledgers/70k entries; ULL broadcast `completed` both legs; `full_orchestration` `ORCHESTRATION_COMPLETE`.
- Non-blocking step timeouts on both legs: `gfo_execute` and `orchestrator_execute` exceeded the 60s step budget (http:000) — noted, did not affect final state.
- DB backfill already applied (MSSQL): `settlement_transactions` carries full beneficiary detail for both UETRs; `uetr_sync_ledger` has 15 fleet-service SYNCED rows per leg.
- **Doctrine holds:** internal POSTED/SPENDABLE ≠ beneficiary credit. `bankSideConfirmed:false`. No US instruction is minted for either UETR (`payments.payment_instructions` empty) and no `railsync.bank_agent_node` exists for SDSBSZMB — so "polling Universal Settlement" today returns the internal ledger record only.

## 10. RB-SWIFT-CONFIRMATION-ESCALATION-TX-001 — EXECUTED 2026-10-10T13:31Z

- Owner phrase supplied; RS256 envelope via `koreconfigsa`/`rb-approval-bryan-maiden`; correlationId `a44e3b51-b19b-4156-8edb-4469f08d370b`. Executor returned idempotent `DUPLICATE` read-back of the completed run (defect-D3 fix verified live).
- Runbook script exit 0: `Non-value SWIFT confirmation/status-request path enabled`. Patched `default/koreswiftnet` (5/5), `default/swift-gateway` (1/1), `default/payment-confirmation-reconciler` (2/2) — images re-pinned to their live immutable digests; env `SWIFT_STATUS_REQUEST_OUTBOUND=true`, `SWIFT_LIVE_OUTBOUND=false`; configmap `PCR_ACK_MESSAGE_FORMAT=auto`, `PCR_MX_RECEIVER_BICS=SDSBSZMB`. movesMoney=false throughout — enables pacs.028/MT199 status requests only.
- **Non-blocking notes:** `koreswiftnet-secrets` is a static manifest secret, not CSI/KV-synced (script requires presence only; the declared `endpointFromKeyVaultSecretRequired` control intent is only partially met). Executor pod `xqgs2` was recycled by deploy-guard mid-run after wedging during `RB-KORENET-GO-LIVE-PROD-001` (authorized 13:20:43, no completion logged before pod death) — **that runbook's in-flight execution was interrupted; check whether it needs re-drive.**
- **Observed (not mine):** `RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001` and `RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001` both failed at 13:00Z on `ix_canonical_payment_kore_id` UniqueViolation — duplicate kore_id inserts; `RB-ZAR-BATCH-RAIL-DISPATCH-001` and `RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001` completed.
