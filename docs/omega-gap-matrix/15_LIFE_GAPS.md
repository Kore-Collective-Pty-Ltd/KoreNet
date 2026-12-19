# 15 — L.I.F.E. GAPS

L.I.F.E. core, B.R.Y.A.N., L.A.U.R.A. and the civilization service layers

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Layer inventory

| Layer | Owning component | Assessment |
|---|---|---|
| L.I.F.E. CORE | `LIFE.Orchestrator/` | Present. Reported restart counts looked alarming but every restart occurred in the pods' first day roughly 45 days ago, with `lastState = Completed exit 0` — restart counters never reset, so this is not an active crash loop. |
| B.R.Y.A.N. | `BRYAN.Module/` | Present. |
| L.A.U.R.A. | `LAURA.Module/`, `ALIE.Module/` | Present. |
| IDENTITY | `KoreID.Module/`, `koreid-portal/` | Present and materially implemented: KoreID format, LICK sealing, three-tier fail-closed verification, passport for cross-entity access. |
| GOVERNANCE | `KoreNet.Governance/` | Present; see `27_GOVERNANCE_GAPS.md`. |
| FINANCE | see `17_FINANCIAL_SYSTEM_GAPS.md` | The weakest layer by a wide margin. |
| MEDICAL | `Healthcare.Module/` | One component, 75 source-file mentions. Thin. |
| EDUCATION | `Education.Module/` | Two components, 79 mentions. Thin. |
| UBI | `UBI.Module/` | One component, 74 mentions. Thin. |
| CIVILIZATION SERVICES | `KoreOne.Module/`, `KoreNow.Module/`, `KoreMesh.Module/`, `GlobalMesh.Module/` | Present. |
| TELECOM / KORENET | `KoreNet.*` | Present; see `16_KORENET_GAPS.md`. |
| SECURITY | see `23_SECURITY_GAPS.md` | Multiple P0s. |
| AI | see `26_AI_GAPS.md` | Governance gap is P0. |
| LEGAL | `KoreDiplomat.Module/`, `UCC.Module/` | Present. |
| DIPLOMATIC | `KoreDiplomat.Module/` | Two components, 58 mentions. Thin. |
| PASSPORT | `KorePassport.Module/` | Present; integrated with KoreID cross-entity verification. |
| TREATY | `Treaty.Module/` | One component, 76 mentions. Thin. |
| DEBT | bond modules | Present, but `acquisition-bond` has zero implementation behind a live hostname (G-P1-013). |
| TREASURY | `KoreTreasury.Module/`, `Treasury.Module/` | Present; balances are not evidence (G-P0-008). |

## The dependency that matters

Every civic layer — medical, education, UBI, passport, treaty — ultimately settles value through
the finance layer. **The finance layer cannot currently prove what it holds** (G-P0-006,
G-P0-007, G-P0-008). Building out the civic layers on top of a ledger that cannot be reconciled
would propagate the same unverifiable state into citizen-facing services.

The correct sequencing is therefore counter-intuitive: L.I.F.E. maturity is gated on Wave 2, not
on building more L.I.F.E. components.

## Honest scope note

MEDICAL, EDUCATION, UBI, DIPLOMATIC and TREATY each have a single owning component and fewer
than 80 source-file mentions. That is consistent with either an early-stage capability or a
placeholder. This assessment cannot distinguish between the two from repository evidence alone,
and does not guess. Each needs an owner statement of intended scope before it can be scored
meaningfully.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P1-013 — Three services have zero implementation behind live public hostnames | **P1** | CLOSED | 3 | DEPRECATE | HUMAN |

## Detail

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
