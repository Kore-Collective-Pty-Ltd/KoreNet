# CAP-REGISTER — Omega Capability Register Investigation
**Agent:** CAP-REGISTER (explore) — report adopted by orchestrator
**Date:** 2026-11-22 | **Scope:** read-only investigation + orchestrator merge

## Verdict
**RESOLVED.** The canonical register `KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs`
held **76 entries on main**; the 77th (`OMEGA-A17 OmegaInfinityPrime`) plus all
`ImplementedBy` backing services existed only in the `.wt-pr2` worktree. The
orchestrator merged that workstream onto the current branch:

- `EndState/OmegaCapabilityCatalogue.cs` — 77 entries, every `ImplementedBy` populated
- `Capabilities/OmegaFunctionalRequirements.cs` (10 Tier-20 services)
- `Capabilities/OmegaTier30/40/50Capabilities.cs` (30 services)
- `Capabilities/OmegaAdvancedCapabilities.cs` (16 services + OmegaInfinityService)
- `Capabilities/OmegaInfinityPrime.cs` (OMEGA-A17)
- `EndState/OmegaIntegrationProbe.cs`, `EndState/OmegaMqsgaEvidenceAuditor.cs`,
  `EndState/OmegaProbeEvidenceFeed.cs` (dependencies_satisfied measured)
- `Extensions/OmegaEngineServiceCollectionExtensions.cs` — all 77 services DI-registered
- Tests merged: `OmegaCapabilityTests.cs`, `OmegaOmegaEndStateTests.cs`,
  `OmegaEndStateFeedAndQueueTests.cs`, `OmegaIntegrationProbeTests.cs`
- **Rejected:** `.wt-pr2` `DigitalTwin.cs` floor semantics (`<` vs `<=`) — unpinned
  change that broke `TwinDomainTests.Materialised_scenario_projects_non_authoritatively`;
  reverted. `packages.lock.json` diffs not taken (branch-divergent).

**Verification:** `dotnet build KoreNet.OmegaEngine` 0/0; `dotnet test
KoreNet.OmegaEngine.Tests` **206/206 passed** including the new
`Every_catalogue_entry_is_backed_by_its_own_registered_service` and
`Every_capability_probe_self_verifies_operational`.

## (a) Capability registers found

| # | Path | Items | Nature |
|---|------|-------|--------|
| 1 | `KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs` | **77 (post-merge)** | Canonical §1 registry (compiled) — AUTHORITATIVE |
| 2 | `.wt-pr2/.../OmegaCapabilityCatalogue.cs` | 77 | Same file, worktree revision (merged) |
| 3 | `src/KoreNet.AzureSql/Omega/OmegaSeedProfiles.cs` | 20 (+1 ABIF) | Certification seed profiles OMEGA-01..20 |
| 4 | `docs/omega-gap-matrix/02_COMPLETE_FAMILY_REGISTER.json` | 100 families | Family register (different axis) |
| 5 | `docs/omega-master-directive/01_IMPLEMENTATION_COVERAGE_MATRIX.json` | 21 rows | Coverage matrix keyed by directive §3–§43 |
| 6 | `estate/omega_full_capability_manifest.json` | 10,843 | Whole-estate index, not Omega capabilities |
| 7 | `KORENET_CAPABILITY_MATRIX.json` | ~30 services | Service/platform matrix |
| 8 | `OMEGAFINAL-LIBRARY/27_BRIDGES/BANKING_BRIDGE_CAPABILITY_REGISTRY.json` | 14 | Bank/rail registry, all UNKNOWN |
| 9 | `db/azure-sql/111_kuao_capability_registry.sql` | 0 rows | Schema only |
| 10 | `certification/OMEGA_CERTIFICATION.json/.md` | 16 gates | Certification gate model |

## (b) Definitive tier list (two systems)

**System 1 — `OmegaTier` enum** (`OmegaCapabilityCatalogue.cs:8`):
`Omega20=20`, `Omega30=30`, `Omega40=40`, `Omega50=50`, `Advanced=60`.
Cumulative tiers — a Tier-40 estate includes Tiers 20+30; Advanced sits beside.

