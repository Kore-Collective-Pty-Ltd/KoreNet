# KoreNet Node Registration & Activation — Gap Register

Evidence-backed gaps discovered across the node lifecycle. Every entry names the
exact evidence. Classifications: `CONFIRMED_GAP`, `CONFIRMED_FAILURE`,
`CONFIGURATION_GAP`, `EXTERNAL_DEPENDENCY`, `OBSERVABILITY_GAP`, `UNVERIFIED`,
`NOT_APPLICABLE`.

Owner field = `OWNER_UNASSIGNED` unless a specific component/owner is evident.

---

## GAP-001 — Generic bank-agent completes Service Bus messages on non-2xx ingestor responses
- **Classification:** `CONFIRMED_FAILURE`
- **Affected:** `bank-agent-node` (generic; `<slug>-agent-node` deployments e.g. `efg-agent-node`, `fnb-bank-agent-node`)
- **Expected:** a non-2xx response from the inward-confirmation-ingestor should leave the Service Bus message unsettled (abandon/dead-letter) and not count as forwarded.
- **Observed:** in the Service Bus consumer loop, after `post_statement` returns, `events_forwarded` is incremented and `receiver.complete_message(msg)` is called **unconditionally** — regardless of `result["httpStatus"]`.
- **Evidence:** `services/bank-agent-node/bank_agent/app.py` L568-583 (`result = await asyncio.to_thread(post_statement, ...)`; `if result["httpStatus"] in (200, 201): ...emit rtn...`; then `_state.events_received += 1; _state.events_forwarded += 1; await receiver.complete_message(msg)` — no non-2xx branch before `complete_message`).
- **Last known successful transition:** SUBSCRIPTIONS READY (consumer running) — but terminal acceptance is mis-measured.
- **Missing/failing transition:** ingestor acceptance is not enforced as a settlement precondition.
- **Impact:** events forwarded to ICI that return 4xx/5xx are counted as forwarded and the Service Bus message is completed → the event is lost with no retry, and `events_forwarded` overstates delivery. Confuses queue-acceptance with counterpart-acceptance.
- **Severity:** HIGH (silent message loss + metric inflation)
- **Root cause:** missing non-2xx branch before `complete_message` on the SB path (HTTP path is correct — returns 502).
- **Dependency:** internal only.
- **Reuse:** the HTTP `/receive-event` path already implements the correct 502/exception pattern.
- **Smallest remediation:** on non-2xx, `events_rejected += 1` and `abandon_message` (or dead-letter after N attempts); emit an error event with `correlationId`.
- **Acceptance criteria:** non-2xx ingestor response leaves the SB message unsettled; `events_forwarded` does not increment; an EventBus error event is emitted.
- **Verification:** unit test that stubs `post_statement` returning 500 and asserts `abandon_message`/`dead_letter_message` is called and `events_forwarded` unchanged.
- **Owner:** OWNER_UNASSIGNED

## GAP-002 — `NodeManagementService.RegisterNodeAsync` returns `Active` without counterpart acceptance; `GetHealthAsync` always true
- **Classification:** `CONFIRMED_GAP`
- **Affected:** all nodes registered via NodeManagement (`mesh_node` entities)
- **Expected:** `Active` status only after the registry write and the KoreChain `/nodes/register` call are both confirmed, and health reflects real checks.
- **Observed:** the second HTTP call (`korechain /nodes/register`) is fire-and-forget — `await _httpClient.PostAsJsonAsync(...)` with **no** `EnsureSuccessStatusCode()` and no response inspection. Status is set to `"Active"` unconditionally. `GetHealthAsync()` returns `Task.FromResult(true)`.
- **Evidence:** `NodeManagement.Module/Services/NodeManagementService.cs` (Fabric Data `EnsureSuccessStatusCode` on entity POST; KoreChain POST unawaited-result; `status = "Active"` literal; `GetHealthAsync` returns true; `GetNodeHealthAsync` maps missing fields to 0 → `"Healthy"`).
- **Missing/failing transition:** REGISTRATION completion is assumed after internal writes; no acceptance/verification read-back.
- **Impact:** nodes report `Active` even if KoreChain rejected registration; health is synthetic.
- **Severity:** HIGH (registry correctness + health overstatement)
- **Root cause:** unawaited/unchecked POST; stubbed health.
- **Dependency:** internal.
- **Reuse:** `EnsureSuccessStatusCode` already used on the Fabric Data call — apply the same + read-back verify.
- **Smallest remediation:** capture and assert KoreChain response; add a verification GET; return real health.
- **Acceptance criteria:** registration fails if KoreChain rejects; health endpoint returns derived (not constant) status.
- **Verification:** integration test with a failing KoreChain stub asserting non-Active result.
- **Owner:** OWNER_UNASSIGNED

## GAP-003 — `fnb-agent-node` heartbeat returns HTTP 200 when event publication fails
- **Classification:** `CONFIRMED_GAP` (observability/health overstatement)
- **Affected:** `fnb-agent-node`
- **Expected:** a failed EventBus publication degrades the heartbeat signal.
- **Observed:** heartbeat route returns HTTP 200 with `published=false` when publication fails.
- **Evidence:** `services/fnb-agent-node/app.py` (heartbeat route returns 200 + `published` flag; does not fail the probe).
- **Missing/failing transition:** OPERATIONAL truthfulness — the node looks healthy while its event path is broken.
- **Impact:** dashboards may show healthy while evidence emission is silently failing.
- **Severity:** MEDIUM
- **Root cause:** heartbeat success ≠ publication success; flag is informational only.
- **Dependency:** internal.
- **Reuse:** `published` flag already emitted — probe can key off it.
- **Smallest remediation:** degrade readiness/liveness signal (or emit error event) when publication fails.
- **Acceptance criteria:** publication failure reflected in a health dimension distinct from process-liveness.
- **Verification:** stub EventBus publish to fail; assert heartbeat reports not-healthy dimension.
- **Owner:** OWNER_UNASSIGNED

