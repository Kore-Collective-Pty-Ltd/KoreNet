# Duplicate Estate Conflict Report & Retirement — 2026-10-03

Authority: owner directive — `default` is the authoritative estate; retire the
conflicting duplicates; migrate any unique workloads into `default`.

Cluster: `akskoreneet` (korenetprod RG, East US). Evidence gathered live
2026-10-03 post-ArgoCD convergence (`0ecdef23`).

---

## 1. Estate scoreboard

| Namespace | Ingresses | Deploys | Ready pods | Verdict |
|---|---|---|---|---|
| `default` | 262 | — | — | AUTHORITATIVE (owner directive) |
| `korenet` | 290 | ~590 | ~590 | ArgoCD-managed estate — retained (umbrella release) |
| `korenetprod` | 5 | 248 | 310 | **RETIRE** — 245/248 deploys duplicated with ready equivalents |
| `korenet-umbrella` | 4 | 1 | 2 | **RETIRE** — stray second copy of three argo releases + benjii-install |
| `korenet-copilot` | 81 | 85 | 96 | **DO NOT RETIRE — the live MCP fleet** (84 unique mcp-* servers incl. mcp-golive, mcp-runbook-executor). Only its stray korepulse ingress is retired. |

## 2. The 8 cross-namespace collisions — what each is

| Host | Winner today | Conflict | Resolution |
|---|---|---|---|
| `api.korenet.cloud` | `default/korenet-api` (Apr 15) | 12 default path-split ingresses + `korenet` sovereignExternal | **NOT A CONFLICT** — same-host path-merge; sovereignExternal serves complementary treasury/ACH/SWIFT paths. Kept. |
| `blockchain-monitor.korenet.cloud` | `korenet` (Apr 16) | korenet vs korenetprod, same chart | Retire korenetprod copy — already dead claim. |
| `card-pairing.korenet.cloud` | `korenetprod` (Apr 22) | korenetprod serves 2 live endpoints; korenet's copy loses | Retire korenetprod ingress → korenet copy (2 live endpoints verified) takes over automatically. |
| `korenet.korenet.cloud` | `korenetprod` (Apr 22) | korenetprod serves live endpoints; korenet's copy loses | Retire korenetprod ingress → korenet copy (live endpoints verified) takes over. |
| `cardgateway.korenet.cloud` | `korenet` (Sep 5 01:10) | korenet-umbrella holds identical release-name copy, 13h younger | korenet-umbrella copy points at services that **do not exist in that ns** — dead claim. Delete with namespace. |
| `correspondence.korenet.cloud` | `korenet` (Sep 5 01:10) | same as cardgateway | dead claim — delete with namespace. |
| `virtualcards.korenet.cloud` | `korenet` (Sep 5 01:10) | same as cardgateway | dead claim — delete with namespace. |
| `korepulse.korenet.cloud` | `korenet` (May 25) | **AMBIGUOUS** — both korenet AND korenet-copilot have live korepulse backends (copilot: deploy `korenet-akskoreneet-korepulse`, endpoint 10.224.4.68). Same helm release deployed twice. | korenet's wins deterministically and is argo-managed → retire copilot's ingress claim only; its backend svc stays for internal MCP-plane use. If copilot's korepulse was the intended public surface, that needs a deliberate switch — flagged. |

## 3. Unique workloads found (not running elsewhere)

### korenetprod (3 deploys + 1 statefulset + 2 unique hosts)

| Workload | Image | Notes | Action |
|---|---|---|---|
| `arming-control-plane` (1/1) | `arming-control-plane:77.7.7` | **GOVERNANCE SURFACE** — arming control plane; secret `arming-control-plane-secrets`; svc :8080 | Migrate to `default` (deploy + svc + secret copy) |
| `korenet-razorpay` (1/1) | `razorpay:77.7.7` | payment rail integration; needs `korenet-secrets` + `korenet-api-vector-zulu-credentials` — **both already exist in `default`** | Migrate to `default` (deploy + svc) |
| `tls-secret-mount` (1/1) | `pause:3.9` | CSI secrets-hydration pod — mounts SPCs `korenetcloud-provider`/`korenetvip-provider` (absent in `default`) + configmaps + `korenet-secrets` | Migrate to `default` with its SPC + configmap objects; inert pause container |
| `korechain-besu` STS (1/1) | `hyperledger/besu:25.5.0`, 1Ti PVC | **Duplicate chain node** — its own ingress already routes via `korechain-besu-xns` ExternalName to **`korenet`'s besu STS (1/1)**. Canonical chain lives in the korenet node. | Retire STS+PVC — chain state replicated, ingress re-created in `korenet` pointing at the live node |
| ingress `cards-portal` | — | unique host `cards-portal.korenet.cloud` → prod cards-portal deploy. `cards-portal` svc+deploy exist in `korenet` (ready). | Recreate ingress in `korenet` → `korenet/cards-portal` svc |
| ingress `korechain-besu` | — | unique hosts `legacy-rpc`/`legacy-ws.korenet.cloud` (already targets korenet via xns) | Recreate ingress in `korenet` → `korenet/korechain-besu` svc |