**System 2 — gap-matrix maturity ladder** (`docs/omega-gap-matrix/10_CRITICAL_PATH.md`):
TIER 0 DISCOVERY → 14 OMEGA FINAL (0 DISCOVERY, 1 FOUNDATION, 2 CORE,
3 INTEGRATED, 4 PRODUCTION, 5 SOVEREIGN, 6 OMEGA, 7 OMEGA PRIME, 8 OMEGA ULTRA,
9 OMEGA ULTRA PRIME, 10 OMEGA ULTRA PRIME INFINITY, 11-13 INFINITY+/++/+++,
14 OMEGA FINAL). System tier = weakest family.

## (c) Catalogue composition (post-merge, 77 `E(` calls)
- Tier Omega-20 = **30**: OMEGA-01..18 + 10 functional ids (OMEGAAUTONOMY,
  OMEGAINTELLIGENCE, OMEGATRUST, OMEGASECURITY, OMEGAGOVERNANCE, OMEGALEDGER,
  OMEGASETTLEMENT, OMEGALIQUIDITY, OMEGAORCHESTRATION, OMEGAASSURANCE) + OMEGA-19/20
- Tier Omega-30 = 10 (OMEGA-21..30); Tier Omega-40 = 10 (OMEGA-31..40);
  Tier Omega-50 = 10 (OMEGA-41..50); Advanced = **17** (OMEGA-A01..A17)