## GAP-004 — KoreNet Prime seeds synthetic `healthy` heartbeats at startup
- **Classification:** `CONFIRMED_GAP` (observability)
- **Affected:** `korenet-prime` Agent OS registry; all agents that appear via the seed roster
- **Expected:** `healthy` reflects a real, recent live heartbeat.
- **Observed:** `FLEET_SEED_ON_STARTUP` defaults to `true`; `fleet_seed.py` pre-registers a roster and calls `command_centre.record_heartbeat(agent_id, "healthy")` for each — observability-only, superseded by live heartbeats once wired.
- **Evidence:** `services/korenet-prime/fleet_seed.py`; `services/korenet-prime/app.py`.
- **Impact:** agents can appear healthy before any live heartbeat exists; "registered" ≠ connected.
- **Severity:** MEDIUM
- **Root cause:** synthetic seeding default-on.
- **Dependency:** internal.
- **Reuse:** live bus heartbeats already supersede the seed.
- **Smallest remediation:** default `FLEET_SEED_ON_STARTUP=false` or annotate seeded entries with `synthetic=true` and expire them.
- **Acceptance criteria:** a freshly-started Agent OS shows only live heartbeats (or seeds clearly flagged+expiring).
- **Verification:** start with seed on; confirm seeded entries are labelled/expiring; confirm live heartbeat supersedes.
- **Owner:** OWNER_UNASSIGNED

## GAP-005 — Agent OS registration is fail-open; Agent OS registry is in-memory
- **Classification:** `CONFIRMED_GAP`
- **Affected:** `benjii-prime` (and any agent registering with `korenet-prime`)
- **Expected:** registration failure or Agent OS unavailability is surfaced; registered state survives restart.
- **Observed:** `korenet_prime_client.py` catches all errors and returns `None`/`False`; `benjii-prime/app.py` logs failure but startup continues. `korenet-prime` keeps the registry in an in-memory dict — lost on restart.
- **Evidence:** `services/benjii-prime/korenet_prime_client.py` (fail-open by design); `services/benjii-prime/app.py`; `services/korenet-prime/app.py` (in-memory registry).
- **Impact:** an agent can run unregistered without anyone noticing; the fleet registry is ephemeral.
- **Severity:** MEDIUM
- **Root cause:** deliberate fail-open + in-memory store.
- **Dependency:** internal.
- **Reuse:** Redis-backed persistence exists for heartbeats — extend to registry.
- **Smallest remediation:** persist Agent OS registry (Redis/SQL); surface registration failure as a readiness dimension.
- **Acceptance criteria:** registry survives restart; registration failure reported.
- **Verification:** restart Agent OS; confirm prior registrations persist; confirm agent registration failure is observable.
- **Owner:** OWNER_UNASSIGNED

## GAP-006 — KIP live sequence "handshake" succeeds without any external bank call; endpoint is anonymous and defaults to success
- **Classification:** `CONFIRMED_GAP` + security exposure
- **Affected:** `KipLiveSequenceRunner` / `KipLiveSequenceController` (KoreNet.API)
- **Expected:** the `HANDSHAKE` phase performs a real bank-controlled exchange and the gate fails closed.
- **Observed:** `EvaluateHandshakeAsync` performs **no external call**. With a non-empty `vaultId` it returns `"Standard Bank edge handshake via KIP vault-pairing-verify"` (success). With a missing `vaultId` it returns `PENDING_BANK_PROVISION` and fails **unless** a sovereign override/skip env var is set. `KIP_SKIP_LIVE_HANDSHAKE=true`, override headers, or override env can bypass the gate. The controller is `[AllowAnonymous]` and defaults missing fields to Standard Bank values, defaults the vault to `STANDBANK_ZAR_CORRIDOR`, and defaults `FailGate` to `false`.
- **Evidence:** `KoreNet.API/Services/KipLiveSequenceRunner.cs` (`EvaluateHandshakeAsync`); `KoreNet.API/Controllers/KipLiveSequenceController.cs` (`[AllowAnonymous]`, defaults).
- **Impact:** an anonymous caller can obtain a `SYNCED`/success KIP result and mint an audit event asserting a vault-pairing handshake succeeded — with no bank involved.
- **Severity:** HIGH (synthetic success + unauthenticated evidence minting)
- **Root cause:** no external call; permissive defaults; anonymous endpoint; soft-pass overrides.
- **Dependency:** internal; external dependency = real bank handshake endpoint does not exist here.
- **Reuse:** `KoreQuantumHandshake` (KSSCP) is the real institutional validation — wire KIP to require a verified pairing, not a stubbed return.
- **Smallest remediation:** require authentication; remove defaults to a specific bank; make `FailGate` default `true`; require a real pairing/handshake record before `HANDSHAKE` passes.
- **Acceptance criteria:** unauthenticated request rejected; `HANDSHAKE` fails without a verified KSSCP pairing/handshake event.
- **Verification:** anonymous POST → 401/403; run with no pairing → `HANDSHAKE` fails.
- **Owner:** OWNER_UNASSIGNED

## GAP-007 — `QuantumHandshake.Module` validates signatures by length only; sessions are in-memory
- **Classification:** `CONFIRMED_FAILURE` (security/crypto credibility)
- **Affected:** `QuantumHandshake.Module` service
- **Expected:** a quantum/institutional handshake performs real signature verification and persists sessions.
- **Observed:** sessions stored in an in-memory `Dictionary`; the "shared secret" is random material; `ValidateQuantumSignature` checks **decoded byte lengths only**, not cryptographic validity; the advertised algorithm is not implemented as claimed.
- **Evidence:** `QuantumHandshake.Module/Program.cs`.
- **Impact:** the service can report a successful "quantum handshake" while performing no real cryptographic verification; sessions vanish on restart and diverge across replicas.
- **Severity:** CRITICAL (security)
- **Root cause:** stub implementation presented as production.
- **Dependency:** internal.
- **Reuse:** `KoreQuantumHandshake` (KSSCP) is the real institutional trust path — do not use `QuantumHandshake.Module` for trust decisions.
- **Smallest remediation:** mark the module non-production, or implement real PQ signature verification + durable sessions; remove from any trust path.
- **Acceptance criteria:** signature verification performs real crypto; sessions persisted; trust decisions do not rely on this module.
- **Verification:** unit test with an invalid signature → rejected; restart → sessions retained or explicitly re-established.
- **Owner:** OWNER_UNASSIGNED

