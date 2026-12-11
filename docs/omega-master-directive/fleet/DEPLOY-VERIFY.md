# DEPLOY-VERIFY — Post-Rollout Verification of `korenet-api:7.7.7-evidence-9582b23fe0-net10`

- **Verified:** 2026-11-27 ~17:30–17:45 UTC (cluster `akskoreneet`, context `akskoreneet-admin`)
- **Verifier:** deploy verification agent (READ-ONLY — no mutations performed)
- **Target digest:** `sha256:81052557e4f7870b9f20b3d209d4fcb3e29fcee777dcd80e6cfc5e15a99df18c`
- **Predecessor report:** `DEPLOY-SERVICES.md` (334/337 ready at report time, 59+ CrashLoopBackOff during convergence)

---

## 1. Headline finding — `__EFMigrationsLock` is ORPHANED and blocking the rollout

**The migration-lock problem has NOT self-healed. It will not reliably self-heal. Precise diagnosis:**

Direct query against `korenet-sql-san-prod.database.windows.net` / `KoreNetProd`
(`sys.dm_tran_locks` + `sys.dm_exec_sessions`, read-only):

```
resource_type = APPLICATION, resource_description = '0:[__EFMigrationsLock]:(3c77f64f)'
17:30 UTC:  GRANT = 1   WAIT = 561–609
17:38 UTC:  GRANT = 1   WAIT = 592
```

**Holder at 17:30 UTC:**
- session_id **7154**, host `satellite-feed-5d4847b9d4-vpbcq` (`EFCore/10.0.3`),
  status **sleeping**, `open_transaction_count = 0`, **no active request** — yet still
  holding the eXclusive session-scoped applock.

**Holder at 17:38 UTC (rotated):**
- session_id **2091**, host `korenet-akskoreneet-frontliners-67b4f46cdd-l49hr`,
  again **sleeping** while holding the lock.

### Root cause chain (evidence-backed)

1. Every monolith pod runs an EF migration check at startup. The logs explicitly show
   `No migrations were found in assembly 'Fabric.Data'` — **there is nothing to migrate**;
   the acquire/release cycle is pure overhead.
2. Pods acquire `sp_getapplock @Resource='__EFMigrationsLock', @LockOwner='Session'` fine,
   but the **`sp_releaseapplock` call itself times out / fails under contention**
   (evidence in `default/korenet-api-768899cf4c-ksh2x` logs):
   ```
   fail: Microsoft.EntityFrameworkCore.Database.Command[20102]
         Failed executing DbCommand (227ms) ... sp_releaseapplock @Resource = '__EFMigrationsLock' ...
   fail: ... sp_getapplock ... Execution Timeout Expired (30,235ms)
   [LEDGER-FINALITY-DB] startup attempt 1/6 failed (SqlException: Execution Timeout Expired...)
   ```
3. Because the lock is **session-scoped** and the release never completes, the lock leaks
   onto a still-open pooled SQL session. The holder pod is often **healthy/Running** (it
   finished or abandoned its migration check), so its TCP connection stays alive and the
   applock never auto-releases. `dm_exec_requests` shows **zero active requests** on the
   holder — it is idle-sleeping, not migrating.
4. ~590 other pods sit in `WAIT`, hit the 30s command timeout, fail startup attempt after
   attempt (`1/6 … 6/6`), and crash → CrashLoopBackOff convoy. The lock only rotates when a
   holder pod happens to die for other reasons (observed rotation satellite-feed → frontliners).
5. At 17:39 UTC the original holder pod `satellite-feed-5d4847b9d4-vpbcq` was observed
   **Terminating** (not by this agent — plausibly autoheal or a concurrent operator). If the
   termination pattern continues, the lock may keep rotating orphan-to-orphan rather than
   draining, because every new acquirer hits the same release failure under contention.

### Intervention required (NOT performed — read-only mandate)

Smallest precise actions, either of:
- `KILL 2091` (or whichever session currently holds the GRANT) on `KoreNetProd` — releases
  the applock immediately; or
- delete the holder pod (`kubectl delete pod <holder>`), which closes the TCP session and
  releases the lock.

