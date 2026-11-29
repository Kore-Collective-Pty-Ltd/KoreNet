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