## GAP-008 — Vault pairing `pair-and-initialize` computes `Success` excluding `*OpenBanking*` steps
- **Classification:** `CONFIRMED_GAP`
- **Affected:** `VaultPairingInitializationController` (KoreNet.API)
- **Expected:** overall `Success` reflects all steps, or failures are surfaced.
- **Observed:** `Success` is computed excluding steps whose names contain `"OpenBanking"`; `SyncStatus` is `"Synced"` only when `openBankingSuccess` else `"Pending"` — but the overall call still returns success. Sovereign override soft-pass paths exist.
- **Evidence:** `KoreNet.API/Controllers/VaultPairingInitializationController.cs`.
- **Impact:** open-banking setup can fail while the pairing reports success — vault setup appears complete when the external bank integration leg failed.
- **Severity:** HIGH
- **Root cause:** `Success` filter exempts OpenBanking steps.
- **Dependency:** internal; external = open-banking leg itself.
- **Reuse:** keep `SyncStatus` distinction; include OpenBanking in Success or surface separately.
- **Smallest remediation:** include OpenBanking steps in `Success` (or emit a distinct `partialSuccess` + alert).
- **Acceptance criteria:** failed OpenBanking step → overall not-success + observable alert.
- **Verification:** inject OpenBanking failure → assert Success=false + event emitted.
- **Owner:** OWNER_UNASSIGNED

## GAP-009 — `BankRegistrationHandler` marks pairings `IsActive=true` with no bank acceptance
- **Classification:** `CONFIRMED_GAP`
- **Affected:** `BankRegistrationHandler` (`RegisterBankAccountAsync`, `RegisterNostroAccountAsync`)
- **Expected:** `IsActive` reflects bank/correspondent acceptance, not just internal record creation.
- **Observed:** creates internal `BankAccountPairing` records with `IsActive = true`, `LedgerSyncEnabled`/`STPEnabled` copied from request, generic authorized signers — no external acceptance check. Same for nostro registration.
- **Evidence:** `KoreNet.API/Handlers/BankRegistrationHandler.cs`.
- **Impact:** internal "active" pairing records can be mistaken for a bank-confirmed relationship.
- **Severity:** MEDIUM-HIGH
- **Root cause:** internal record creation equated with activation.
- **Dependency:** internal record; external acceptance not wired.
- **Reuse:** keep the record; add an `acceptedAt`/`acceptanceEvidence` field populated only by a real bank-side confirmation.
- **Smallest remediation:** separate `IsActive` (internal) from `BankAccepted` (external) states.
- **Acceptance criteria:** `BankAccepted` is false until external acceptance evidence exists.
- **Verification:** create pairing → assert `BankAccepted=false` until acceptance signal recorded.
- **Owner:** OWNER_UNASSIGNED

## GAP-010 — Edge tier deployed as `nginx:1.27-alpine`, not the intended `edge-gateway` service
- **Classification:** `CONFIGURATION_GAP` (desired vs deployed drift)
- **Affected:** all 47+ `edge-<bank>-<region>` deployments
- **Expected:** `edge-gateway` (Python) providing trusted-pairing enforcement (403 denial), upstream proxying (503 missing upstream / 502 upstream failure), and optional SFTP collection with a pinned host key.
- **Observed:** `deploy/staging/prod-ns-korenet.yaml` shows every `edge-*` deployment running `image: nginx:1.27-alpine` proxying to `https://api-<region>.korenet.cloud` — a plain reverse proxy to KoreNet's own API. No pairing guard, no SFTP, no bank path. `deploy/k8s/efg-edge.yaml` comment states the pod should not become ready until a bank config key exists, yet the container is still nginx.
- **Evidence:** `deploy/staging/prod-ns-korenet.yaml` (all `edge-*` → `nginx:1.27-alpine`); `deploy/k8s/efg-edge.yaml`; `services/edge-gateway/edge_gateway/app.py` (intended behaviour).
- **Impact:** the edge tier provides none of the intended trust enforcement or collection; readiness probes hit nginx `/health` which returns 200 regardless of bank configuration.
- **Severity:** HIGH (whole tier not delivering intended function)
- **Root cause:** desired image not rolled out / manifests not updated.
- **Dependency:** internal.
- **Reuse:** `services/edge-gateway` is the complete intended implementation.
- **Smallest remediation:** roll out `edge-gateway:<pinned>` to `edge-*` deployments with the pairing/collection config; or document that nginx is an interim proxy and remove pairing expectations.
- **Acceptance criteria:** `edge-*` pods run the edge-gateway image and enforce pairing (403/503/502 semantics), or the drift is documented.
- **Verification:** `kubectl get deploy edge-fnb-southafricanorth -o jsonpath=..image` returns `edge-gateway:*`; probe a treasury-class request without a pairing → 403.
- **Owner:** OWNER_UNASSIGNED

