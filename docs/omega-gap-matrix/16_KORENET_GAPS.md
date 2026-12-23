# 16 — KORENET GAPS

Layer 3 connectivity, the API surface and the platform core

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

`KoreNet.API` is the centre of gravity of the whole estate: 471 controller files, the PNR module,
the fleet governance endpoints, the settlement relay and most financial controllers. That
concentration is itself the largest architectural risk in the system — it is a single point of
failure with no declared failover.

Three structural problems compound it.

**Authorization posture is inconsistent at scale.** 397 of 471 controller files contain
`[AllowAnonymous]` somewhere, 1,679 times in total, and 79 carry it at class level. Individual
fixes have landed on the settlement reporting and Investec surfaces, but the class of defect
persists (G-P0-001).

**Routing ownership is contested.** Hostnames are awarded to the oldest ingress claimant, so an
ArgoCD-managed ingress can report `Synced` while being completely inert. A wildcard
`*.korenet.cloud` ingress answers undefined hosts with `korenet-api`'s health document, which
means any undefined hostname returns a healthy-looking response (G-P1-006). Any readiness tool
that does not first confirm a host has a defining ingress will produce false greens.

**Deployment has two conflicting control planes.** The ArgoCD umbrella owns the healthy
`korenet-akskoreneet-*` services; roughly 103 stray standalone Helm releases shadow them on stub
image tags, and 102 of those stray Services are live ingress backends (G-P1-003). The workflows
that re-sprayed them on every merge have been gated to manual dispatch, which stopped the
recurrence but did not remove the existing releases.

A fourth item is worth calling out because it is cheap and currently invisible: 163 deployable
components are not referenced by any CI workflow, so the running artifact can diverge from the
source with nothing detecting it.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | **P0** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | **P0** | PARTIAL | 1 | REPAIR | ENGINEERING |
| G-P1-013 — Three services have zero implementation behind live public hostnames | **P1** | CLOSED | 3 | DEPRECATE | HUMAN |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | **P1** | PARTIAL | 4 | MIGRATE | HUMAN |
| G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | **P1** | CLOSED | 4 | REPAIR | ENGINEERING |
| G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI | **P1** | OPEN | 4 | EXTEND | ENGINEERING |
| G-P1-012 — Duplicate component identities across the tree (8 name-collision groups) | **P1** | OPEN | 4 | MIGRATE | ENGINEERING |
| G-P2-002 — Six components carry a build manifest with no source (was 52; the rest was packaging) | **P2** | PARTIAL | 3 | DEPRECATE | ENGINEERING |
| G-P2-003 — Only 94 of 730 components carry a README | **P2** | OPEN | 4 | EXTEND | ENGINEERING |
| G-P2-005 — Common.Fabric sources are not valid UTF-8, and several files carry corrupted line endings | **P2** | CLOSED | 5 | REPAIR | ENGINEERING |
| G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed | **P3** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts | **P3** | OPEN | 6 | MIGRATE | HUMAN |

## Detail

### G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F76 OBSERVABILITY, F77 SRE, F02 KORENET |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Deployments run a base64 socket responder that answers every request with 200 {"status":"ok"} without reading the path. Live cluster swept clean 2026-12-02 (0 fake-200 workloads); repo deployable manifests remediated 2026-12-03 (deploy/staging/prod-deploy.yaml — the staging overlay input — now serves honest-503 fail-closed responders); residual repo findings are historical exports/snapshots plus the honest-503 koredex responder, all ratcheted. CLOSED 2025-12-03: zero fake-200 responders live AND zero in deployable repo manifests.

**Evidence.**

