# Fleet Liveness Program — LIFE = KoreNet (owner directive 2026-12-10)

Owner ruling: implement **A** (agents self-report) as the primary liveness truth,
AND build in **B** (delivery plane repair) and **C** (dual-plane measurement),
because in reality LIFE = KoreNet: the platform is alive only when the
communication plane, the delivery plane, and the agents themselves are all live.

## Verified current state (2026-12-10)

- Reporter HTTP path FIXED: both reporters now POST to `http://fastapi:8080`,
  verified `http=56/56`, `http=76/76`, snapshot 59/60 fresh (commit c9ba78632b).
- Reporter bus path: `msteams-notification` publishes 56/56 to sentinel-events.
  `korenet-korenet-msteams` bus fails: ClientSecretCredential invalid_client
  (stale AZURE_CLIENT_* env, SA=default, no workload identity).
- .NET consumer `FleetHeartbeatBusConsumerService` drains subscription
  `korenet-fleet-heartbeat-consumer` on sentinel-events (0 backlog, 0 DLQ) —
  but only in pods with Service Bus config. `korenet-korenet-api` pods (which
  SERVE `/api/v1/fleet/governance`) have NO bus config -> empty in-memory store
  -> governance reads all-inactive forever.
- `IFleetHeartbeatStore` is in-memory singleton (Program.cs:1682).
  `RedisFleetHeartbeatStore` exists but is unregistered AND IConnectionMultiplexer
  is not wired into KoreNet.API at all.
- Anti-sweep hardening (deliberate, keep): msteams-notification/roster-sweep
  heartbeats classify as activity, NOT liveness. Anonymous = unverified.

## Workstream A — agent self-report liveness (PRIMARY)

Each fleet agent emits its own heartbeat, authenticated, classified
`agent-reported` (the only true liveness class).

1. Shared core emitter (per fleet standardization baseline): a small library
   `agent-self-heartbeat` in the hybrid shared core that any agent service
   embeds: reads own identity from its embedded manifest, signs with its
   per-agent LICK key (Key Vault / WI), publishes BOTH
   - HTTP POST `/api/v1/fleet/agents/{self}/heartbeat` with
     `X-Heartbeat-Source: self` and LICK auth headers, and
   - bus message subject `agent.heartbeat` with `publisherAgentId=self`.
2. Rollout waves per `config/fleet/service-inventory.option3.yaml` — agents
   first, then service apps. Adapter pattern where the contract requires.
3. .NET consumer/controller already classifies correctly; verify the bus
   consumer propagates publisherAgentId as source (check
   FleetHeartbeatBusConsumerService envelope handling).

### Wave 2 implementation cohort (2026-12-11)

Wave 1 covered `benjii-prime`, `korenet-prime`, `omegaprime`, and `kalef`.
Wave 2 extends the same shared contract to three service-backed canonical fleet
agents, including the first non-Python adapter:

| Canonical agent | Service / adapter | Notes |
|---|---|---|
| LiVinci Codex | `services/livinci-orchestrator` (Python) | shared emitter copied into image; canonical registry id `6d201236-5ab5-4ac1-b36c-8f902fbdfe3d` |
| Quantum Satellite Mesh | `services/qsm-relay` (Python) | build context moves to `services/` so the shared emitter remains single-sourced; canonical id `ed9e6eda-e675-4a43-aedb-88c094d2c25b` |
| Graph Agent | `services/teams-inbound-responder` (TypeScript) | `src/selfHeartbeat.ts` mirrors the shared envelope, LICK headers, and bus application properties; canonical id `ec240c51-f030-4c33-8691-55d7a9dffb0b` |

`services/finalisation-orchestrator` was evaluated and deliberately excluded:
despite its name it is the OmegaFinal convergence worker, not the canonical
`orchestrator` fleet agent. The canonical Orchestrator control plane is
`services/benjii-prime` (`/api/v1/prime/orchestrate`), already covered by wave 1.

Delivery-plane hardening carried with wave 2: the shared Python emitter now
recognises the repository's existing `SERVICE_BUS_CONNECTION_STRING` /
`AZURE_SERVICEBUS_CONNECTION_STRING` / `KORENET_SERVICEBUS_CONNECTION` secret
aliases and prefers an explicitly configured connection string before falling
back to Workload Identity. Secret references remain Key Vault/CSI-backed; no
secret values are stored in git. The Teams inbound responder uses the existing
`mcp-graph-signing` secret, already CSI-synced from Key Vault object
`KORE-LICK-HMAC-KEY` by the `mcp-graph-signing-keyvault` SecretProviderClass,
so the Graph Agent heartbeat is signed rather than merely present.

Wave-2 build evidence is in `docs/fleet/rollback-20261211/`:

- `pre-life-wave2-images.txt` — pre-rollout known-good rollback images.
- `life-wave2-image-builds.txt` — successful ACR run ids, tags, and digests.
  All three wave-2 deployment manifests are digest-pinned to those images.
- `life-wave2-rollout-preflight.txt` — live drift, secret-presence, and
  server-side dry-run evidence for the scoped rollout runbook.