**Caveat:** because the release failure is contention-driven, the orphan can re-form after
each manual release. The durable fixes (for owner decision, not executed):
- stop running the EF migration check per-pod when `No migrations were found` (gate it
  behind a flag or run once as a Job), or
- use `LockOwner='Transaction'`-style scoping / retry with backoff + jitter instead of 337
  replicas stampeding `sp_getapplock` simultaneously, or
- stagger the rollout so <N pods contend at once.

---

## 2. Fleet convergence sweep (17:35–17:40 UTC)

### Digest correctness — COMPLETE

| Metric | Value |
|---|---|
| Monolith deployments on `korenet-api` image | **337** |
| On correct digest `sha256:81052557…` | **337 / 337 (100%)** |
| On wrong digest | **0** |

### Pod health

| Metric | Report time (DEPLOY-SERVICES) | Now |
|---|---|---|
| Pods CrashLoopBackOff fleet-wide | 59+ | **8** |
| Pods Running (cluster-wide, incl. kube-system) | — | 7,196 |
| Pods Error | — | ~9 (mostly migration-lock stragglers) |

### Per-namespace summary (total / bad)

| Namespace | Total pods | Bad | Note |
|---|---|---|---|
| default | 1,097 | ~6 | korenet-api new RS crashlooping; job-pod Errors predate rollout |
| korenet | 1,229 | ~7 | clearing-sa, korevault-master, korecrm, cardprocessor, chain-deployment, ledger-dashboard crashlooping — all EF-lock waiters |
| koreid-deals | 11 | 2 | `koreid-deals` 2 pods CrashLoopBackOff (11 restarts) — EF-lock |
| korenet-umbrella | 3 | 1 | `rrr-ecosystem-service` CrashLoopBackOff |
| koresafe-wallets | 16 | 1 | `vale-network-integration` CrashLoopBackOff |
| all others (35 ns) | ~4,900 | 0 | clean |

### Deployments not fully ready (all on correct digest)

| Deployment | Ready/Desired | Diagnosis |
|---|---|---|
| `default/korenet-api` | 2 old serving + new RS `ProgressDeadlineExceeded` (17:19:17Z) | EF-lock orphan — see §1 |
| `default/form-43-101` | was 0/1, now Running w/ restarts | self-healing through lock convoy |
| `default/grandmaster` | 9/10 | last replica in migration convoy |
| `default/satellite-feed` | 19/20 | holder pod terminating/replacing |
| `default/sentinel-chat` | 3/4 | convoy |
| `koreid-deals/koreid-deals` | 9/10 | convoy |
| `korenet/korenet-akskoreneet-bonds` | was 0/1, now Running w/ restarts | self-healing |
| `korenet/korenet-akskoreneet-cardtokenvault` | 9/10 | convoy |
| `korenet/sre-monitoring` | 1/2 | convoy |

**No deployment is stuck/crashing because of the new image itself.** Every crashing pod
examined (`korenet-api`, `korevault-master`, `clearing-sa`, `ucc`, `quest`,
`tenant-provisioning`) shows the identical signature: start → load modules →
`Acquiring an exclusive lock for migration application` → timeout → crash.
Application-code failures: **none observed**.

Pre-existing / unrelated noise: `intel-metrics-producer-manual-09-*` and
`intel-metrics-snapshot-producer-29929665-*` Error pods in `default` are one-off job pods
5h+ old, predating the rollout.

---

## 3. Smoke tests (port-forward, high ports)

Windows port exclusions on this host block 50000–51136 (`netsh … excludedportrange`);
used 51201+.

| Check | Result | Evidence |
|---|---|---|
| `korenet-api` `/health` (svc :51201) | **200** | serving old-image pods |
| `korenet-api` `/readyz` | **200** | same |
| `verification-portal` `/health` (svc :51203) | **200** | |
| `omega-engine` `/omega/scale-control/instructions` (svc :51202) | **200** | |

### Wave-26 endpoint verification — BLOCKED, with explanation

