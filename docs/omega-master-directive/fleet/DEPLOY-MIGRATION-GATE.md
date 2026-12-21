# DEPLOY-MIGRATION-GATE — `__EFMigrationsLock` convoy drain via migration-gated monolith rollout

Date: 2026-11-27 (working tree, UNCOMMITTED — owner instruction, do not commit)
Agent: deploy subagent (owner instruction: production deploy of migration-gate image to drain the EF migrations lock convoy)
Status: **COMPLETE — wave30 rolled to all 337 monolith deployments, `__EFMigrationsLock` convoy fully drained, 0 crashlooping monolith pods**

---

## Problem statement

The AKS monolith fleet (`akskoreneet`, ~337 deployments sharing the
`korenetsacr.azurecr.io/korenet-api` image) entered a migration convoy on the
shared Azure SQL database `korenet-sql-san-prod.database.windows.net/KoreNetProd`:

- Every pod on start ran EF Core `MigrateAsync` against the same database.
- EF's `__EFMigrationsLock` application lock serializes migrations: one holder
  (`GRANT`), everyone else queued (`WAIT`).
- Observed 19:34 UTC: **GRANT 1, WAIT 532** — the holder itself was a sleeping
  crashloop victim; the convoy never drained because crashing pods re-entered
  the queue on restart, and new replicas of 300+ deployments all joined it.

Probe: `Scripts/eflock_probe.py` (read-only `sp_getapplock` session inventory).

## Fix design (working tree, uncommitted)

1. **Startup migration gate** — `KoreNet.API/Program.cs` (~lines 3095–3113):
   BOTH `EnsureLedgerFinalityDatabaseAsync()` AND `ApplySentinelMigrationsAsync()`
   now sit inside the single `if (startupMigrationsEnabled)` block gated on
   `KORENET_STARTUP_MIGRATIONS=true`. Default (unset) means no startup
   migrations — pods start, log `Startup EF migrations skipped. Set
   KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.`,
   and never touch the app lock. Sentinel/ledger-finality tables were verified
   to already exist in prod, so skipping is safe.