## GAP-011 — Fleet heartbeats are generated by a single notification service sweeping a static roster, not by agent liveness
- **Classification:** `CONFIRMED_FAILURE` (observability) — runtime-verified
- **Affected:** the entire fleet-liveness signal (all ~40-91 agents in the heartbeat store)
- **Expected:** `lastHeartbeat` reflects each node's own liveness signal.
- **Observed (runtime-verified 2026-10-22T21:27Z):** every agent in the heartbeat store carries `source: "msteams-notification"`; all `lastHeartbeat` values cluster inside a ~4-second window — a sweep, not per-agent events. A live peek on `sentinel-events` / `korenet-fleet-heartbeat-consumer` returned an `agent.heartbeat` bus message that *also* carries `source: "msteams-notification"` — the bus-path heartbeats are produced by the same pipeline, not by agents self-reporting.
- **Emitter:** the `msteams-notification` deployment (`deploy/staging/prod-deploy.yaml` L48637+) is configured with a static roster `BotAgents__0..90__AppId`/`__AppPassword` (91 entries, per-agent secrets in `teams-bot-agents`), `Fleet__ApiBaseUrl=http://korenet-api:8080`, `Fleet__HeartbeatReporterEnabled=true`, `Fleet__HeartbeatIntervalSeconds=120`. One service iterates the roster and POSTs/publishes heartbeats on the agents' behalf every 120 s.
- **Evidence:** `KoreNet.API/Program.cs:1655-1682`; `KoreNet.API/Services/Fleet/FleetHeartbeatStore.cs`; `FleetHeartbeatBusConsumerService.cs` (`sentinel-events`, `agent.heartbeat` subject); `FleetHeartbeatBusConsumerOptions.cs` (`SubscriptionName="korenet-fleet-heartbeat-consumer"`); `deploy/staging/prod-deploy.yaml` (BotAgents roster + Fleet__HeartbeatReporterEnabled + probes); runtime heartbeat snapshot + `eventbus_peek` result.
- **Impact:** "recently heartbeated" means *the notification service is running*, not that the agent is alive. A dead agent keeps appearing live as long as `msteams-notification` sweeps its roster entry; if `msteams-notification` dies, the *entire fleet* goes stale at once — a single point of failure presenting as distributed liveness. Heartbeat records are therefore not evidence of agent health, connectivity, registration, or capability.
- **Severity:** HIGH
- **Root cause:** heartbeat emission centralised in the notification service roster sweep; no agent-originated liveness channel exists.
- **Dependency:** internal.
- **Reuse:** the HTTP heartbeat endpoint and bus consumer already exist — agents can POST their own heartbeat or publish `agent.heartbeat` themselves.
- **Smallest remediation:** have each agent emit its own heartbeat (self-originated `source`); label roster-swept heartbeats `source=roster-sweep` and treat them as *activity*, never liveness; alert when the only heartbeat source is the sweeper.
- **Acceptance criteria:** at least one agent emits a self-originated heartbeat with its own `source`; stopping an agent (but not `msteams-notification`) makes its `lastHeartbeat` go stale.
- **Verification:** runtime snapshot shows mixed `source` values; kill one agent and confirm staleness while others stay fresh.
- **Owner:** OWNER_UNASSIGNED

## GAP-021 — `msteams-notification` probes are `exec /bin/sh -c true` (always pass); the single heartbeat writer is unhealthable
- **Classification:** `CONFIRMED_FAILURE` (observability/probe)
- **Affected:** `msteams-notification` deployment — the sole writer of all fleet heartbeats
- **Expected:** liveness/readiness probes reflect the service's actual ability to function.
- **Observed:** the deployment's `livenessProbe` and `readinessProbe` are `exec: { command: ["/bin/sh","-c","true"] }` — they exit 0 unconditionally, so Kubernetes can never detect this service as unhealthy. NOTE: the source manifest `MSTeamsNotification.Module/k8s.yaml` already carries correct probes (`httpGet /health/live`, `httpGet /health/ready`) — the live deployment is a legacy hand-managed workload that drifted from source (different image lineage `agents51-cards-*`, last-applied config contains the exec-true probes). Helm adoption is tracked by runbook `RB-TEAMS-ESTATE-CONVERGE-001` — now REGISTERED and IMPLEMENTED (`executionPath: python-script`, `Scripts/rb_teams_estate_converge_001.py`) and live in the runbook executor. Stage-1 preflight passed 2026-10-24 (corr `3ab9949f…`, POST /api/messages → 400 route-challenge, 2 ready replicas). Ingress estate drifted since spec authoring: sole claimant for `msteams.korenet.cloud` is now `default/korenet-comms-teams-bot`; the originally named ingresses no longer exist — script+spec reconciled to live state.
- **Evidence:** `deploy/staging/prod-deploy.yaml` L48637 (exec-true probes in live spec + last-applied); `MSTeamsNotification.Module/k8s.yaml` L102-121 (correct probes in source); `config/runbooks/RB-TEAMS-ESTATE-CONVERGE-001.yaml` (adoption runbook).
- **Impact:** the one component that writes every agent's "alive" signal can itself be dead/broken while reporting ready — compounding GAP-011: the fleet can go silently stale (sweeper dead but "Ready") or appear live (sweeper alive but agents dead).
- **Severity:** HIGH
- **Root cause:** legacy deployment applied outside the source manifest; adoption runbook exists but is not yet implemented.
- **Dependency:** internal (cluster state vs source).
- **Reuse:** `MSTeamsNotification.Module/k8s.yaml` already has the correct probes; `RB-TEAMS-ESTATE-CONVERGE-001` is the adoption path.
- **Smallest remediation:** complete the Helm adoption runbook — the correct probes arrive with the source manifest. No code change needed.
- **Acceptance criteria:** `kubectl describe pod -l app=msteams-notification` shows httpGet `/health` probes; a hung container is restarted.
- **Verification:** `kubectl get deploy msteams-notification -o jsonpath='{.spec.template.spec.containers[0].livenessProbe}'` returns httpGet not exec.
- **Owner:** OWNER_UNASSIGNED