- Recorded finding: CRITICAL-fake-health-responder-52-workloads (proof by port-forward, 2026-07-28)
- Scripts/detect_health_spoof.py (repo-manifest ratchet) + Scripts/scan_health_spoof_live.py (cluster sweep)
- charts/balkc-ledger/Dockerfile, charts/carbon-credits/Dockerfile — `|| true` stub-image factory
- Remediated example: korenet-ledgertruth now serves 48 real routes (2026-09-03)
- Live sweep 2026-12-02 (Scripts/scan_health_spoof_live.py, decoded-payload verification): 0 fake-200 workloads cluster-wide; africa-dashboard restored to real FastAPI app (health 200 / dashboard HTML / 404), itt-dashboard + cqo + sovereign-core converted to honest-503 responders (korenet-api image lacks Service Bus env; sovereign-core port 80→8080 unprivileged bind)
- Repo remediation 2026-12-03: deploy/staging/prod-deploy.yaml (applied to akskoreneetstage via deploy/staging/overlays/) — 53 spoof responder sites rewritten to inline honest-503 fail-closed responders (python3||perl||nc chain, service-named not_implemented body); scanner findings for the file 154→0. Residual 11 spoof findings are historical records (prod-ns-korenet.yaml export, rendered/ snapshots, ops backup, _stub_deploy_patch.json) or the honest-503 koredex regional-spine manifest.

**Impact.** Every uptime, SLA and monitoring signal derived from these workloads is meaningless. Any go-live readiness verdict computed from them is unsound.

**Remediation risk.** 44 of these are on live public hostnames. Blanket removal is a multi-host outage, not a cleanup.

**Done when.**

- Zero deployments with a `command:` socket-responder payload
- Each host returns a distinguishable response for /health vs an unknown path
- Readiness probes present and meaningful on every de-spoofed workload

### G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F02 KORENET, F11 KOREAUTH, F59 BANK INTEGRATION, F70 SECURITY, F90 API / SDK |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** 79 of 471 controller files in KoreNet.API/Controllers carry a class-level [AllowAnonymous]; 1,679 [AllowAnonymous] occurrences exist across 397 controller files. Settlement reporting and Investec payment/auth endpoints were individually fixed; the class of defect was not.

**Evidence.**

- KoreNet.API/Controllers/ (471 files; measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py)
- KoreNet.API/Controllers/ApiCompatibilityController.cs, ApoController.cs, BankConnectorController.cs, BankOfAmericaController.cs, BankProxyController.cs, BofaTreasuryJournalStubController.cs, BondPortalController.cs, CoreLedgerDepositController.cs (class-level, sampled)
- KoreNet.API/Controllers/SettlementReportingController.cs — previously anonymous, now [Authorize]
- KoreNet.API/Controllers/InvestecOpenBankingController.cs — /auth + /payments previously anonymous
- 2025-12-03 re-scan (ccf081fc7e): claim stale — only 8 class-level [AllowAnonymous] remained of 485 controller files; 5 remediated to Bearer/AgentApiKey (+VectorZulu tenant scheme); 3 retained as intentional self-authenticating webhooks (Linear HMAC, KoreBridge bearer, BounceBack LICK). Key mechanism: ZeroTrustMiddleware skips ALL validation on IAllowAnonymous endpoints. ANONYMOUS-ENDPOINT-POSTURE.md committed (validation item 2).
- 2026-12-05: validation item 1 implemented — config/audit/class-level-anonymous-allowlist.json is now the machine-readable allow-list (3 self-authenticating receivers); FinancialControllerAuthorizationGuardTests.ClassLevelAllowAnonymousOnlyOnReviewedAllowList scans ALL controllers (not just financial names) and fails on any class-level [AllowAnonymous] outside the list; dedicated workflow controller-authz-guard.yml runs the guard on every PR/push touching Controllers. security_drift.py now strips // comments before attribute matching (BondPortalController/TransferExecutionController baseline entries were comment-induced false positives, removed).
- Residual: live 401 probes pending next korenet-api deploy; MtlsUniversalController still a fabrication stub needing real mTLS or deletion (owner-flagged in code); OmegaVisibility vs Visibility are duplicate controllers on identical route (owner decision); method-level [AllowAnonymous] backlog ratcheted at 475 on financial controllers.