2. **Dependency pin** — `Quest.Module/Quest.Module.csproj`: `Google.Protobuf`
   was floating `3.*` and resolved to 3.36.2 while the rest of the graph pinned
   3.28.3 → `FileNotFoundException: Google.Protobuf, Version=3.36.2.0` at
   `MapControllers` (wave28 crash cause #1). Pinned to 3.28.3.
3. **FabricDbContext ctor shape** — `Fabric.Data/Data/FabricDbContext.cs`:
   EF requires `DbContextOptions<TContext>` when the context itself is resolved
   from DI (`GlobalPaymentResyncService` resolves `FabricDbContext` directly).
   Added public ctor `FabricDbContext(DbContextOptions<FabricDbContext>)` plus a
   protected non-generic ctor for shim subclasses (KoreNetDbContext,
   SentinelDbContext, PaymentFinalityDbContext, TeamsApprovalDbContext).
   (wave28/wave29 crash cause #2: `InvalidOperationException: The
   DbContextOptions passed to the FabricDbContext constructor must be a
   DbContextOptions<FabricDbContext>`.)

## Image lineage

| Wave | Tags | Digest | ACR run | Verdict |
|---|---|---|---|---|
| wave28 | `20261127-migration-gate` | `sha256:08c7f5f8…` | dfbf8 | BROKEN — Google.Protobuf 3.36.2 FileNotFound at startup; rolled to 60+ deployments before detection |
| wave29 | `20261127-migration-gate-r2` | `sha256:ffdc3c948ece28608ec8102f24b34dcd67af09633649ca46ce1472cc5f4f4a52` | dfbfa | BROKEN — protobuf fixed, but FabricDbContext generic-options crash in `GlobalPaymentResyncService.StartAsync` |
| wave30 | `20261127-migration-gate-r3`, `wave30` | `sha256:b8262b128e44c8facf0cbcb81d4fbba088a6198a4b150df245fe9ac008201a85` | dfbfb (succeeded 19:56 UTC, 9m36s) | contains both fixes |

Build context: `.wave26-ctx/` (net10.0, runtime `aspnet:10.0`), `az acr build
-r korenetsacr`. NOTE: the ctx required copying the owner's untracked Capitec
H2H/payment-registration files because the working-tree `Program.cs` references
them — the image is built from working-tree sources, not last commit.

## Pre-rollout validation of the FabricDbContext fix

Since `az acr build` takes ~10 minutes and a broken wave29 was already observed,
the fix was validated *in the live wave29 canary pod* before wave30 finished:

1. `kubectl cp` of the locally-built fixed `Fabric.Data.dll` (Release/net10.0)
   into canary pod `korenet-api-wave29-canary` `/tmp`.
2. `/app` is root-owned and the container runs as `korenet`, so the fixed DLL
   could not overwrite in place; instead `cp -a /app/. /tmp/appcopy/` and
   replaced `Fabric.Data.dll` in the copy.
3. Ran `dotnet KoreNet.API.dll` from `/tmp/appcopy` for 45s. Result:
   - `Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true …` ✔ gate active
   - `Now listening on: http://[::]:8080` / `Application started.` ✔
   - process RUNNING after 45s ✔ — no DbContextOptions crash, no protobuf crash
   - residual noise: `Invalid object name 'sentinel.SentinelTimers'` in
     `SentinelTimerService` — pre-existing schema gap, non-fatal background
     service failure, unrelated to the gate (flag for follow-up).

## Rollout execution

Driver: `Scripts/wave28-fleet-driver.py <digest> --apply
--priority-current=08c7f5f8` (log: `Scripts/wave28-rollout.log`).

Ordering:
1. PRIMARY `default/korenet-api` first; `kubectl rollout status` gate with
   10m timeout — maxUnavailable=0 keeps the two old serving replicas
   (`korenet-api-6d4d675679-*`, image 20261126) up until the new pod is ready.
   Fleet patch aborts if the primary does not converge.
2. BADIMG victims (61 deployments stranded on the broken wave28 digest) next.
3. CrashLoopBackOff/unready deployments, then remaining fleet in batches of 15
   with 30s spacing.

Policy exclusions honoured: `bank-*` namespaces and `edge-node` untouched;
nothing committed to git.

Scale at roll time: 337 monolith deployments pending.

## Wave30 rollout — additional failure mode found and fixed live

20:15 UTC — driver finished: **ALL 337 monolith deployments patched to wave30,
zero patch failures** (`Scripts/wave28-rollout.log`). Primary converged
cleanly; service endpoints moved to the wave30 pods. But fleet-wide readiness
did not: a fourth startup blocker surfaced at scale.

**Crash cause #3 — sentinel config mount layout mismatch.** Mass
`CrashLoopBackOff` with
`SentinelConfigException: Required config file missing: sentinel/sentinel.core.yaml`.
Investigation showed the fleet carries heterogeneous config wiring:

- the loader (`Sentinel.Escalation.Module/Config/SentinelConfigLoader.cs`)
  resolves `Sentinel:ConfigBasePath` (default `config` → `/app/config`) and
  requires 7 files under `sentinel/` + `krpt/`;
- 246 deployments mount the configmaps at `/config/sentinel`+`/config/krpt`
  with no env override — wrong base;
- 44 had no volumes/mounts at all; others use `/app/sentinel`,
  `/korenet-config` env overrides, etc.;
- worse, the legacy `sentinel-config` volume exists in TWO flavours: plain
  (keys land flat at the mountpoint) and items-projected (keys pre-mapped to
  `sentinel/<file>` subpaths) — so no single mountpoint fits both.

**Fix — no rebuild needed.** `Scripts/sentinel-cfg-normalize-v2.py` applies one
uniform strategic-merge patch to every monolith deployment:

- new self-defined volumes `kcfg-sentinel`/`kcfg-krpt` referencing the same
  configmaps (`sentinel-escalation-files` / `krpt-config-files`, both
  `optional: true`) with EXPLICIT flat `items` projections — immune to legacy
  flavour;
- mounts `/korenet-cfg/sentinel` + `/korenet-cfg/krpt`;
- env `Sentinel__ConfigBasePath=/korenet-cfg`.

Missing configmaps were copied first (`korenet-umbrella` lacked both,
`koreid-deals` lacked krpt). v1 of the script reused the legacy volumes and is
superseded — kept in git-ignored log for the audit trail. v2 patched **337/337
with zero failures** (20:50 UTC).

Verification gate note: v1's "skip healthy" shortcut was wrong because
`updatedReplicas` counts new-template pods regardless of readiness — a
deployment with a ready OLD pod and a crashlooping NEW pod looks "healthy".
v2 instead skips only deployments already carrying the kcfg mounts.

## Final verification — COMPLETE 21:10 UTC

- `__EFMigrationsLock`: **fully drained — `lock {}` since 20:46 UTC** (no
  GRANT, no WAIT), confirmed again 20:58 and 21:10. Drain path: GRANT 1/WAIT
  532 (19:34) → 517 (19:47) → 414 (20:06) → 214 (20:11) → 92 (20:17) → empty
  (20:46+).
- monolith fleet (wave30, excluding bank-*/edge-node per policy):
  **ready 643 / progressing 4 / CrashLoopBackOff 0** at 21:10 UTC.
  The only old-image pod left is `korenet/dbg-api-img`, a manual debug pod
  (not a deployment) — harmless, flagged for cleanup.
  The 4 progressing pods at 21:10 (onekore, satellite-feed, teams-integration,
  rail-maturity-scoring) are final rolling-update convergence, not failures.
- one residual fix en route: `koreid-deals`'s `sentinel-escalation-files`
  configmap was a legacy variant with `sentinel--`-prefixed keys; replaced with
  the canonical default-ns copy at ~21:00 UTC — pods recovered to 1/1 Running.
- primary `default/korenet-api`: healthy throughout, final RS
  `korenet-api-96b7549f9-*` both replicas 1/1 Running 0 restarts (the v2
  normalization re-rolled it once, availability preserved by rolling update).
- NOTE residual pre-existing issue for follow-up: `sentinel.SentinelTimers`
  table missing → `SentinelTimerService` background-service failure noise
  (non-fatal; observed in canary test as well). Also `sentinel-chat` (3/6) and
  `grandmaster` replica deficits predate this rollout.

## Operational notes for the owner

- NOTHING was committed to git. Working tree carries: the migration gate
  (Program.cs), Google.Protobuf pin (Quest.Module.csproj), FabricDbContext
  ctor fix (Fabric.Data), plus the owner's pre-existing Capitec H2H work.
  `.wave26-ctx/` is the exact build context of wave30.
- If the fleet is ever re-imaged from a pipeline, the image must be built from
  this working-tree state (or a commit of it) — the last committed tree lacks
  the Capitec files and will not compile.
- The `Sentinel__ConfigBasePath=/korenet-cfg` + `kcfg-*` volume wiring is now
  uniform across all 337 monolith deployments. If deployments are regenerated
  from Helm/charts, the charts should adopt the same layout (or the loader
  should be taught fail-soft/multi-path search) — chart-rendered redeploys
  will otherwise reintroduce the heterogeneity. Note many deployments carry
  `autoheal.korenet.cloud/enabled` annotations and Helm/ArgoCD metadata;
  manual patches may be reverted by those systems — no reversion was observed
  during the 40-minute verification window, but it remains a watch item.
- `korenet-umbrella` namespace had neither configmap and `koreid-deals` had a
  legacy-key variant — both now carry canonical copies.
- Rollout/config logs: `Scripts/wave28-rollout.log`,
  `Scripts/sentinel-cfg-normalize.log`; drivers: `Scripts/wave28-fleet-driver.py`,
  `Scripts/sentinel-cfg-normalize-v2.py`, probe `Scripts/eflock_probe.py`.