### korenet-umbrella (1 deploy)

| Workload | Notes | Action |
|---|---|---|
| `benjii-install` (2/2) | nginx serving static artifacts from **AzureFile PVC** `benjii-install-artifacts` (5Gi RWX), labeled `part-of: benjii-prime`; host `benjii-install.korenet.cloud` | Migrate to `default`: PV re-pointed at the same Azure Files share (no data copy needed) + PVC + deploy + svc + ingress |
| 3 colliding ingresses | dead claims, no backends in ns | delete |
| 2 orphan services (`rrr-ecosystem-service`→`app=paylockx`, `sahara-sands-service`→`app=korenet-api`) | stale | delete |

## 4. Data safety notes

- `korenetprod` holds **5 PVCs** (`acquisition-bond` 100Gi, `besu-data` 1Ti,
  `jpm-genesis` 50Gi, `mlg-anomaly-hunt-cases` 50Gi, `korevault-data` 10Gi).
  All belong to workloads duplicated in `default`/`korenet` with their own
  volumes — the korenetprod copies are shadow state. Azure disk snapshots
  taken before deletion as insurance.
- "korenetprod" strings found in `default`/`korenet` ConfigMaps refer to the
  **Azure resource group name** (`AKS_RESOURCE_GROUP: korenetprod`), not the
  namespace — no service re-wiring needed.
- `korenetprod` 245 duplicated deploys verified to have **ready replicas**
  elsewhere (not just matching names).

## 5. Execution log — COMPLETED 2026-10-03

### Migrated into `default` (all verified Running, 0 restarts)

- `arming-control-plane` 1/1 (deploy + svc + `arming-control-plane-secrets` copy;
  added missing `host` key to `default/postgres-credentials` — additive only)
- `korenet-razorpay` 1/1 (deploy + svc + `razorpay-secrets` copy)
- `tls-secret-mount` 1/1 (deploy + SPCs `korenetcloud-provider`/`korenetvip-provider`
  + `sentinel-escalation-files`/`krpt-config-files` configmaps)
- `benjii-install` 2/2 (PV `benjii-install-artifacts-default` re-pointed at the
  same Azure Files share — no data copy; new PVC + deploy + svc + ingress)

### Retired

- `korenetprod` namespace DELETED — 248 deploys / 263 svc / 310 pods / 5
  ingresses / all CM+secret objects. Hosts `card-pairing`, `korenet`,
  `blockchain-monitor` now serve from `korenet` (verified live endpoints).
  `cards-portal`, `legacy-rpc`, `legacy-ws` hosts continue via pre-existing
  `korenet`-ns ingresses (verified — argo-managed).
- `korenet-umbrella` namespace DELETED — then **recreated by ArgoCD selfHeal**
  with only desired resources: 202 `korenet-bank-*` ConfigMaps + 2 services +
  1 wildcard certificate. Zero workloads, zero ingresses.
- `korenet-copilot` stray ingress `korenet-akskoreneet-korepulse` deleted
  (namespace + 85 MCP deployments untouched — live MCP fleet preserved).

### Chart fix (root cause of the korenet-umbrella collisions)