**Impact.** An unauthenticated caller reaching a bank-connector or ledger-deposit surface is an uncontrolled financial execution path. The same shape already produced a chained anonymous-auth -> anonymous-payment defect on the Investec controller.

**Remediation risk.** Blanket authorization changes can break out-of-repo consumers. Requires per-controller posture decision, not a mechanical sweep.

**Done when.**

- Automated test asserting zero class-level [AllowAnonymous] outside an explicit reviewed allow-list
- Per-controller posture record (public-by-design vs must-authenticate) committed to the repo
- Live probe of each formerly anonymous route returning 401 without credentials

### G-P1-013 — Three services have zero implementation behind live public hostnames

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F37 DEBT, F55 LEDGER SYNCHRONIZATION, F83 CIVILIZATION SERVICES |
| Brownfield mode | DEPRECATE |
| Wave | 3 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** acquisition-bond, balkc-ledger and carbon-credits have zero source files. Only Helm charts, bicep and stub Dockerfiles exist. Three further placeholders (network-token-service, celestial-quantum-orchestrator, bank-onboarding) DO have real implementations already served inside korenet-api and Common.Fabric.

**Evidence.**

- charts/balkc-ledger/Dockerfile (verified present 2026-09-05)
- Common.Fabric/Services/CelestialQuantumOrchestrator.cs (verified present 2026-09-05)
- Recorded finding: six-placeholder-services-CORRECTED
- 2025-12-03 live re-verification (akskoreneet): all three hostnames serve HTTP 200 with the identical ~9,808-path 'KoreNet API' swagger — the dedicated images are repackaged KoreNet.API.dll monolith builds (ps confirms dotnet KoreNet.API.dll; no BalkcLedger/CarbonCredits/AcquisitionBond dll exists). acquisition-bond.korenet.cloud additionally hangs on POST /api/v1/AcquisitionBond/create — stale backend. Duplicate ingresses and korenet-akskoreneet-* split-brain deployments confirmed in korenet ns (same topology as G-P1-012). acquisition-bond capability IS real inside the monolith (AcquisitionBondController.cs, ~20 endpoints) — the umbrella chart already targets the korenet-api image; only the default-ns 77.7.66 deployment is stale.
- CI hazard: ci.yml matrix-builds balkc-ledger/carbon-credits (and sibling stub charts) from source-less charts/ contexts whose fail-closed Dockerfiles cannot succeed.
- 2026-12-07 remediation: phantom public hostnames decommissioned at every layer. Live: deleted default/acquisition-bond{,-grpc} ingresses (standalone helm release acquisition-bond, rev 2) and korenet/korenet-akskoreneet-{balkc-ledger,carbon-credits,bullion-backed-carbon} ingresses (ArgoCD umbrella). Helm: all 7 standalone releases (default+korenet ns) upgraded --reuse-values with ingress.enabled=false so stored values cannot re-arm them. GitOps: values-adopt.yaml sets ingress.enabled=false for carbon-credits and bullion-backed-carbon; branch values.yaml already carries balkc-ledger.enabled=false and acquisition-bond ingress+grpcIngress disabled. bullion-backed-carbon added — same zero-implementation facade pattern (umbrella subchart ran korenet-api image under a product hostname). Post-fix probe: acquisition-bond.korenet.cloud -> 404; umbrella-host probes pending ArgoCD sync of the merged values. Internal workloads left running (ClusterIP only, no public surface). Evidence: docs/omega-gap-matrix/evidence/G-P1-013-ingress-*-backup-20261207.yaml

**Impact.** Three need a decommission-or-route decision, not a build. Three need requirements that do not exist. acquisition-bond specifies a USD 450m automated payout — never agent-implementable without policy terms and legal sign-off. Every hostname currently fronts the entire monolith unscoped — a misleading 200 on routes that do not exist for that service.

**Remediation risk.** Building standalone duplicates of logic already live in korenet-api would recreate split-brain.