## GAP-012 — Bank-issued credentials are optional and unverified for FNB and generic bank agents
- **Classification:** `EXTERNAL_DEPENDENCY` / `UNVERIFIED`
- **Affected:** `fnb-agent-node`, `fnb-edge`, `fnb-bank-node`, generic `bank-agent-node`, `inward-collector`
- **Expected:** production readiness requires bank-issued credentials present and verifiable.
- **Observed:** all bank credential secrets are `optional: true` in manifests (`FNB_CLIENT_ID`, `FNB_CLIENT_SECRET`, `FNB_TRANSPORT_CERT_*`, `FNB_TRUSTED_TOPOLOGY`, `KORENET_AP_NUMBER`, `ICI_WEBHOOK_SECRET`, `EDGE_INSTRUCTION_BUS_URL`, SQL strings). `fnb-edge` correctly reports `degraded` + names `unmetRequirements` when absent. `fnb-bank-node` reports pending states. No evidence a live OAuth/mTLS exchange has ever been verified.
- **Evidence:** `services/fnb-edge/k8s.yaml` (all secrets `optional: true`); `services/fnb-edge/app.py` (degraded readiness); `services/fnb-bank-node/app.py` (503 pending); `services/fnb-agent-node/states.py` (`CREDENTIAL_PENDING`, `ENDPOINT_PENDING`, `AUTH_PENDING`).
- **Impact:** nodes can appear registered/ready internally while the bank-facing credential is absent; no external session is ever established.
- **Severity:** HIGH (dependency on bank provisioning; correctness of reporting is good — the gap is the missing credential, which is external)
- **Root cause:** credentials are external/bank-issued; presence unverified.
- **Dependency:** EXTERNAL (bank issuance/provisioning).
- **Reuse:** `fnb-edge` `unmetRequirements`; `fnb-agent-node` readiness ladder already surface the state correctly.
- **Smallest remediation:** verify presence of `fnb-edge-secrets`/`fnb-agent-node` credential keys; confirm a token exchange; surface as a distinct health dimension.
- **Acceptance criteria:** presence of bank credentials is a named, observable readiness dimension; absence is explicitly reported.
- **Verification:** inspect secret keys (names only, never values); attempt a credential-bound call and confirm success/failure is surfaced.
- **Owner:** OWNER_UNASSIGNED (credential provisioning is a bank dependency)

## GAP-013 — `fnb-edge` `/readyz` returns 200 with `degraded` when bank auth is missing
- **Classification:** `CONFIRMED_GAP` (deliberate, but can overstate readiness to naive probes)
- **Affected:** `fnb-edge`
- **Expected:** missing bank auth is visible; a degraded node is not treated as fully ready.
- **Observed:** by owner directive, `/readyz` returns **200** with `"status":"degraded"` and `unmetRequirements` when transport/OAuth creds are missing — the pod stays up and the failure is reported, retried, and rerouted via universal-settlement. A readiness probe that only checks HTTP 200 sees the node as ready.
- **Evidence:** `services/fnb-edge/app.py` (`/readyz` 200 + `degraded` + `unmetRequirements`; comment citing owner directive 2026-09-30).
- **Impact:** Kubernetes marks the pod Ready and routes traffic; requests fail 503 at the request boundary (correct), but liveness-based dashboards may overstate bank-connectivity readiness.
- **Severity:** MEDIUM (behaviour is intentional and fail-closed at the request boundary; the risk is probe interpretation)
- **Root cause:** deliberate degraded-200 readiness.
- **Dependency:** internal.
- **Reuse:** `unmetRequirements` already lists exact missing creds.
- **Smallest remediation:** expose a separate `externalConnectivity`/`bankAuth` readiness dimension distinct from process readiness; ensure dashboards read it.
- **Acceptance criteria:** a consumer can distinguish process-ready from bank-auth-ready.
- **Verification:** read `/readyz` body for `degraded`/`unmetRequirements` vs HTTP status alone.
- **Owner:** OWNER_UNASSIGNED

## GAP-014 — KoreID (registration authority) observed unhealthy/unreachable
- **Classification:** `CONFIRMED_FAILURE` (runtime availability) / `UNVERIFIED` (root cause)
- **Affected:** `koreid` / `koreid-platform`
- **Expected:** the identity/registration authority is reachable for identity issuance.
- **Observed:** runtime health probe timed out during capture; the service is deployed in `prod-deploy.yaml` (`koreid`, `koreid` service) but did not respond.
- **Evidence:** `deploy/staging/prod-deploy.yaml` (deployment + service present); runtime probe result (timeout).
- **Impact:** identity issuance/validation may be unavailable; any node whose lifecycle depends on KoreID cannot complete IDENTITY LOADED / REGISTRATION while it is down.
- **Severity:** HIGH
- **Root cause:** UNVERIFIED (service deployed but timed out — could be cold start, crash, or network).
- **Dependency:** internal availability.
- **Reuse:** none — authority availability is the issue.
- **Smallest remediation:** investigate KoreID pod health; confirm readiness probe; restore availability.
- **Acceptance criteria:** KoreID health endpoint responds within timeout.
- **Verification:** `kubectl get pods -l app=koreid`; `curl http://koreid.../health`.
- **Owner:** OWNER_UNASSIGNED

## GAP-015 — Fleet heartbeat / Agent OS state has an in-memory fallback that loses state on restart
- **Classification:** `CONFIRMED_GAP`
- **Affected:** `korenet-api` fleet heartbeat store; `korenet-prime` registry
- **Expected:** heartbeat/registry state survives a pod restart.
- **Observed:** `FleetHeartbeatStore` is a `ConcurrentDictionary` when Redis is absent; `korenet-prime` registry is in-memory.
- **Evidence:** `KoreNet.API/Program.cs:1660-1669` (Redis-or-memory registration); `services/korenet-prime/app.py`.
- **Impact:** restart loses all heartbeat/registry state; agents appear unregistered/stale until they re-report.
- **Severity:** MEDIUM
- **Root cause:** in-memory fallback.
- **Dependency:** internal.
- **Reuse:** `RedisFleetHeartbeatStore` exists — require Redis.
- **Smallest remediation:** require Redis for heartbeat store; persist Agent OS registry.
- **Acceptance criteria:** restart preserves prior heartbeat/registry state.
- **Verification:** restart; confirm state retained.
- **Owner:** OWNER_UNASSIGNED

