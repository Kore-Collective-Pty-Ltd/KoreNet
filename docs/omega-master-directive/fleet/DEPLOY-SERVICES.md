# DEPLOY-SERVICES — Wave 24-27 Fleet Rollout (deploy-resume)

**Date:** 2026-11-27 (UTC) · **Agent:** deploy-resume (owner-instructed deploy)
**Cluster:** akskoreneet (context `akskoreneet-admin`) · **Registry:** korenetsacr.azurecr.io

> **Concurrency note:** a second deploy session was live in the repo/cluster during this run
> (it performed the fleet rollback off the broken digest and rolled the fleet forward by digest).
> Where actions interleaved, the end state was verified independently by this agent; both
> sessions converged on the same fixed image (digest `81052557`).

## 1. ACR build forensics (prior agent window 11:42-12:08 UTC)

All five 11:42-12:08 task runs **Succeeded** (dfbem/dfben/dfbep/dfbeq/dfber), but the monolith
image they produced — digest `sha256:a152b62b8318...` (tags `e9667b43e8-wave26`,
`7.7.7-evidence-9582b23fe0`), pushed 12:03 UTC — was **broken at runtime**:

```
Framework: 'Microsoft.NETCore.App', version '10.0.0' (x64) — not found.
The following frameworks were found: 11.0.0 at [/usr/share/dotnet/shared/Microsoft.NETCore.App]
```

**Root cause:** dependabot bumps (`0d79cff915`, `b934e17583`) moved `Dockerfile.korenet-api`
base images to `dotnet/aspnet:11.0` / `sdk:11.0` while `KoreNet.API.csproj` +
`Directory.Build.props` still target **net10.0**. .NET does not roll forward across major
versions by default, so every pod CrashLoopBackOff-ed.

**No pre-existing tag both covered waves 24-27 and ran.** Verified by git ancestry: wave
commits `6ae22b5eaf` (waves 24-25), `7aff4d6339`/`0c273dd8b8` (wave-26), `e9667b43e8`
(wave-27) are absent from the lineages of `20261126-b39e8bba1623` and `20261126-350c5cf23e80`.
Rebuild was mandatory.

## 2. Blast radius at resume time

- **337 of 338** monolith deployments had been flipped to the broken digest `a152b62b` —
  fleet-wide CrashLoopBackOff in progress (admin-backend, balkc-ledger, jurist, flashloan,
  kip, satellite-feed, ledger-truth-grpc observed crashing).
- The concurrent session rolled the fleet back to a pre-wave working digest
  (`8aa4ac3b...`, image built 2026-11-25) restoring service, then forward to the fixed build.

## 3. Fixed image — `7.7.7-evidence-9582b23fe0-net10`

- ACR run **dfbes** (16:52 UTC, 13m23s, Succeeded), pushed 17:05:58 UTC.
- Digest: `sha256:81052557e4f7870b9f20b3d209d4fcb3e29fcee777dcd80e6cfc5e15a99df18c`
- Base pinned to `dotnet/aspnet:10.0` — runtime mismatch resolved.
- **Wave completeness verified in-pod**: `/app` contains `GlobalMesh.Module.dll`,
  `Hummingbird.Module.dll`, `FX.Module.dll`, `Quest.Module.dll`, PayLocksX/OnOffRamp
  module assemblies — the full 96-project closure wired into KoreNet.API in waves 24-26.
- Content lineage = HEAD `37d0f59af6` (waves 24-27 inclusive); uncommitted working-tree
  Capitec-H2H deltas correctly excluded.

## 4. Rollout status (verified ~19:20 UTC)

| Component | Image | Replicas ready | Evidence |
|---|---|---|---|
| default/korenet-api | `korenet-api@sha256:81052557...` | old replicas serving; new pod in migration-lock contention | see section 5 |
| default/korenet-korenet-api | same | **2/2 ready** | rollout status |
| korenet/korenet-api | same | **2/2 ready** | rollout status |
| korenet/korenet-akskoreneet-korenet-api | same | **2/2 ready** | rollout status |
| **Monolith fleet (337 deployments)** | same digest | **334/337 fully ready** | `kubectl get deploy -A` sweep |
| kore-system/kore-verification-portal | `kore-verification-portal:20261127-wave25` | **3/3 ready** | `/health` HTTP 200: `{"status":"healthy",...}` |

Fleet readiness probes (`/health` on :8080) passing is the health gate — a pod only
reports Ready when the probe returns 200.

## 5. Open items / imperfect state

- **default/korenet-api** (the primary ingress deployment): new-replicaset pod is stuck in
  EF-migration lock acquisition with SQL execution timeouts (`sp_releaseapplock`,
  `__EFMigrationsLock`, LEDGER-FINALITY-DB retries). Cause: 337 monolith deployments x
  replicas all restarted within ~30 minutes and hammered `korenet-sql-san-prod` with
  migration checks. **The 8h-old replicas are still serving — no ingress outage.** Expect
  self-resolution as SQL contention drains; if still unready in ~1h, investigate the lock
  holder session on the SQL server. Deployment shows `exceeded its progress deadline`
  but pods are not crash-looping (exit 143 = probe SIGTERM during long startup).
- 3 deployments 1 replica short mid-rollout at verification time:
  `default/universal-settlement` 9/10, `koreid-deals/koreid-deals` 9/10,
  `korenet/sre-monitoring` 3/4 — all converging.
- **Unrolled:** standalone per-module images (`paylocksx:77.7.7`, `onofframp:77.7.7`,
  `stablecoin`, `koretunnel:77.7.7`, `globalmesh:77.7.7`, treasury/omniview images) predate
  the waves. The module code IS deployed inside the monolith; the standalone module
  services still run pre-wave builds and need per-module rebuild + rollout (not started).
- **default/verification-portal** runs the *admin-portal* image, not the verification-portal
  service — pre-existing condition, unchanged. The real service is kore-system/kore-verification-portal.
- **Dependabot hazard:** `Dockerfile.korenet-api` + `Dockerfile.api.777` in the repo root
  still reference dotnet 11 base images. Any future monolith build using them breaks again.
  Either revert bumps `0d79cff915`/`b934e17583` or retarget csprojs to net11.0.
- **ArgoCD drift:** app `korenet-akskoreneet` (selfHeal, targetRevision `f4b9d71fa9`) renders
  `korenet-api:77.7.7`-era tags in the umbrella values. The rolled deployments patched here
  are not ArgoCD-tracked (no tracking labels) so they will not be reverted, but the GitOps
  source of truth should be updated to the wave-27 image for durability.
- `.wave26-ctx/` build context plus `Scripts/wave27-monolith-rollout.py`,
  `Scripts/wave27-fleet-driver.py`, `Scripts/wave27-rollout.log` left in repo for reuse/audit.

## 6. Timeline (UTC)

- 11:42-12:08 prior agent builds; 12:03 broken image pushed; fleet flipped to it.
- ~16:30 resume: diagnosis (net10 vs net11 runtime mismatch).
- 16:52 fixed build started (dfbes), 17:05 pushed as `7.7.7-evidence-9582b23fe0-net10`.
- 16:54 verification-portal `20261127-wave25` built, rolled, 3/3 healthy.
- 17:05-19:20 fleet rolled to digest `81052557`; 334/337 ready at report time.