**Done when.**

- Each hostname either decommissioned, routed to the owning service, or backed by a real implementation
- No new duplicate of an existing core service

### G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | MIGRATE |
| Wave | 4 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | VERY_HIGH |
| Closable by | HUMAN |

**Claim.** Namespace korenet holds 216 deployed Helm releases: one real umbrella plus 215 standalone. 103 verified strays run stub images while a healthy korenet-akskoreneet sibling exists. 102 of the 103 stray Services are live nginx ingress backends, so uninstalling them takes roughly 100 routes to 503. Push-triggered catalogue workflows that re-sprayed them have been gated to manual dispatch.

**Evidence.**

- Recorded finding: stub-image-7.7.7-crashloopers, STRAY UNINSTALL ANALYSIS 2026-07-16
- .github/workflows/ — 171 workflow files (measured 2026-09-05)
- _stray_cleanup_owner_approval.ps1 (repo root scratch)

**Impact.** Two conflicting deploy paths manage the same services. Chart fixes merged to main do not take effect because the ArgoCD targetRevision is a pinned commit, not a branch.

**Remediation risk.** Blind bulk uninstall is a ~100-route outage. Repointing to siblings is also unsafe: sibling Services frequently have zero endpoints due to selector/readiness mismatches.

**Done when.**

- One owner per hostname; zero duplicate ingress claims
- Every Service has endpoints matching a Ready Deployment
- ArgoCD targetRevision advances by a reviewed, owner-gated release process

### G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F02 KORENET, F76 OBSERVABILITY, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Multiple ingresses claim the same host; nginx awards it to the oldest. ledger-truth.korenet.cloud resolves to a stub while the ArgoCD-managed ingress reports Synced and is inert. Separately, a wildcard *.korenet.cloud ingress answers undefined hosts with korenet-api's health document, so any undefined hostname looks healthy.

**Evidence.**

- Recorded finding: ledger-truth-topology-and-traps (verified in the nginx controller config, 2026-09-03)
- Recorded finding: ingress-winner-audit-and-stranded-namespace-2026-09-05
- 2026-12-05 cluster remediation: Scripts/audit_ingress_host_ownership.py (path-level, nginx.conf-verified) found 202 host+path collisions / 183 contested backends across 829 ingresses. Deleted 128 fully-shadowed ingresses (zero nginx.conf locations owned — verified identical routing config before/after) and surgically removed 8 shadowed rules from 2 multi-host ingresses (korenet-akskoreneet-controlcenter, korenet-akskoreneet-accounts-orchestrator). Backups: docs/omega-gap-matrix/evidence/G-P1-006-ingress-deleted-backup-20261205.yaml + G-P1-006-ingress-modified-backup-20261205.yaml; audits: G-P1-006-ingress-ownership-*.json/md.
- 2026-12-05 GitOps reversion finding: ~20 deleted ingresses were recreated by ArgoCD apps korenet-akskoreneet and kip-platform (OutOfSync/Degraded, auto-heal). Live kubectl deletions are NOT durable — desired state in GitOps sources still carries the duplicate claims. Non-GitOps deletions (104 ingresses incl. korenet-cloud-wildcard) stayed deleted; wildcard *.korenet.cloud false-health surface is gone. Steady-state contested count after recreation: 65 path collisions. See docs/omega-gap-matrix/evidence/G-P1-006-gitops-reversion-20261205.md for the contested cluster breakdown (api.korenet.cloud three-way route-split vs umbrella monolith; umbrella-vs-standalone duplicates on ~13 hosts; intra-umbrella accounts/quest).
- 2026-12-05 chart audit: Infrastructure/helm/korenet-umbrella is internally clean — 0 duplicate hosts across 388 subchart values.yaml + templates. All remaining contested claims are umbrella-vs-external-source conflicts; durable fix requires canonical-owner decision per cluster then manifest/chart edits on the ArgoCD-tracked branch (main).
- 2026-12-05 CI gate: audit_ingress_host_ownership.py --fail-on-contested wired into cluster-drift-check.yml (scheduled + dispatch) — uniqueness regressions now fail CI.
- 2026-12-06 durable remediation COMPLETE: contested claims fixed at GitOps source and deployed via ArgoCD app korenet-akskoreneet (ApplicationSet korenet-umbrella-multicluster targetRevision -> main 86fbb6a8341). Merged: #8996 api.korenet.cloud consolidated into charts/korenet-api edgeFanout (156 paths, one default-ns ingress preserving every live-winning backend; 18 route-split ingresses + korenet-ns standalone copies deleted live); #8962 chart-level dedupe of 9 subcharts; #9003 values-adopt globalmesh ingress re-enable fix; #9008 final 4 host dedupe (korecard/korecard-grpc/cardportal/eternal-gateway — standalone winners kept); #9009 toggle-management committed conflict-marker fix that was wedging all syncs. Live audit post-sync: hosts=810 ingresses=698 pathCollisions=0 contested=0 — --fail-on-contested now exits 0. Readiness tooling done-when landed same day: golive_readiness_check.py --verify-ingress refuses UNOWNED_HOST/INGRESS_UNVERIFIED scores (PR #9020); all 26 registry hosts verified ingress-owned live. G-P1-006 CLOSED.