## GAP-016 — UV-LICK handshake script self-attests and marks targets `PROPAGATED` without contacting them
- **Classification:** `CONFIRMED_FAILURE` (evidence integrity)
- **Affected:** `execute_uv_lick_handshake_v3_armed.py` output
- **Expected:** a propagation/handshake result reflects actual counterpart contact.
- **Observed:** the script generates signatures locally, marks every propagation target `PROPAGATED` without contacting them, computes local hashes, writes a result file. Fallback HMAC key is a placeholder.
- **Evidence:** `execute_uv_lick_handshake_v3_armed.py`.
- **Impact:** the output file must not be treated as evidence of external bank registration or trust.
- **Severity:** HIGH (evidence credibility)
- **Root cause:** self-attesting ceremony.
- **Dependency:** internal tooling.
- **Reuse:** none — do not use this output as trust evidence.
- **Smallest remediation:** stop treating the output as external-trust evidence; require counterpart-signed receipts.
- **Acceptance criteria:** no readiness/trust decision consumes this file.
- **Verification:** confirm no readiness/health path reads the UV-LICK result file.
- **Owner:** OWNER_UNASSIGNED

## GAP-017 — KSSCP "quantum handshake" validates registry claims, not live bank connectivity
- **Classification:** `NOT_APPLICABLE`-external / `OBSERVABILITY_GAP` (terminology risk)
- **Affected:** `KoreQuantumHandshake` (KSSCP)
- **Expected:** "operational connectivity" implies a live, mutually-authenticated session.
- **Observed:** the handshake validates a `HandshakeContext` against provisioned registries — certificate status/thumbprint, node registration, AP→participant resolution, sovereignty boundary, mandate, delegation, constitutional policy — and returns `Trusted`/`TrustedWithLimitations`. It does **not** open a connection to a bank-controlled endpoint. The delegated-operation intersection is returned as `GrantedOperations`.
- **Evidence:** `src/KoreNet.Ksscp/Trust/KoreQuantumHandshake.cs`; `src/KoreNet.Ksscp/Onboarding/BankNodeBootstrap.cs` (stage 12 "operational-connectivity" = the handshake result).
- **Impact:** "trust established" is real institutional/scope trust — but it is not proof of a reachable or authenticated bank endpoint. The name "operational connectivity" can overstate the guarantee.
- **Severity:** MEDIUM (semantic; the validation itself is correct and fail-closed)
- **Root cause:** handshake = policy validation, not transport.
- **Dependency:** internal.
- **Reuse:** the handshake correctly scopes `GrantedOperations` — use it for authorisation, and separately verify transport/counterpart acceptance.
- **Smallest remediation:** rename the stage/verdict surface to distinguish "institutional trust established" from "bank endpoint connected"; add a live transport check.
- **Acceptance criteria:** trust result and connectivity result are reported separately.
- **Verification:** confirm a `Trusted` verdict without a live bank endpoint is reported as trust-only.
- **Owner:** OWNER_UNASSIGNED

## GAP-018 — `bank-agent-node` has no bank credentials by design and never performs bank registration
- **Classification:** `NOT_APPLICABLE` (by design) / `CONFIRMED_GAP` (if external registration was assumed)
- **Affected:** generic `bank-agent-node` (`<slug>-agent-node`)
- **Expected:** a "bank agent node" establishes a bank session.
- **Observed:** `config.py` documents "A bank node needs no bank credentials: instructions arrive via Service Bus / universal-settlement push; evidence leaves signed to the ingestor." There is no OAuth/mTLS/registration to any bank. The deployment comment says the node reports `AWAITING_BANK_ISSUED_CREDENTIALS` — but no such state exists in code; the mechanism is `unmet_requirements()`.
- **Evidence:** `services/bank-agent-node/bank_agent/config.py` (docstring + `unmet_requirements`); `deploy/k8s/efg-agent-node.yaml` (comment).
- **Impact:** these nodes are internal conduits. If an operator assumes they hold a bank registration, readiness will be overstated. The `AWAITING_BANK_ISSUED_CREDENTIALS` label is a manifest comment, not a runtime state.
- **Severity:** MEDIUM (semantic/expectation gap; the design is internally consistent)
- **Root cause:** node role is ingest/forward, not bank session.
- **Dependency:** internal.
- **Reuse:** `unmet_requirements()` already surfaces missing config.
- **Smallest remediation:** align the manifest comment with the actual reporting mechanism (`unmetRequirements`); document that this node type never holds bank credentials.
- **Acceptance criteria:** readiness reporting names the actual mechanism; no external registration is implied.
- **Verification:** read `/status`/`/readyz` for `unmetRequirements`.
- **Owner:** OWNER_UNASSIGNED

## GAP-019 — `bank-node` (multi-bank) accepts callbacks but posts nothing when `BANK_NODE_LEDGER_SINK` is unset
- **Classification:** `CONFIRMED_GAP` (honest but easy to miss)
- **Affected:** `bank-node` (multi-bank)
- **Expected:** an accepted callback reaches the ledger.
- **Observed:** the node answers about authenticity only; it posts to a ledger sink **only when `BANK_NODE_LEDGER_SINK` is configured**, and says so in readiness. A node that accepted callbacks and quietly discarded them would look healthy — this implementation correctly avoids that by reporting the missing sink.
- **Evidence:** `services/bank-node/app.py` (header comment + `_ledger_configured()`).
- **Impact:** if `BANK_NODE_LEDGER_SINK` is unset, callbacks are authenticated but not posted — correct behaviour, but the sink absence must be monitored.
- **Severity:** LOW-MEDIUM
- **Root cause:** sink optional by design; readiness reports it.
- **Dependency:** internal.
- **Reuse:** readiness already reports the sink state.
- **Smallest remediation:** alert when the sink is absent in production.
- **Acceptance criteria:** missing sink triggers a readiness flag and an alert.
- **Verification:** unset sink → readiness reports it.
- **Owner:** OWNER_UNASSIGNED

