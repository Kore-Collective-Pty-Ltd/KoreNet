# Node Registration & Activation — Remediation Backlog

Ordered by dependency. Each item: smallest change, the gap it closes, acceptance
criteria, verification, owner. Owners are `OWNER_UNASSIGNED` pending triage.

## Phase 0 — Stop overstating readiness (no external dependency)

### R1  [DONE — source] — Fix bank-agent Service Bus completion on non-2xx (closes GAP-001)
- `services/bank-agent-node/bank_agent/app.py` SB loop: on `result["httpStatus"]` non-2xx → `events_rejected += 1`, `abandon_message`/`dead_letter_message`, emit error event. Mirror the HTTP path's 502 logic.
- **Acceptance:** non-2xx ingestor response leaves message unsettled; `events_forwarded` not incremented; error event emitted.
- **Verify:** unit test stubbing `post_statement`=500.

### R2  [DONE — source] — Make NodeManagement registration verifiable (closes GAP-002)
- `NodeManagementService.cs`: capture + assert the KoreChain `/nodes/register` response (`EnsureSuccessStatusCode` + read-back); return real health in `GetHealthAsync`/`GetNodeHealthAsync` (don't map missing→0→"Healthy").
- **Acceptance:** registration fails when KoreChain rejects; health is derived.
- **Verify:** integration test with failing KoreChain stub.

### R3  [DONE — source] — Surface publication failure in fnb-agent-node heartbeat (closes GAP-003)
- Heartbeat already emits `published=false` — wire a distinct `evidencePath` health dimension so dashboards don't read 200 as "evidence path healthy".
- **Acceptance:** publication failure reflected in a named dimension.
- **Verify:** stub EventBus fail → dimension false.

### R4  [DONE — source] — Annotate/expire synthetic fleet seeds (closes GAP-004)
- `korenet-prime/fleet_seed.py`: default `FLEET_SEED_ON_STARTUP=false`, or tag seeded heartbeats `synthetic=true` with a TTL superseded by live heartbeats.
- **Acceptance:** fresh Agent OS shows only live heartbeats or clearly-labelled expiring seeds.
- **Verify:** start with seed on → entries labelled/expiring.

### R5  [PARTIAL — visible fallback; durable backend needs cluster config] — Persist Agent OS registry + heartbeat store (closes GAP-005, GAP-015)
- Persist `korenet-prime` registry (Redis/SQL). Require Redis for `agent-heartbeat` (drop the in-memory fallback or document its loss).
- **Acceptance:** state survives restart.
- **Verify:** restart → prior state retained.

### R6  [PARTIAL — livenessClass shipped; emitter unchanged] — Separate notification-derived heartbeats from liveness (closes GAP-011)
- `FleetHeartbeatController`/`FleetHeartbeatBusConsumerService`: require an explicit liveness call per node; label `msteams-notification` records as activity, not liveness.
- **Acceptance:** `lastHeartbeat` reflects a liveness signal.
- **Verify:** a node with no notifications shows no liveness heartbeat.

## Phase 1 — Close the anonymous/synthetic trust surfaces (no bank dependency)

### R7  [DONE — source] — Authenticate + fail-close the KIP live sequence (closes GAP-006)
- `KipLiveSequenceController`: require auth; remove Standard Bank defaults; default `FailGate=true`. `KipLiveSequenceRunner.EvaluateHandshakeAsync`: require a verified KSSCP `TrustNodePaired`/`pairing` record before `HANDSHAKE` passes; remove `KIP_SKIP_LIVE_HANDSHAKE` from production.
- **Acceptance:** anonymous → 401/403; no pairing → `HANDSHAKE` fails.
- **Verify:** anonymous POST rejected; missing pairing → fail.

### R8  [DONE — source] — Remove `QuantumHandshake.Module` from any trust path (closes GAP-007)
- Mark non-production or implement real PQ signature verification + durable sessions. Do not let any trust decision consume it.
- **Acceptance:** invalid signature rejected; sessions persisted; no trust path references it.
- **Verify:** invalid-signature unit test; restart session persistence.

### R9  [DONE — source] — Don't self-attest UV-LICK propagation (closes GAP-016)
- Stop treating `execute_uv_lick_handshake_v3_armed.py` output as external-trust evidence; require counterpart-signed receipts. Remove placeholder HMAC fallback.
- **Acceptance:** no readiness/trust decision reads the output file.
- **Verify:** grep readiness/health paths → no consumer.

### R10  [DONE — source] — Include OpenBanking in vault pairing `Success` (closes GAP-008)
- `VaultPairingInitializationController`: don't exempt `*OpenBanking*` from `Success`; or emit a distinct `partialSuccess` + alert. Keep `SyncStatus` honest.
- **Acceptance:** failed OpenBanking → not-success + alert.
- **Verify:** inject OpenBanking failure → Success=false.

### R11  [DONE — source] — Split internal `IsActive` from bank acceptance (closes GAP-009)
- `BankRegistrationHandler`: add `BankAccepted`/`acceptedAt`/`acceptanceEvidence` set only by a real bank-side confirmation.
- **Acceptance:** `BankAccepted=false` until acceptance evidence exists.
- **Verify:** create pairing → `BankAccepted=false`.

## Phase 2 — Close desired-vs-deployed drift (internal rollout)

### R12  [REFRAMED — nginx edge is authored; mtls-gateway tier decision pending] — Deploy `edge-gateway` image to `edge-*` deployments (closes GAP-010)
- Roll out `edge-gateway:<pinned>` to the 47 `edge-<bank>-<region>` deployments with pairing + optional SFTP config; or document nginx as interim proxy and remove pairing expectations.
- **Acceptance:** pods run edge-gateway; treasury-class request without pairing → 403.
- **Verify:** `kubectl get deploy ... -o jsonpath=..image`; probe without pairing.

### R13  [DONE — source] — Align manifest comments with actual readiness fields (closes GAP-018, GAP-020)
- `deploy/k8s/efg-agent-node.yaml` and siblings: replace the `AWAITING_BANK_ISSUED_CREDENTIALS` claim with a reference to `unmetRequirements`.
- **Acceptance:** comment matches emitted fields.
- **Verify:** grep code for the state string.

## Phase 3 — Restore/verify authorities (runtime access required)

### R14 — Restore KoreID availability (GAP-014)
- Investigate the `koreid` pod timeout; confirm readiness probe; restore.
- **Acceptance:** `/health` responds within timeout.
- **Verify:** `kubectl get pods -l app=koreid`; `curl .../health`.

### R15 — Verify registry durability path (supports GAP-002)
- Confirm `fabric-data` (503 observed) and `korechain-api` availability; confirm `mesh_node` entities and `/nodes/register` records are persisted and readable.
- **Acceptance:** a registered node is readable from both stores.
- **Verify:** GET the entity + node record after a registration.

## Phase 4 — External/bank trust (bank dependency — cannot be forced)

### R16 — Verify bank-issued credentials exist and are accepted (GAP-012)
- Confirm presence (names only) of `fnb-edge-secrets` (`clientId`, `clientSecret`, `transportCertPfx*`, `apNumber`, `trustedTopology`) and `fnb-agent-node`/`ICI_WEBHOOK_SECRET`/`EDGE_INSTRUCTION_BUS_URL`; confirm a live token exchange / cert acceptance.
- **Acceptance:** presence + acceptance is a named observable dimension; absence is explicitly reported (fnb-edge `unmetRequirements` already does this).
- **Verify:** read `/readyz` `unmetRequirements`; attempt a credential-bound call.
- **Note:** provisioning is a bank dependency — KoreNet can only observe and gate.

### R17 — Surface external connectivity as its own health dimension (GAP-013, GAP-017)
- Add `externalConnectivity`/`bankAuth`/`counterpartAccepted` dimensions distinct from process-readiness, so `fnb-edge` degraded-200 and KSSCP "operational connectivity" are not conflated with a live bank session.
- **Acceptance:** consumers can distinguish process-ready from bank-connected.
- **Verify:** read the dimension fields vs HTTP status.

---

## Dependency order

```
R1,R2,R3,R4,R5,R6   (internal observability/correctness — do first)
   → R7,R8,R9,R10,R11   (close synthetic/anonymous trust surfaces)
      → R12,R13         (deploy intended edge-gateway; fix doc drift)
         → R14,R15      (restore/verify authorities — runtime access)
            → R16,R17   (external bank trust — bank dependency)
```

Phase 0–2 are fully internal and unblocked. Phase 3 needs runtime/cluster access.
Phase 4 needs bank credential provisioning — reportable and gateable now, but the
credential itself is a bank dependency.