**Impact.** Chart-level ingress changes silently do nothing, and health probes against undefined hosts return false greens.

**Remediation risk.** Deleting the older claimant can yield 503 when the sibling Service has no endpoints.

**Done when.**

- Host ownership uniqueness enforced by an admission check or CI validation
- Readiness tooling refuses to score a host that has no defining ingress

### G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F89 DEVELOPER PLATFORM, F02 KORENET |
| Brownfield mode | EXTEND |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | VERY_HIGH |
| Closable by | ENGINEERING |

**Claim.** Measured across 730 discovered components: 205 have any test evidence, 588 are deployable, 425 are referenced in a CI workflow and 94 carry a README.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json (generated 2026-09-05)
- 171 workflow files under .github/workflows

**Impact.** Roughly 72 percent of components have no test evidence, and 163 deployable components are not referenced by any CI workflow, so they can drift from their built artifact undetected.

**Remediation risk.** Coverage targets applied uniformly waste effort; prioritise money-path and authorization components.

**Done when.**

- Every component on a money or authorization path has tests and a CI reference
- Coverage gate enforced for that subset, not globally

### G-P1-012 — Duplicate component identities across the tree (8 name-collision groups)

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | MIGRATE |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Re-baselined 2026-12-03: discover.py now excludes directories whose only source files are tests (charts/*/tests/test_*_smoke.py packaging evidence was minting 11 false collisions); duplicateGroups back to the true 8 groups / 16 dirs. Per-pair evidence gathered: 5 pairs are name-collision-only strays (src/core smartContracts .sol+ufg-engine.ts vs live core/; src/infrastructure 3 TS fragments vs Infrastructure/; src/services partially CI-live src/services/workflow; KoreNet.Config pair both real in sln — assembly names already disambiguated; KoreNet.Data pair — deployed korenet-data service vs EF Core model, owner decision). 3 pairs are complementary-or-competing implementations needing owner calls: services/admin-portal (auth gateway) vs AdminPortal (nginx UI) — complementary tiers; services/african-ai-engine (live FastAPI) vs AfricanAI.Engine (.NET, zero refs — shadow, rename candidate); OmniView/ vs services/omniview — TWO parallel live implementations, genuinely ambiguous. src/KoreNet.Persistence.Postgres pair self-resolved (zero tracked files).

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — duplicateGroups=8 after the test-only-source fix (discover.py: sourceFiles > testFiles required for identity competition)
- Per-pair reference/deploy evidence compiled 2026-12-03 (csproj refs, sln membership, ci.yml, helm, k8s manifests, git log recency)
- charts/* dirs confirmed packaging-only (Dockerfiles build the canonical root modules) — 11 false collisions eliminated by the discovery fix, no content touched

**Impact.** Ambiguous ownership. A fix applied to one copy silently leaves the other in place, which is the same mechanism that produced the split-brain deployment topology.

**Remediation risk.** Never duplicate KoreID, Sentinel, KoreChain, KoreVault or KoreRouter to work around an incomplete implementation; extend the existing one. Removing a shadow copy deletes tracked content, so confirm the reference counts per pair before acting rather than trusting the direction here.

**Done when.**

- Each canonical component name resolves to exactly one owning directory

### G-P2-002 — Six components carry a build manifest with no source (was 52; the rest was packaging)

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F02 KORENET |
| Brownfield mode | DEPRECATE |
| Wave | 3 |
| Blocked by | nothing |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** The recorded 52 re-measured at 63, and the population was almost entirely mis-classified. Discovery marked any directory with zero source files UNKNOWN, so 53 chart directories under charts/ - which between them hold 45 extensionless files, 20 .yaml and 2 .tpl and no code at all - were being reported as components that could not be assessed. A chart has no source because packaging is what it is. Classifying packaging as PACKAGING rather than UNKNOWN leaves 12 packaging directories in the current scan and exactly six genuinely unassessable components (status UNKNOWN): the original three .csproj-without-source entries (KoreNet.API.BatchMigration.Tests, KoreNet.API.ComplianceDigest.Tests, src/Kore.Shared) plus Fabric.Host (lone csproj + packages.lock.json, no source), apps/benjii-mobile (package.json/Capacitor scaffold with zero source files) and Tools/mcp-payroll-server - the last is unassessable only because its implementation is .mjs, an extension discover.SOURCE_EXT does not scan, so it is a scanner coverage gap rather than an empty component. The first two test projects declare IsTestProject with xunit and Microsoft.NET.Test.Sdk and contain zero test files; neither is in KoreNet.Solution.sln and neither is referenced by any workflow, script or project, so nothing runs them. src/Kore.Shared is a lone project file under the src/ shadow tree covered by G-P1-012.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — live scan status counts: PACKAGING 12, UNKNOWN 6 (apps/benjii-mobile, Fabric.Host, KoreNet.API.BatchMigration.Tests, KoreNet.API.ComplianceDigest.Tests, src/Kore.Shared, Tools/mcp-payroll-server)
- Scripts/omega_gap_matrix/discover.py — packaging is classified on helm/k8s/dockerfile evidence or a charts/ path rather than being folded into UNKNOWN
- Scripts/omega_gap_matrix/generate.py — PACKAGING is excluded from the family maturity denominator, so a family is neither rewarded nor penalised for how many charts it owns

**Impact.** The stated impact - the population most likely to hide another stub-image factory - could not have been true: none of the 63 contained any code. The mis-classification also fed the family maturity score, where UNKNOWN carries a penalty, so every family owning charts was scored down for owning packaging.

**Remediation risk.** None for the packaging reclassification. Deleting the two empty test projects is safe only because nothing references them; confirm that still holds at the time of removal rather than relying on this measurement.

**Done when.**

- Packaging reported as packaging rather than as an unassessable component
- A test project that declares IsTestProject contains at least one test, or is removed
- Each remaining UNKNOWN resolved to a real component, a config artifact, or removed

### G-P2-003 — Only 94 of 730 components carry a README

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F89 DEVELOPER PLATFORM, F02 KORENET |
| Brownfield mode | EXTEND |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Documentation evidence exists for 13 percent of discovered components.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json (generated 2026-09-05)

**Impact.** FOUNDATION tier requires basic documentation. Most components do not meet it.

**Remediation risk.** Generated placeholder READMEs are worse than none; they create a false documentation signal.

**Done when.**

- Every component on a money or authorization path documents purpose, owner and contract

### G-P2-005 — Common.Fabric sources are not valid UTF-8, and several files carry corrupted line endings

| | |
|---|---|
| Severity | **P2** |
| State | CLOSED |
| Families | F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** ReconciliationService.cs contains a bare 0xA6 byte; several files have box characters in log banners. A UTF-8 round-trip silently replaces these with U+FFFD and persists the loss — it corrupted seven files on a first attempt. Some files carry \r\r\n line endings.

**Evidence.**

- Recorded finding: genesis-chain-truthfulness-audit, 'CRITICAL: Common.Fabric sources'
- commit c220be1ba6: 42 non-UTF-8 text files byte-exact Latin-1->UTF-8, 177 files \r\r\n-normalized to committed convention; all verified UTF-8 decodable, content unchanged (symmetric diffs). Common.Fabric confirmed already clean — original claim was stale.
- commit 7dd61b1ca6: residual 184 files whose committed blobs contained ONLY \r\r\n endings normalized to LF under the repository .gitattributes canonical '* text=auto eol=lf'; 5,757 corrupted endings removed. Verification: all files UTF-8 decodable, no CR remnants, and CR-insensitive content exactly matched the prior committed blobs.

**Impact.** Any bulk transform over these files risks silent data loss in production financial code.

**Remediation risk.** The remediation itself is the risk; use a byte-exact Latin-1 round-trip with a per-file assertion.

**Done when.**

- Zero non-UTF-8 bytes in tracked C# sources
- Line endings normalised to the repository .gitattributes LF convention

### G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F21 KRPT, F100 PROGRAMME GOVERNANCE, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 14 OMEGA FINAL |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** charts/sentinel-krpt-api/values.yaml declared a configMaps block mounting sentinel-config at /app/config/sentinel. No template in the entire Helm tree reads .Values.configMaps, so the block was inert — while the deployment template actually mounts at /config/sentinel and the chart sets SENTINEL_CONFIG_PATH=/config/sentinel. A reader checking values.yaml would conclude the mount path and the env var disagreed, which is exactly the incorrect diagnosis recorded against G-P0-020. The live korenet-namespace deployment was separately recorded as carrying SENTINEL_CONFIG_PATH=/app/config/sentinel — byte-identical to the dead block — so this block is the probable origin of the live drift, not merely of the misreading. Removed 2026-09-13 after confirming zero consumers repo-wide and that helm template output is byte-identical.

**Evidence.**

- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — block removed
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — mounts are hardcoded to /config/krpt and /config/sentinel and never consult .Values.configMaps
- Repo-wide search for .Values.configMaps across Infrastructure/helm returned zero matches

**Impact.** Inert configuration that contradicts real behaviour is worse than no configuration: it reads as authoritative. This single block is the most likely origin of a P0 whose stated root cause was false, and acting on that diagnosis would have consumed engineering time finding nothing wrong. Isolated to this one chart of the fourteen sentinel charts checked.

**Remediation risk.** None. The block had no consumer, so removal cannot change rendered output. Verified by searching every template and helper in the Helm tree before deleting.

**Done when.**

- No values key declares a mount path that the template does not honour
- helm template output for the chart is byte-identical before and after the removal

### G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts

| | |
|---|---|
| Severity | **P3** |
| State | OPEN |
| Families | F89 DEVELOPER PLATFORM, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | MIGRATE |
| Wave | 6 |
| Blocked by | G-P0-017 |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** The repository root contains many hundreds of execute_*, generate_* and retrieve_* scripts plus PDF, JSON and TXT artifacts interleaved with first-party source. 1,272 top-level directories exist, most of which are dated artifact folders.

**Evidence.**

- Measured 2026-09-05: 1,272 top-level directories; discovery skipped dated artifact folders

**Impact.** Signal-to-noise makes review, search and onboarding materially harder, and makes it easy for a fabrication script to hide in plain sight.

**Remediation risk.** Artifacts are audit evidence; archive rather than delete.

**Done when.**

- Root contains only first-party source, configuration and documentation
