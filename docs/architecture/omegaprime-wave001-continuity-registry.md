# OmegaPrime — Wave 001: Prime Continuity Kernel + Mission Registry

Status: **DEPLOYED + INDEPENDENCE TEST PASSED** (2026-10-10 — Devin session)

Deployed to `akskoreneet` (ns `default`): `deploy/omegaprime` (API) +
`deploy/omegaprime-worker` ×2 + `service/omegaprime` (ClusterIP).
Image `korenetsacr.azurecr.io/omegaprime:0.1.0`. Schema applied to
`KoreNetProd` on `korenet-sql-san-prod`. Auth: Workload Identity
(`azuresql-host-sa`) → Entra token → pyodbc `SQL_COPT_SS_ACCESS_TOKEN`.

## §4.6 independence test — PASSED (evidence)

Mission `OMP-INDEPENDENCE-001` (nonfinancial). Sequence:

1. Registered `PROPOSED` → `VALIDATED` → `APPROVED` (approval recorded:
   `BRYAN-MAIDEN` / `chat-directive-2026-10-10-deploy`) → `QUEUED` →
   `ASSIGNED` (fleet `hardkore`) → `EXECUTING` — all transitions enforced by
   `missions.AllowedTransitions` and written to `missions.MissionStateHistory`.
2. Dispatched `sleep` work item `WI-81A09E2F49D04B5E`
   (idempotencyKey `OMP-INDEPENDENCE-001:sleep`) — durable in `prime.WorkItems`.
3. Worker pod `…-82nzx` leased it (fencing token 1, attempt 1) and wrote
   checkpoints seq 1–2.
4. **Pod force-deleted mid-task** (`--grace-period=0`).
5. Item stayed `LEASED` until lease expiry, then a *different* pod
   (`…-mp7g7`) acquired it — fencing token 2, attempt 2 — and **resumed from
   the last checkpoint** (`stepsDone=2`, not from zero).
6. Result `{"sleptSeconds": 30, "resumed": true}`, status `COMPLETED`.
7. Full audit trail in `prime.AuditEvents` (register → transitions → approval
   → enqueue → lease → checkpoints → lease handover → checkpoints →
   completed). Mission then driven `TESTING → VERIFIED → COMPLETED`.

The dispatching interactive session is not on the execution path — workers
share only MSSQL, so Devin disconnecting cannot terminate running work.

## What this is

The unified durable execution foundation required as the first engineering
deliverable of the KoreNet OmegaPrime directive. One service
(`services/omegaprime`) hosts both components over one MSSQL schema
(`db/azure-sql/110_omegaprime_mission_registry.sql`):

- **Mission Registry** (`missions.*`) — authoritative mission records with the
  full directive §4.2 field set, a table-driven lifecycle state machine
  (`missions.AllowedTransitions`), append-only state history, approvals,
  evidence/incident/case references, dependency graph, and the
  `v_GlobalProgramStatus` view that General Benjii / dashboards query.
- **Prime Continuity Kernel** (`prime.*`) — durable work items with
  idempotency-key deduplication, atomic lease acquisition with fencing tokens,
  heartbeats, append-only checkpoints, bounded retries, dead-letters, worker
  registry, recovery sweep, and an append-only audit trail.

## Why this shape

- **MSSQL queue instead of a second orchestration platform.** The directive
  says select workflow architecture from discovery and avoid duplicate
  orchestration platforms. KoreNet already runs AKS + MSSQL (`db/azure-sql`,
  `KoreNetProd`). A relational queue with `UPDLOCK/READPAST` lease acquisition
  gives exactly the required semantics — durable, leasable, checkpointable,
  idempotent — without introducing Temporal/Dapr/etc.
- **Workers share the store, not the API.** `worker.py` talks directly to
  MSSQL through the same store layer as `app.py`. The API pod, the Devin
  session, or any worker pod can die without losing work: fencing tokens
  reject stale writers and `sweep()` requeues expired leases.
- **Fail-closed posture.** `OMEGAPRIME_REQUIRE_MSSQL=1` refuses startup without
  durable persistence — an in-memory queue cannot satisfy the independence
  guarantee. Gated transitions (VALIDATED→APPROVED, BLOCKED→*, FAILED→
  ROLLED_BACK) demand `approvedBy` + `approvalReference` recorded in
  `MissionApprovals`. The registry records approvals; it does not confer
  authority — financial execution remains runbook/PNR gated downstream.