## (d) Gap status
Closed: the one-entry gap (`OMEGA-A17 OmegaInfinityPrime`, deps OMEGA-04 +
OMEGA-A16, "Approval- and evidence-gated advancement of the capability
lifecycle") is merged and test-verified on the working branch.

## 2026-11-28 — GitOps regression-bomb disarm (ArgoCD)

**Change (protective, reversible):** removed `syncPolicy.automated` (selfHeal) from
ApplicationSet `argocd/korenet-umbrella-multicluster` template; generated child
Application `korenet-akskoreneet` inherits the removal. Manual sync remains possible.

**Reason:** the app was pinned to stale targetRevision `f4b9d71` whose chart carries
pre-wave30 image tags (`77.7.7`-family). Auto-sync was only failing closed by accident —
an immutable-PVC error on `korenet-akskoreneet-jpm-genesis-pvc`. Had the PVC error
cleared, selfHeal would have rolled the converged wave30 fleet (337/337, digest-pinned)
back onto the broken pre-incident images. Live reality (digest-pinned images, sentinel
`/korenet-cfg` volumes, payment-truth PVCs, migration-gate posture) is divergent from
every chart version; chart convergence must precede any re-enable.

**Re-enable criteria (all required):**
1. Umbrella chart values updated to production-truth per-service images (extract from live).
2. Sentinel config volumes/mounts (`/korenet-cfg/sentinel`, `/korenet-cfg/krpt`) templated.
3. `payment-truth` PVC wiring verified (already in chart — korenet-api values).
4. `jpm-genesis-pvc` immutability conflict resolved deliberately (not by accident).
5. Diff dry-run reviewed, then targetRevision repointed to main HEAD, manual sync, monitor.

## 2026-11-29 — DbContext consolidation merge-regression sweep: 6 casualties repaired

A semantic merge regression class was root-caused fleet-wide: the November
consolidation of module-private DbContexts into the shared FabricDbContext
(e496c886c4 family) was silently reverted in module Program.cs files by later
merges while the private context classes stayed deleted — guaranteed CS0246
build breaks masked in each case by a single orphaned SnapshotResync migration
error. Casualties + repairs (all build-verified 0 errors):
- KoreNet.AccountsOrchestrator.Module (b0ce16fd00) — wiring restored, migration dropped
- KoreNet.Sovereign.Core + KoreCardOrchestrator.Module (dfcf820fe5) — the latter was
  double-wired (AddFabricData AND phantom registration); collapsed, service retargeted
  to consolidated entity sets
- Watchdog.Module, MLG.AnomalyHunt.Module, KoreVault.CreditReconciliation — same
  pattern; Watchdog lost its degraded in-memory fallback (consistent with
  consolidation), CreditReconciliation gained a FabricDb connection bridge line so
  existing env-var deployments keep their database
All orphaned SnapshotResync migrations deleted — schema is owned by Fabric.Data.
Also verified building clean: KoreNet.API, Quest.Module, Escrow.Module,
BlockchainMonitor.Module. Config-binder append-defect class remediated in the same
wave (db8a215ec5): AccountsOrchestrator bank fallback ordering + liquidity pools,
KoreSwiftNet escalation tiers, OmniView adapters repo-truth aligned with prod.
Cleanup candidates (non-breaking): orphaned private contexts in Escrow.Module +
BlockchainMonitor.Module; unwired EfQuestTrainingAttestationStore in Quest.Module;
four separate SentinelDbContext definitions warrant design review.
## 2026-11-29 — GitOps convergence COMPLETE (ArgoCD re-enabled)

**Outcome:** ApplicationSet `korenet-umbrella-multicluster` converged and automated
sync/selfHeal re-enabled after verification. targetRevision repointed
`f4b9d71` -> `1b5f49604d` (main-validated chart: payment-truth wiring, merge-converged).

**Verification evidence:** manual sync of `korenet-akskoreneet` — 1,422 resources,
0 SyncFailed, phase Succeeded. Residual drift: 3 cosmetic resources (payment-truth PVC
labels; 2 ServiceAccount annotations). Not one deployment reverted to chart tag images —
proof the ignoreDifferences image/env/volumes/replica cover holds. Payment-truth PVC
Bound (azurefile-csi RWX 1Gi). Fleet uniform on parallel-session wave digest `101b8386`
(333 deployments, rolled out-of-band per design).

**Design confirmed:** fleet images are managed out-of-band (digest pinning) BY DESIGN —
the chart never governs pod-template image/env/volumes/replicas; GitOps governs object
topology, configmaps, ingresses, services. ignoreDifferences extended with
Deployment/StatefulSet volumes+volumeMounts and PVC /spec (immutable drift).

**Residuals:** 2 ServiceAccount annotation diffs + payment-truth PVC metadata diff —
cosmetic, non-blocking. intel-metrics-snapshot-producer cronjob OOMKilled loops are a
pre-existing unrelated workload issue.

## 2026-11-29 — GitOps convergence FINAL: sync=Synced health=Healthy

Application `korenet-akskoreneet` reached fully green state. Final residuals resolved:
payment-truth PVC + 2 ServiceAccounts were operator-managed objects carrying ArgoCD
tracking annotations but absent/mismatched in desired state (chart renders korehq SA in
wrong namespace; quest-dashboard SA renders an unsubstituted workload-identity placeholder;
PVC intentionally excluded via existingClaim). Tracking annotations removed — objects are
now honestly operator-managed, same posture as Secrets. SA ignoreDifferences extended with
automountServiceAccountToken/imagePullSecrets/secrets. Self-heal active and safe.

## 2026-11-29 — Residual remediation wave (parallel): all items closed and live-verified

- **intel-metrics-producer OOM**: root-caused to multi-GB full-object accumulation in the
  cluster-only hand-applied script variant; rewritten with streaming pagination + per-type
  projections + shared inventory cache (27-builder differential test byte-identical).
  Live pods now complete; 8Gi stopgap no longer needed. RBAC gap (serviceaccounts/configmaps/
  pvcs + rbac binding lists) repaired live + durably in repo — access domain 403 resolved.
- **OmniView degradation fully remediated** (image omniview:20261129-omnifix2, ACR run dfbha):
  (a) ExpectedChainId root cause proven by minimal repro — the .NET config binder APPENDS
  configured array entries after pre-populated code defaults instead of merging by index;
  Find() hit the empty default. Both chain adapters now prefer configured entries;
  contiguous env config applied live + in helm values. (b) visibility worker sync scope
  disposal threw on IAsyncDisposable-only adapter — now await using CreateAsyncScope;
  ServiceBus adapter DisposeAsync hardened idempotent. Live verified: zero chain errors,
  zero disposal errors. Dockerfile.service fixed to repo-root context (KoreNet.Common ref).
- **sentinel.SentinelTimers**: EF-exact idempotent migration created + applied to KoreNetProd
  (146/148 statements; 2 errors are a pre-existing splitter artifact in the legacy
  ShadowLedgerAmountNumeric file, documented). Table verified live.
- **Chart SA defects**: korehq SA renders into release namespace; quest-dashboard broken
  workload-identity placeholder removed (SA create:false in values-adopt anyway).
- **dbg-api-img** leftover 43-day Completed debug pod removed.
- CustomerLayerSettlements missing-column issue confirmed already remediated (parallel session).
- AtomicSwap migration confirmed applied (evidence module-ddl-sqlserver-atomicswap).

## 2026-11-29 — Migration-cutover baselining + branch convergence (PR #8779)

The deepest structural defect of the consolidation era root-caused and eliminated:
databases pre-dating the shared-Fabric consolidation can never run
FabricDbContext.Migrate() — module-private migration histories interleave across
13 per-schema history tables and the fabric baseline was never recorded, so startup
migration replayed the full baseline and died on the first pre-existing object
(invariants.acknowledgement_events), proven live in three independent module
rollouts. Resolution follows the KoreNet.API production-proven pattern: startup
migration gated behind KORENET_STARTUP_MIGRATIONS (default skip) in all six
consolidated modules; schema applied out-of-band through the idempotent SQL runner.
EF-model-exact SQL generated + applied + verified live: korevault 4/4 tables,
sovereign 101/101, watchdog 3/3, mlg 12/12, korecard 2/2 (340 indexes). Latent
korecard FK width defect fixed. Branch convergence merge 13639f0ed4 unified the
module repairs (main) with the runtime fixes (payroll): protobuf 3.28.3 / grpc
2.71.0 pins fleet-wide, Azure.Identity 1.14.2 alignment, quest attestation wiring,
omniview adapter dedupe. All 6 target modules build 0/0 post-merge. Production:
korenet-api crashloop rolled back + root-caused to floating Grpc ranges;
sovereign-core persistence wired (KORENET_SQL_CONNECTION_STRING was absent —
persistence had never functioned, failing silently). Final gated rebuilds rolling.
Owner-decision residue: 20 sovereign indexes unbuildable on nvarchar(max) legacy
columns (performance-only; ALTER COLUMN is non-additive); watchdog legacy id-column
drift; deployment sprawl canonical-choice (4 watchdog deployments).

## 2026-11-30 — Watchdog persistence chain fully closed (seed-fix + identity-drift correction)

Final link in the module rollout wave. PR #8800 removed the duplicate
ApplyConfigurationsFromAssembly in FabricDbContext.OnModelCreating (seed entities
double-applied — EF model validation failure). Post-rollout verification exposed
the next layer beneath it: watchdog health_check_history/service_metrics/
system_health_snapshots pre-existed from module-private migrations WITHOUT identity
columns, so the idempotent EF-exact migration correctly skipped them — every write
failed SQL 515. All three tables independently verified 0 rows and FK-free before
recreation (zero-data-loss); dropped and recreated EF-exact via the migration
runner. Live verification: identity=True on all three, writes landing —
service_metrics 7 rows, health_check_history 156, system_health_snapshots 22 within
minutes; metric-write failures 42/min -> ZERO. Image watchdog:20261130-seedfix
run dfbpd, rolled on korenet/korenet-akskoreneet-watchdog. Also this round:
creditrecon default-namespace RPC 401 remediated (missing blockchain provider
config replicated; ETH/BNB scanning). GitHub main verified intact — earlier
rewrite-damage assessment was a stale-mirror artifact; PR #8779 + all convergence
content confirmed present at real tip. Residual: USDT monitored-addresses query
timeout (performance, missing-index class); local mirror 156 commits behind —
fetch before trusting.

## CAP-ROT — Fleet credential rotation executed end-to-end (2026-11-30/12-01)

Owner-directed full push-through. Evidence:

- **Service Bus**: secondary key rotated -> propagated (32 secrets) -> fleet restart -> primary key rotated (old primary invalidated). Zero-downtime sequence held.
- **Postgres (korenetprog)**: admin password rotated; discovered repo script's hardcoded old-password literal was wrong; correct old value derived from cluster state; 115 secrets / 975 keys rewritten; ledger-sync workers verified healthy post-rotation.
- **AAD client secrets**: fresh credentials minted for apps 806affba / ce73af7e / ec240c51 / b145aae8; canonical values stored in Key Vault (`client-secret-<appid8>`); 42 secrets / 116 standalone keys + 136 secrets / 1,158 connstring-embedded password fields corrected.
- **Credential hygiene purge**: 45 stale pre-rotation credentials deleted across the apps (806affba carried 17 creds back to 2025; ce73af7e 11; ec240c51 7; b145aae8 1+). b145aae8 fully re-minted after partial session-print exposure — all prior creds invalidated.
- **Entanglement found**: the old postgres password and 806affba's old client secret were the same reused string embedded in ~1,168 `Active Directory Service Principal` SQL connstrings — root cause of the mid-rotation auth casualties; corrected to per-app fresh secrets.
- **Fleet recovery**: 50 CrashLoopBackOff at incident peak -> 0 crashloops; 2,247 deployments converged; consumers self-healed on backoff retry.
- **Residual**: app 71ab2b92* (few occurrences) could not be inventoried via Graph lookup — needs owner identification; unused-but-never-exposed minted creds on 806affba/ce73af7e documented (never persisted outside memory + deleted evidence file); migration-collision latent class in fx/escrow/cardportal-type modules surfaced by mass restart — next remediation wave.


## CAP-ROT-2 - Rotation residuals remediated (2026-12-01)

- **71ab2b92 identified**: not an app registration - clientId of the AKS KV CSI secrets-provider managed identity (azurekeyvaultsecretsprovider-akskoreneet). vault-azure-creds corrected back to the MI client id; erroneous substitute app registration deleted. **vault-2 crashloop (42 restarts, 3h+) FIXED - unsealed with stored key, standby mode.**
- **sb-archiver HYT00 root-caused**: intermittent (~25%) AAD token-acquisition timeouts on per-connection SP auth without token caching; valid creds/network proven (manual LOGIN OK); predates rotation. Design-level fix queued: SQL-native auth or token-cached client.
- **Migration-gating repair wave merged (PR #8868)**: 17 modules newly gated behind KORENET_STARTUP_MIGRATIONS default-skip (FX, Escrow, BlockchainMonitor, CardManagementPortal, SAPaymentVisibility, ALIE, BRYAN, GSSC, EternalGateway, Block07, Fabric.Data, Sentinel.Module, Sentinel.Inbound.Worker, Sentinel.LedgerFinality, KoreWorkflow.Fabric, UniversalOnboarding, KoreNet.Posting) - all build-verified. ALIE phantom-DbContext consolidated into FabricDbContext with additive migration SQL.
- Residual: fx/escrow/cardportal images need rebuild+roll to close latent restart-unsafety live; untracked secrets/ dir in working tree excluded via .git/info/exclude - owner should review/remove.

## CAP-ROT-2 — Rotation residuals remediated (2026-12-01)

- **71ab2b92 identified**: not an app registration — clientId of the AKS KV CSI secrets-provider managed identity (azurekeyvaultsecretsprovider-akskoreneet). vault-azure-creds corrected back to the MI client id; erroneous substitute app registration deleted. **vault-2 crashloop (42 restarts, 3h+) FIXED — unsealed with stored key, standby mode.**
- **sb-archiver HYT00 root-caused**: intermittent (~25%) AAD token-acquisition timeouts on per-connection SP auth without token caching; valid creds/network proven (manual LOGIN OK); predates rotation. Design-level fix queued: SQL-native auth or token-cached client.
- **Migration-gating repair wave merged (PR #8868)**: 17 modules newly gated behind KORENET_STARTUP_MIGRATIONS default-skip (FX, Escrow, BlockchainMonitor, CardManagementPortal, SAPaymentVisibility, ALIE, BRYAN, GSSC, EternalGateway, Block07, Fabric.Data, Sentinel.Module, Sentinel.Inbound.Worker, Sentinel.LedgerFinality, KoreWorkflow.Fabric, UniversalOnboarding, KoreNet.Posting) — all build-verified. ALIE phantom-DbContext consolidated into FabricDbContext with additive migration SQL.
- Residual: fx/escrow/cardportal images need rebuild+roll to close latent restart-unsafety live; untracked secrets/ dir in working tree excluded via .git/info/exclude — owner should review/remove.