Wave-2 rollout remains gated: use the go-live orchestration runbook-executor
flow; never `kubectl set image` directly.

Wave-2 gated rollout handoff:

1. Confirm go-live readiness (`golive.getGoLiveReadiness`) is `READY`; abort if
   PNR is not armed or the owner kill-switch is not clear.
2. Baseline live state is captured in `rollback-20261211/pre-life-wave2-images.txt`.
   The live cluster had drifted from the previously git-tracked image references,
   so the live capture is the rollback source of truth.
3. Secret preflight on `akskoreneet` / `korenetprod` found
   `korenet-secrets/KORE_LICK_HMAC_KEY` present in `default`, `korenet`, and
   `korenet-copilot`, the Service Bus connection-string key present in all
   three namespaces, and `mcp-graph-signing/KORE_LICK_HMAC_KEY` present in
   `korenet-copilot`. Do not print secret values when re-checking.
4. Rollout constraint discovered on 2026-12-12: the live deployments do not yet
   carry the wave-2 `FLEET_*` / LICK env vars, and `golive.proposeRolloutRunbook`
   is image-only — it does not apply those manifest changes. An image-only
   promotion is therefore insufficient for qsm-relay and teams-inbound-responder.
5. Do not converge the full manifests blindly: live state has drifted, the
   livinci manifest also contains Ingress/PDB resources outside the heartbeat
   change, and the teams manifest introduces the pre-existing CRM CSI volume.
   That CRM SecretProviderClass is not live and its `CRM-PAYROLL-SERVICE-KEY`
   object was not found in Key Vault `koreconfigsa` during read-only preflight,
   even though the static cluster secret currently contains the key.
6. The scoped production path is now registered as
   `RB-FLEET-LIFE-WAVE2-ROLLOUT-001`. It is hash-bound to the reviewed manifests
   but mutates only the existing Deployment container image plus wave-2
   env/secret references through strategic-merge patches. It performs server-side
   dry-run first, requires existing Deployments, waits on rollout health, and
   restores exact Deployment snapshots on failure. It deliberately does not apply
   Ingress, Service, PDB, SecretProviderClass, Secret, volume, or unrelated live
   drift; the teams CRM CSI migration remains outside wave 2.
7. Execute `RB-FLEET-LIFE-WAVE2-ROLLOUT-001` through the normal exact-confirmation,
   PNR-preflighted runbook-executor flow after the executor image carrying this
   registration is itself deployed. The `units` parameter may target one service
   at a time: `livinci-orchestrator` in `default`, `qsm-relay` in `korenet`, then
   `teams-inbound-responder` in `korenet-copilot`.
8. Verify rollout health after each promotion before proceeding. If the health
   gate fails, keep the executor's automatic rollback and re-check the captured
   known-good image.
9. Post-rollout verification: `/api/v1/fleet/agents/heartbeats` should show the
   three canonical agents as self/agent-reported with bus delivery healthy, HTTP
   signed by shared-fallback LICK, and LIFE planes exposing the expected
   `livenessClass` / `lifeFinality` evidence.

## Workstream B — delivery plane repair

1. `korenet-korenet-api` pods: add Fleet__ServiceBusNamespaceFqdn +
   connection config (mirror msteams-notification secret refs) so the
   governance-serving pods actually consume.
2. Register store by config: `Fleet:HeartbeatStore=Redis|Memory` in
   Program.cs; wire IConnectionMultiplexer (Azure Cache for Redis, WI auth)
   so all replicas share one store. Memory remains fallback, never hard-fail.
3. Fix `korenet-korenet-msteams` bus auth: remove stale AZURE_CLIENT_SECRET
   env or adopt WI (SA + azure.workload.identity/use label) — same pattern
   as msteams-notification (SA msteams-notification, works).
4. Rebuild korenet-api image via az acr build, digest-pin, rollout with
   rollback artifact (same discipline as azuresql-host deploy 2026-12-10).

## Workstream C — dual-plane LIFE measurement

Probe/governance report THREE plane statuses instead of one binary:
- plane.communication: reporter sweep + HTTP/bus delivery health (now green)
- plane.agents: count of agent-reported (self) liveness within staleness window
- plane.registry: governance reachable, registry complete
LIFE Finality = GREEN only when communication green AND agents self-reporting
above threshold (suggest >= 80% of registered). Implement in
korenet_infrastructure/sovereign/life_ladder_probe.py finality rung and surface
per-plane detail in FleetGovernanceController agentSummary (livenessClass
already computed — expose it).

## Evidence anchors

- Deployed .NET source: `.acr-korenet-api-ctx/KoreNet.API/Controllers/FleetHeartbeatController.cs`,
  `Services/Fleet/FleetHeartbeatBusConsumerService.cs`, `RedisFleetHeartbeatStore.cs`
- FastAPI contract: `korenet_infrastructure/api/fleet_heartbeat_router.py`
- Reporter: `MSTeamsNotification.Module/Services/FleetHeartbeatReporterService.cs`