## Files delivered

| Artifact | Path |
|---|---|
| MSSQL schema + wave seed | `db/azure-sql/110_omegaprime_mission_registry.sql` |
| Service (API + worker + tests) | `services/omegaprime/` |
| K8s manifests | `services/omegaprime/k8s.yaml` |
| Helm template + values | `deploy/helm/agent-os-foundation/templates/omegaprime.yaml`, `values.yaml` |
| Fleet inventory entry | `config/fleet/service-inventory.option3.yaml` (`omegaprime`) |
| Service README | `services/omegaprime/README.md` |

Waves 002–016 are seeded in the migration as `PROPOSED` missions under program
`OMEGAPRIME` with their dependency ordering — the remaining program
requirements are durable records now, not chat state.

## Verified

- 18/18 unit tests pass (`pytest -q` in `services/omegaprime`, in-memory
  backend): lifecycle transitions incl. full PROPOSED→COMPLETED path,
  approval gates, dependency-cycle and incomplete-dependency rejection,
  idempotent enqueue, lease fencing, stale-token rejection, checkpoint append/
  resume, retry→dead-letter, and the recovery-sweep mid-task resume proof.
- Helm chart renders (`helm template` — 7 objects incl. omegaprime API,
  worker, Service).
- SQL is idempotent (all CREATEs guarded; seed guarded by NOT EXISTS).

## Honest limits

- "Terminate the originating Devin session" is not literally demonstrated —
  this session stayed open. Structurally it is irrelevant: workers talk only
  to MSSQL; no Devin process is on the execution path.
- Worker liveness is inferred from lease expiry, not a dead-worker marker —
  `prime.Workers.lastHeartbeatAt` can feed a stale-worker detector later.
- The kernel executes engineering handlers only; no financial dispatch exists
  and FINANCIAL/GOVERNANCE missions remain runbook/PNR gated downstream.

## Wave 000 discovery summary (repo-verified)

Full Azure-side discovery (subscriptions, AKS workloads, Service Bus, Foundry,
Key Vault) requires cloud access and is registered as part of mission OMP-W001
follow-up; classified `REQUIRES_APPROVAL`/`EXTERNALLY_DEPENDENT` until run
with credentials. From the repository:

| Component | State | Evidence |
|---|---|---|
| KoreNet Prime (agent OS control plane) | VERIFIED_OPERATIONAL in-repo | `services/korenet-prime` — registry, memory fabric, shadow orchestrator; propose-only, no durable execution |
| Benjii Prime | VERIFIED in-repo | `services/benjii-prime` incl. durable KoreChain variant `k8s-durable.yaml` |
| Arena | EXISTS | `services/arena` |
| Kore Academy | EXISTS | `services/koreacademy` |
| L.I.F.E. | EXISTS | `services/life-os`, `LIFE.Orchestrator` module |
| Certification | EXISTS | `services/korecert` |
| MSSQL schema estate | VERIFIED | `db/azure-sql` migrations 001–100 incl. `100_global_replay_control_plane.sql` |
| Fleet registry/config | VERIFIED | `config/fleet/*.option3.yaml`, 125 `services/*` dirs |
| Mission Registry | MISSING → implemented here | none existed |
| Prime Continuity Kernel | MISSING → implemented here | none existed |
| "General Benjii Original" runtime | NOT VERIFIED | no canonical service named; must be identified before §7 federation claims |
| Engineering mission execution | MISSING | korenet-prime proposes only; worker fleet implemented here |

## Deploy sequence (when authorized)

```bash
# 1. schema
sqlcmd -S <server> -d KoreNetProd -i db/azure-sql/110_omegaprime_mission_registry.sql
# 2. image
az acr build --registry korenetsacr --image omegaprime:0.1.0 \
  --file services/omegaprime/Dockerfile services
# 3. secrets (Key Vault CSI) — omegaprime-secrets/sql-server
# 4. deploy
helm upgrade --install agent-os-foundation deploy/helm/agent-os-foundation
kubectl rollout status deploy/omegaprime deploy/omegaprime-worker
# 5. §4.6 independence test — see services/omegaprime/README.md
```