## GAP-020 — `efg-agent-node` manifest claims an `AWAITING_BANK_ISSUED_CREDENTIALS` state that does not exist in code
- **Classification:** `CONFIGURATION_GAP` (documentation drift)
- **Affected:** `efg-agent-node` (and any bank-agent manifest repeating the comment)
- **Expected:** the reported state matches the code.
- **Observed:** `deploy/k8s/efg-agent-node.yaml` comments that the node "reports AWAITING_BANK_ISSUED_CREDENTIALS" — but `bank-agent-node` reports state via `unmet_requirements()`/`state()`, not that literal string.
- **Evidence:** `deploy/k8s/efg-agent-node.yaml` (comment); `services/bank-agent-node/bank_agent/config.py` (`unmet_requirements`); `services/bank-agent-node/bank_agent/app.py` (`state()`).
- **Impact:** documentation promises a state that is never emitted; an operator searching for it finds nothing.
- **Severity:** LOW
- **Root cause:** manifest comment drift.
- **Dependency:** internal.
- **Reuse:** `unmet_requirements()`.
- **Smallest remediation:** correct the comment to reference `unmetRequirements`.
- **Acceptance criteria:** manifest comment matches the emitted readiness/state fields.
- **Verification:** grep for the string in code; update comment.
- **Owner:** OWNER_UNASSIGNED

---

## Classification summary

| ID | Classification | Severity |
|----|----------------|----------|
| GAP-001 | CONFIRMED_FAILURE | HIGH |
| GAP-002 | CONFIRMED_GAP | HIGH |
| GAP-003 | CONFIRMED_GAP | MEDIUM |
| GAP-004 | CONFIRMED_GAP | MEDIUM |
| GAP-005 | CONFIRMED_GAP | MEDIUM |
| GAP-006 | CONFIRMED_GAP + security | HIGH |
| GAP-007 | CONFIRMED_FAILURE (security) | CRITICAL |
| GAP-008 | CONFIRMED_GAP | HIGH |
| GAP-009 | CONFIRMED_GAP | MEDIUM-HIGH |
| GAP-010 | CONFIGURATION_GAP | HIGH |
| GAP-011 | CONFIRMED_FAILURE (observability) | HIGH |
| GAP-012 | EXTERNAL_DEPENDENCY / UNVERIFIED | HIGH |
| GAP-013 | CONFIRMED_GAP (deliberate) | MEDIUM |
| GAP-014 | CONFIRMED_FAILURE (runtime) / UNVERIFIED (root cause) | HIGH |
| GAP-015 | CONFIRMED_GAP | MEDIUM |
| GAP-016 | CONFIRMED_FAILURE (evidence) | HIGH |
| GAP-017 | NOT_APPLICABLE-external / OBSERVABILITY_GAP | MEDIUM |
| GAP-018 | NOT_APPLICABLE (design) / CONFIRMED_GAP (if assumed) | MEDIUM |
| GAP-019 | CONFIRMED_GAP (honest) | LOW-MEDIUM |
| GAP-020 | CONFIGURATION_GAP (docs) | LOW |
| GAP-021 | CONFIRMED_FAILURE (probe) | HIGH |

---

## Remediation status (source-tree fixes applied; deployment state unchanged)

Source changes are committed to the working tree only. Nothing below is live
until built, deployed and verified in-cluster.