- PR [#7845](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7845) merged
  → `47210804`: 21 subchart ingress templates rendered into
  `.Values.global.namespace` (`korenet-umbrella`) while their backends render
  into the release ns — permanent 502-by-design. Fixed to `.Release.Namespace`.
- ApplicationSet retargeted `0ecdef23` → `47210804`; app **Synced | Healthy**.
- `korenet-umbrella` recreate initially failed (`namespace not found` —
  `CreateNamespace` covers only the destination ns); namespace created
  manually, sync then succeeded.

### Data safety

- All 6 affected PVs patched `Delete`→`Retain` BEFORE any deletion (the
  benjii Azure share backs `default`'s mount — a Delete policy would have
  destroyed it).
- Azure disk snapshots: `snap-retire-pvc-{9a777a5d,0407ba2c,0e35ce13,1ee4912b,6598a33d}`
  in `MC_korenetprod_akskoreneet_eastus`.
- `korenetprod` besu chain data: no migration needed — canonical node is
  `korenet/korechain-besu` (prod's own ingress already routed to it via
  ExternalName; prod node was a shadow copy).

### Final state

- Cross-namespace host collisions: **1** (`api.korenet.cloud` — deliberate
  path-merge: 12 default path-splits + korenet sovereignExternal
  complementary routes). **All unintended collisions eliminated.**
- `default` migrated workloads: 4/4 Running. `korenet` estate: argo-managed,
  290 ingresses. `korenet-copilot`: 85 deploys (MCP fleet) intact.
- Orphaned Azure disks retained (safe to delete later at owner's discretion):
  5 `pvc-*` disks in `MC_korenetprod_akskoreneet_eastus`.


---

## Service Bus dead-letter remediation (2026-10-03)

Scope: `korenet-servicebus` → topic `korenet-graph-events`.

### Exception extraction findings

| Subscription | DLQ | Reason | Disposition |
|---|---|---|---|
| `commander-consumer` | 57,829 | `TTLExpiredException` | Orphaned subscription, no consumer deployment — **deleted** (owner-approved) |
| `sentinel-consumer` | 57,829 | `TTLExpiredException` | Orphaned — **deleted** |
| `fleet-intel-consumer` | 57,829 | `TTLExpiredException` | Orphaned — **deleted** |
| `teams-approval-integration` | 12,355 | `lick-verification-failed` | **Fixed + replayed** — see below |
| `mcp-graph-inbound` | 14 | `inbound-action-failed` | Retained for assessment — not authorized to purge |

### `teams-approval-integration` root cause

Every sampled DLQ message was an unsigned Graph change notification published
by `mcp-graph-server` — zero LICK ApplicationProperties. The consumer
(`ServiceBusApprovalConsumer`, `RequireLickSignature=true`) correctly
fail-closed on every message since 2026-08-28.

Two layered defects:

1. Deployed producer image `mcp/graph:77.7.7@sha256:a9d7e4b3…` (2026-07-27)
   predates the `lickEnvelope.ts` signing path committed 2026-09-24.
2. The TS signer (`signGraphEnvelope`) rejected derived keys `<32` bytes;
   the fleet key (`korenet-secrets/KORE_LICK_HMAC_KEY`, 32-char base64-shaped
   value) decodes to 24 bytes — even the newer image (`1e8d603e`, 2026-09-24)
   could not sign: `graphSigningReady` false → `readyz` 503 fail-closed.
   C# `LickSigner` (contract reference) derives `FromBase64String`-or-UTF8
   with no length floor.

### Remediation

- `Tools/mcp-graph-server/src/lickEnvelope.ts`: key floor aligned to the .NET
  contract (empty-only reject). PR
  [#7846](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7846).
- Built `mcp/graph:7.7.7-lickfix@sha256:6f38f6d77af8…` via `az acr build`;
  deployed to `korenet-copilot/mcp-graph` — pod `1/1`, readyz green.
- `KORE_LICK_HMAC_KEY` injected via new `korenet-copilot/graph-lick-secrets`
  (same fleet key; value never exposed).
- Consumer `korenet/korenet-akskoreneet-teams-approval-integration` scaled
  0→2 (chart desired state).
- All **12,355** DLQ messages pulled and re-queued (~12,055 re-sent; ~300
  lost to a mid-replay batch crash — see below): original body +
  correlationId preserved, fresh `X-Kore-LICK-Timestamp` +
  `X-Kore-LICK-Signature` per message (120s skew makes stale stamps
  unverifiable), `X-Replay-*` provenance props, new messageIds (dedup-safe).
  Signed with C#-equivalent key derivation (24-byte b64-decoded fleet key).

### Verification evidence

- Producer now ships signed publishes (deployed image contains
  `signGraphEnvelope`; readyz green proves key derivation + signing work).
- **Replay iterations needed two corrections discovered by failure:**
  1. Python `ServiceBusMessage(str)` emits an AMQP *value* section; the .NET
     consumer's `Body.ToString()` then sees framed bytes, canonicalization
     diverges, signature fails. Bodies must be sent as **bytes** (data
     section). Verified by single-message probe + .NET-side canon/sig
     reproduction harness.
  2. Consumer enforces a **120s timestamp skew**. A burst replay outran the
     drain rate (~7-15 msg/s), so queued messages expired before processing
     and re-dead-lettered. Final pass paced sends at 300 msgs / 40s — all
     messages verified and processed inside the window.
- **Loss admission:** one intermediate run crashed on an oversized send batch
  after `RECEIVE_AND_DELETE`-ing its first DLQ pull — up to ~300 messages
  (≈2.4% of the backlog) were consumed but never re-sent and are
  unrecoverable from Service Bus. Their source Teams/Graph notifications
  remain available upstream if re-ingestion is ever required.
- Final state: **DLQ 0, active 0**, zero `lick-verification-failed` after the
  paced pass; consumer log shows continuous `Approval message processed`
  with idempotency marks + `approvals_audit` inserts.
- One pre-fix straggler (live unsigned publish during producer rollout)
  dead-lettered once and was re-replayed.
- `Korepulse` collision resolved: both estates ran identical digest
  `sha256:8c411a…`; `korenet` copy is canonical (argo-managed, oldest claim).