- The two serving `korenet-api` pods (`-7xbnz`, `-g95h8`) run the **pre-wave image**
  `korenet-api:20261126-b39e8bba1623` — the rollout cannot complete because new-image pods
  crash on the orphaned EF lock. RollingUpdate `maxUnavailable: 0` keeps old pods alive
  (correctly — no ingress outage), but everything served through the primary ingress is
  still pre-wave-26 code.
- Swagger on serving pods: 9,852 paths; `paylock` → 0, `tunnel` → 0 matches,
  `parallel` → only engine routes — expected for the OLD image, not evidence of absence
  in the new one.
- Worker-style monolith pods that ARE on the new digest (e.g. `quest-…-rr6pb`) have **no
  listening TCP port at all** (`/proc/net/tcp` shows only outbound connections), so wave-26
  HTTP routes cannot be probed through them. Wave-26 verification is only meaningful on
  `korenet-api` itself once the new RS becomes Ready.
- **Positive evidence the wave-26 modules are in the new image** (`/app` listing in a
  new-digest pod): `KoreTunnel.Module.dll`, `OnOffRamp.Module.dll`, `Treasury.Module.dll`,
  `Hummingbird.Module.dll`, `FX.Module.dll`, `Quest.Module.dll`, `GlobalMesh.Module.dll`,
  `Stablecoin.Module.dll` — all present. 33 `.Module.dll` total.
  **Anomaly:** no `PayLock*`-named module DLL exists in `/app` — if PayLocksX is expected
  as a standalone module assembly it is absent; it may ship inside the monolith controllers
  or another assembly. Flag for owner confirmation against the build manifest.
- **Verdict:** wave-26 endpoint smoke (401/403/405 vs 501) cannot be completed until the
  lock orphan is cleared and the new `korenet-api` RS goes Ready. Re-run this section
  after intervention.

---

## 4. Truth-store verification — `/app/payment-truth`

Exec into serving pod `korenet-api-6d4d675679-7xbnz` (read-only `ls`/`find`):

```
/app/payment-truth/payment-truth/
  duplicate-executions.jsonl       8791 bytes, mtime Nov 25 07:07
  duplicate-executions.jsonl.lock  0 bytes,    mtime Nov 25 07:06
```

- Files exist and the pipeline structure is intact, but **no writes after Nov 25 07:07** —
  i.e. nothing written post-rollout in the serving pods.
- Caveat: `duplicate-executions.jsonl` is event-driven (written on duplicate detection),
  so absence of new rows is plausibly benign. However, with the rollout stuck the serving
  pods are still pre-wave code, and no truth-store writes of any kind post-date the
  17:04 UTC rollout restart. Re-verify after convergence; if duplicate-execution events are
  expected in normal traffic, the truth store should be re-checked within 1h of the new RS
  becoming Ready.

---

## 5. Bottom line

| Question | Answer |
|---|---|
| Fleet on correct digest? | **YES — 337/337** |
| Fleet converged? | **NO — ~90–95%**; down from 59+ to 8 CrashLoopBackOff, but a hard residue remains |
| Root cause of residue | **Orphaned `__EFMigrationsLock`** (session-scoped applock leaked by failed `sp_releaseapplock` under mass contention) — NOT the new image |
| Self-healing? | Partially — stragglers recover one-by-one as the lock rotates, but the orphan re-forms; `korenet-api` itself is `ProgressDeadlineExceeded` and cannot converge unaided |
| Production impact | **None currently** — old `korenet-api` replicas serve ingress (maxUnavailable: 0 did its job) |
| Action needed (owner) | Release the orphaned lock (KILL the GRANT session / delete holder pod), then watch convoy drain; consider disabling pointless per-pod migration check (`No migrations were found in assembly`) or staggering startup — see §1 |
| Wave-26 endpoints | Unverifiable until new RS Ready; modules physically present in image except any `PayLock*`-named assembly |
| Truth store | Structure present; no post-rollout writes yet — recheck post-convergence |

*No mutations were performed. All evidence gathered via `kubectl get/describe/logs/exec(ls)` /
read-only `sys.dm_tran_locks` queries / localhost port-forward curls.*