| Gap | Status | Change |
|-----|--------|--------|
| GAP-001 | REMEDIATED (source) | `bank_agent/app.py` SB consumer now completes only on ingestor 2xx; abandons for redelivery below the delivery budget and dead-letters (`IngestorRejected`) once exhausted. `eventsForwarded` counts only confirmed forwards. |
| GAP-002 | REMEDIATED (source) | `NodeManagementService`: KoreChain register/decommission responses are checked; node status is `Registered` then promoted to `Active` only on chain acceptance (`RegistrationFailed` otherwise); `GetHealthAsync` probes the fabric entity store; missing telemetry reports `Unknown`, not `Healthy`. |
| GAP-003 | REMEDIATED (source) | `fnb-agent-node` heartbeat surfaces `evidencePath`, `consecutivePublishFailures`, `lastPublishError`; metric `fnb_agent_node_publish_failures` added. |
| GAP-004 | REMEDIATED (source) | `fleet_seed` seeds `unknown` markers (not `healthy`); `commandcentre` accepts `unknown`; tests updated. |
| GAP-005 | REMEDIATED (source) + needs secret | In-memory Agent OS registry fallback now emits `korenet_prime.registry.ephemeral` at startup and `/health` reports `registryPersistent`. `KORENET_SQL_CONNECTION_STRING` is now secret-wired (optional) in `deploy/helm/agent-os-foundation/templates/korenet-prime.yaml`; the `korenet-prime-secrets` secret was PROVISIONED in-cluster 2026-10-24 (keys `redis-url`, `sql-connection-string`, `signing-key`, `lick-key`, sourced from `korenet-secrets`). Durability activates when the korenet-prime workload is next deployed. |
| GAP-006 | REMEDIATED (source) | KIP controller is `[Authorize]`; no Standard Bank defaults; `bic/swiftCode` + `vaultId` required; `FailGate` defaults `true`; `KIP_SKIP_LIVE_HANDSHAKE` honoured only with `KipLive:AllowSkipHandshakeEnv`; HANDSHAKE requires a `BankAccepted` pairing via `IKipPairingVerifier` and the audit event records the actual lookup verdict. |
| GAP-007 | REMEDIATED (source) | `QuantumHandshake.Module`: real ECDSA-P521 challenge signature verification (peer or loopback key), real ECDH-P521-derived shared secret (peer public key required), session expiry enforced, optional `QH_SESSIONS_PATH` JSONL journal, and honest labelling (`INTERNAL-ONLY`, `postQuantum: false`, no CRYSTALS claims). |
| GAP-008 | REMEDIATED (source) | `Success` now aggregates ALL steps; caller-supplied details mark the OpenBanking step non-failed with the leg outcome in `OpenBankingStatus`/`PartialSuccess` + warning log. |
| GAP-009 | REMEDIATED (source) | `BankAccountPairing` gained `BankAccepted`/`BankAcceptedAt`/`BankAcceptanceEvidence` (default false); `BankRegistrationHandler` sets them false on create and `RecordBankAcceptanceAsync` is the only setter path (requires evidence + audit). |
| GAP-010 | RESOLVED (architecture clarified) | The `edge-*` nginx deployments are an AUTHORED design (per-bank nginx conf key gates readiness; absent key crash-loops by design). Container renamed `edge-nginx-proxy` in the three authored manifests. The `korenet-edge` mtls-gateway chart is SARB-scoped by schema (`sarbEnabled`/`popiaEnabled` must be true) — it cannot serve the EMEA banks; their pairing enforcement lives in the agent-level `PairingGuard` (services/bank-agent-node/bank_agent/pairing.py, spec §19-21). Deploying a non-SARB gateway tier would be a new design decision, not a drift fix. |
| GAP-011 | REMEDIATED (source) | The emitter now marks itself: `msteams-notification` sends `X-Heartbeat-Synthetic`/`X-Heartbeat-On-Behalf-Of` headers and a `synthetic`/`onBehalfOf` envelope field; the API honors declared-synthetic markers (`roster-sweep:` source prefix) and prefixes anonymous arbitrary claims `unverified:`. `livenessClass` reports `agent-reported`/`roster-swept`/`unverified`/`none`. |
| GAP-012 | PARTIAL | External dependency remains (bank must issue credentials), but the acceptance path is now reachable: authenticated `POST /api/VaultPairing/{pairingId}/bank-acceptance` records evidence via `RecordBankAcceptanceAsync`, flipping `BankAccepted` — which unblocks the KIP handshake gate. |
| GAP-013 | REMEDIATED (source) | `fnb-edge` `/readyz` now emits `healthDimensions` (counterpartAuthConfigured, sessionReadiness, externalConnectivity=not-probed-on-probe-path). Still HTTP 200 degraded — deliberate. |
| GAP-014 | REMEDIATED (route-layer, verified 2026-11-01) | Restarts executed earlier but health stayed broken because failures were ROUTING not workload. Root causes: (1) `koreid.korenet.cloud/health` → `korenet/koreid-genesis-health` → `korenet-akskoreneet-koreid:8080`, a `korenet-api` pod running Sentinel LedgerFinality not answering HTTP — real KoreID is `default/koreid` (200 <1ms); `korenet/koreid` is `parked-idle`. (2) `fabric.korenet.cloud` → svc `korenet/fabric-data` ZERO endpoints (drifted selector `app=fabric-data` absent on helm pods) + only ingress was `backend-protocol: GRPC`. `RB-WATCHDOG-ROUTE-REPAIR-001` executed `all` (corr `65d86262-…`, signed `bryan-maiden` envelope, COMPLETED): created `default/koreid-genesis-health` → `koreid:80`, deleted dead `korenet` claimant (rollback captured), verified sole `/health` claimant + in-cluster probes 200; fabric-data selector+health-ingress already repaired by a parallel op — runbook verified endpoints=1 + probe 200. Verified: `https://koreid.korenet.cloud/health` → 200 (66ms), `https://fabric.korenet.cloud/health` → 200 (69ms). Durable fixes: `mcp-control-plane-server` rebuilt+deployed 2026-11-01 (`mcp/control-plane-server:restart-mapping-20261101`, digest `b6736d16`) — proposeRestartRunbook mapping live. `/` path on `koreid.korenet.cloud` resolves to `korenet-akskoreneet-koreid` (korenet-api image hosting the KoreID module — by design); after pod replacement it answers 403 = zero-trust auth gate responding correctly, not an outage. fabric-data helm release remains in `failed` status (client-side `context deadline exceeded` on Oct-18/20 upgrades; live objects consistent — clears on next successful upgrade). |
| GAP-015 | RESOLVED | `Program.cs` logs a loud startup warning on in-memory heartbeat-store fallback. `Redis__ConnectionString` was already secret-wired in the helm chart — activating durability requires the `REDIS_CONNECTION_STRING` secret in-cluster. |
| GAP-016 | REMEDIATED (source) | UV-LICK script: no placeholder/fallback HMAC key (fails closed), fabricated `PROPAGATED`/`integrity_verified`/`rebind_successful` claims corrected to honest non-evidence (`DECLARED_NOT_SENT`, `LOCAL_SELF_ATTESTED`), `evidence_class`/`counterpart_verified` fields added, and the production-rail `SETTLED` submission removed. |
| GAP-017 | REMEDIATED (source) | `BankNodeBootstrap` now emits a distinct `institutional-trust` stage; `operational-connectivity` detail explicitly states live counterpart transport is NOT verified by this pipeline. |
| GAP-018 | ADDRESSED | Manifest comments corrected; `bank-agent-node` `/readyz` now emits `healthDimensions` making the conduit/no-bank-credentials posture explicit. |
| GAP-019 | REMEDIATED (source) | `bank-node` logs a loud startup warning when `BANK_NODE_LEDGER_SINK` is unset, in addition to existing `ledgerSinkConfigured`/`postingDeferred` surfaces. |
| GAP-020 | REMEDIATED (source) | `AWAITING_BANK_ISSUED_CREDENTIALS` comments corrected to `unmetRequirements` in all three `*-agent-node` manifests. |
| GAP-021 | PARTIALLY REMEDIATED (routing converged) | `RB-TEAMS-ESTATE-CONVERGE-001` executed 2026-10-25: stage 1 preflight PASSED, stage 2 verified sole claimant, stage 3 repointed `msteams.korenet.cloud /api/messages` → `msteams-notification:8080` (corr `9474f4b3-…`, rollback manifest captured). Verified live: POST /api/messages → 400 route-challenge; /health/live + /health/ready → 200 on the backend; fleet heartbeats flowing from canonical deployment. REMAINING: exec-true probes on the deployment spec and helm adoption = stage 4, still REQUIRES_HUMAN (dedicated Teams chart needed). |
