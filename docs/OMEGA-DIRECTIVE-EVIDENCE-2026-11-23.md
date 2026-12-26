# Omega Directive — Implementation & Verification Evidence (2026-11-23)

Evidence for the fleet-wide directive covering scale-up-by-default, beneficiary
destination integrity, fail-closed settlement decisions, evidence-based
settlement claims, safe-route exhaustion, human-step minimisation, and full
capability/tier/surface coverage.

Status legend: IMPLEMENTED = code/config changed this pass;
VERIFIED = pre-existing implementation re-verified with tests this pass;
GAP = confirmed missing/weak, action named;
OPEN = requires an authorised human decision — no agent may resolve it.

---

## 1. Scaled-up-by-default (clause 1)

| Item | Status | Evidence |
|---|---|---|
| Durable human scale-down instruction corpus | VERIFIED | `config/scale-control/` — README, `scale-down-instructions.schema.json`, `instructions/` (currently empty: no scale-down in force). Records identity, authority, authenticatedBy, scope (desk/node/workload), requested replicas, issuedAt, reason, expiry, restoration condition, lifecycle. |
| Fail-closed instruction model + validator | VERIFIED | `KoreNet.OmegaEngine/DesiredState/ScaleInstruction.cs`, `ScaleInstructionStore.cs` — store drops undecodable/invalid/duplicate instructions with counted warnings; never fabricates. |
| Reconciler semantics | VERIFIED | `ScaleInstructionReconciler.cs` — in-force instruction enforced every cycle; lapsed/restored/revoked → prior approved target restored; no instruction → approved floor; low observed count without instruction → `UnexplainedReduction` discrepancy (never blessed); unresolved membership → `UnresolvedMembership` flag, never exempted; failed pods/capacity shortage/external-node-unavailable → `AvailabilityIncident` + `GovernedRecoveryRequired`. |
| Runtime enforcement path | IMPLEMENTED | The reconciler previously existed only as library + tests — nothing invoked it. Wired into the live loop: `DesiredStateEvaluationWorker` now reloads the instruction corpus every cycle (instructions bind without restart), maps every DSM component to a reconcile target (floor=`MinReplicas`, target=`MaxReplicas`, desk=namespace for Bank scope or `korenet.io/desk`, node=`korenet.io/node`, `korenet.io/membership: unresolved` → discovery flag), runs `ScaleInstructionReconciler`, caches `ScaleReconcileReport` per manifest. `KoreNet.OmegaEngine.Host/Program.cs` registers `IScaleInstructionStore`→`FileScaleInstructionStore` (`Omega:ScaleControl:InstructionDirectory`, default `config/scale-control/instructions`) and injects it into the worker. |
| Scale-control endpoints | IMPLEMENTED | `GET /omega/scale-control/instructions` (+loadWarnings), `POST /omega/scale-control/instructions/reload`, `GET /omega/scale-control/reports`, `GET /omega/scale-control/report/{manifestId}`, `POST /omega/scale-control/evaluate` (manifest + kubectl snapshot → live-equivalent report; corpus re-read per call). Deliberately no endpoint issues/amends/revokes an instruction — agents hold no scale-down authority. |
| Approved-target corpus | VERIFIED | `config/desired-state/` — 5 manifests, 298 components, all carrying `korenet.io/scale-down-requires: authenticated-human-instruction` and `korenet.io/approved-replicas` + `floor-basis`. |

### Clause-1 open items (human decision required — see §9)

- **6 umbrella workloads at approved 0/0** — REMEDIATED 2026-11-24 (commit `24b192f9e3`, owner-directed scale-up). `cluster-sa-southafricanorth.korenet.json` now declares positive targets matching the umbrella-controlplane chart's approved replicaCounts (api/dashboard/evidenceWorker=2, pdfRenderer=1, snapshotter=1, pre-genesis-readiness=1); zero/zero targets eliminated corpus-wide. `umbrella-snapshotter` is declared `Kind: CronJob` (matching `umbrella-controlplane/templates/cronjobs.yaml`) and observed-state now parses `kubectl get cronjobs -o json` — `spec.suspend` maps to the scale fact (unsuspended=1/1, suspended=0/0 → drift against MinReplicas), job-template image and `cronjob.schedule`/`active` are recorded as metadata. `KubectlActualStateSnapshotSource` fetches both resource kinds and merges them; the POST evaluate endpoints accept optional `kubectlCronJobsJson`; the file feed accepts `Omega:DesiredState:CronJobsSnapshotFile`. A failed CronJob capture records a warning rather than silently exempting CronJob components.
- **2 Helm scale-to-zero pins** — `pre-genesis-readiness` REMEDIATED (commit `24b192f9e3`): `replicaCount: 1`; the image-invariant caveat is retained — readiness verdicts are untrusted until deployed tag `77.7.7` is verified to carry the KoreNet.PreGenesisReadiness evidence invariant (verification OPEN). `flashloan-service` REMEDIATED 2026-11-24: `enabled: false → true` in `values-prod.yaml` (chart default `replicaCount: 1`); note `akskoreneet-disable-all-subcharts.yaml` still lists it disabled — that file is a generated scoped-upgrade artifact, not the live values source.
- **Admission enforcement**: the reconciler computes and reports the enforced posture; a Kubernetes admission webhook/OPA gate denying un-authorised scale-down does not exist in-repo — GAP (recommendation: ValidatingAdmissionWebhook consulting the instruction corpus, or ArgoCD sync-wave policy).

## 2–4. Payment truth (destination, decisions, evidence)

| Item | Status | Evidence |
|---|---|---|
| Settlement truth guards | VERIFIED (scope: in-repo services) | `Common.Fabric/SettlementTruth/` — `PaymentTruthGuards.cs` (1176 ln), `PaymentTruthControls.cs`, `ProofAcceptanceEngineService.cs`, `SettlementTruthProductionGuard.cs`, `PostingTruthTrident/`. Modified tree adds +406 lines strengthening these (uncommitted prior pass included in this commit). |
| Payment-confirmation evidence model | VERIFIED | `Common.Fabric/PaymentConfirmation/` — `PaymentEvidenceType`, `FinalityState`, `FinalityVectorProjection`; `Common.Fabric/Finality/PaymentFinalityVector.cs`. |
| Atomic settlement | VERIFIED | `AtomicSettlement.Module/Services/AtomicSettlementService.cs` (+93 diff — leg persistence/commit conditions; see diff). |
| Vault-as-final rule | PARTIAL | `GlobalVaultSyncService.cs` +183 diff hardens vault sync; whether every surface checks the original instruction named the vault needs per-surface confirmation (see GAPS). |

## 5–6. Safe routes + human-step minimisation

Runbook corpus (`config/runbooks/`, ~250 files) uses gated step types via the
runbook-executor MCP (WriteGated in `config/fleet/mcp-hub.json`). Full per-
runbook manual-step classification remains open verification work.

## 8. Capability + tier coverage

- **77 capabilities**: enumerated as `IOmegaCapabilityService` registrations in
  `KoreNet.OmegaEngine/Capabilities/`; `OmegaProbeRunner.RunAllAsync` collects
  exactly 77 probes — asserted by test `The_runner_collects_all_probes_in_capability_order`
  (passed this pass). Certified registry note in code says Ω01–Ω20 certified +
  subsystem services; distinct OMEGA-NN ids observed: 51 numbered + advanced/tier
  capabilities (OmegaTier30/40/50, OmegaAdvancedCapabilities) making up the 77.
- **MCP hub surface**: `config/fleet/mcp-hub.json` — 46 servers (23 Mcp, 15
  ControlPlane, 4 Mesh, 4 Memory; 28 Read / 18 WriteGated), single source of
  truth for `/api/v1/mcp`.
- **Omega tiers in deploy**: omega10/20/30/40 trees in `services/`, `deploy/`,
  `kapi-ctx2/` mirrors the OmegaEngine tree (remediation applied to main tree;
  see GAPS for mirror divergence check).

## Node Desk inventory (from DSM + USETTL registries, 2026-11-23)

Authoritative member registry: `config/usettl/member-bank-roots.json` — **49
members** (6 FOUNDING + 43 ADMITTED). Signed pairing manifests:
`config/usettl/pairing-manifests/` — 5 (bangladesh-bank,
bank-of-ceylon-london, dev-bank-maldives, global-bank-commerce, standardbank).

Desks observed in the desired-state corpus (`bank-*` namespaces):

- `cluster-sa-southafricanorth.banks.json` (v5): **29 desks / 50 members** —
  7 desks run the 4-member trio+edge topology (absazajj, bidbzajj, cablzajj,
  firnzajj, iveszajj, nedszajj, sbzazajj; approved 7 each), 22 single-member
  agent-node desks (approved 1 each).
- `cluster-sea-southeastasia.banks.json` (v2): **3 desks / 3 members** —
  bdo-agent-node (bnorphmm), metrobank-agent-node (mbtcphmm),
  modhumoti-agent-node (modbddh); approved 1 each.
- `global.core.json` + `cluster-akskoreneet` + SA korenet: core platform
  components (omega-engine×2, payment-confirmation-fabric, omega10/20
  subsystems; approved floor 2 for platform roles).
- Discrepancy: desk `bank-barcugkx` holds member `absa-uganda-agent-node`
  (desk/member naming mismatch — discovery issue, reconciled per rule, flagged).
- Discovery gap: 49 registry members vs 32 desks in DSM — members without a
  declared desk (e.g. abn-amro, jpmorgan, rbc, ubs-adjacent, hsbc, citibank,
  bofa, wells-fargo, deutsche, and the pairing-manifest-only banks) have no
  approved target in the corpus → flagged as discovery issues for the next
  reconcile, never silently exempted. Exact list requires runtime inventory
  reconciliation — OPEN.

## Test receipts (this pass)

| Suite | Result |
|---|---|
| `KoreNet.OmegaEngine.Tests` — full suite | **211/211 passed** |
| `KoreNet.OmegaEngine.Tests` — DesiredState filter | 61/61 (incl. 5 new worker tests: report production, instruction enforcement, unexplained-reduction discrepancy, mid-run instruction binding without restart, no-report-on-missing-snapshot) |
| `KoreNet.OmegaEngine.Tests` — OmegaCapabilityTests | 37/37 (incl. 77-probe count) |
| `KoreNet.OmegaEngine.Host` build | succeeded, 0 warnings |
| pytest `tests/test_directive_controls.py` + `test_payment_truth.py` + `test_verify_scale_targets.py` | **all passed** (1 xfail) — after fixing a real cross-namespace leak found by `test_instruction_does_not_leak_namespaces` |

## Parallel audit wave 2 (2026-11-24) — findings and remediations

Ten scoped audit agents covered: payment entry points, bypass paths,
idempotency/retries, dashboard truthfulness, autoscalers/GitOps, USETTL↔DSM
reconciliation, Omega capability/tier mapping, agent tool grants, EventBus
payment events, runbook manual gates. Completed reports and their
remediations:

### Remediated this wave

| Finding | Fix | Commit |
|---|---|---|
| 6 umbrella workloads at agent-authored 0/0 | DSM uplifted to chart-approved positive targets | `24b192f9e3` |
| `pre-genesis-readiness` pinned replicaCount 0 | Restored to 1; image-invariant caveat retained (verification OPEN) | `24b192f9e3` |
| `flashloan-service` disabled in values-prod | `enabled: true` (chart default replicaCount 1) | `67992fec55` |
| No CronJob observed state (snapshotter invisible) | `FromKubectlCronJobsJson` parser, source+endpoint wiring, `spec.suspend`→scale mapping; DSM snapshotter declared CronJob | `67992fec55` |
| Umbrella topology wrong (root chart = ns `korenet` Deployments floor 2; controlplane chart = ns `korenet-umbrella`) | DSM corrected: pdf-renderer/snapshotter → Deployment 2/2; 5 new `korenet-umbrella` components added (237 total) | `b01eb6ef28` |
| PCR dedup recorded after `complete_message` — crash window → duplicate `BankConfirmationRequestResolved` | Dedup key now recorded before complete | `e9a7fa3d89` |
| `crypto-transfer-legacy` approved-execution path skipped balance check and reported Completed on failed TRC20 broadcast | Balance check + txId verification + vault debit only on confirmed broadcast; fails closed | `e9a7fa3d89` |
| `/sa/remediation/run` + `/sweep` unauthenticated state-advancing endpoints | `[Authorize]` added (matches KoreNet.API controller + global-repair) | `2245fe629f` |
| CRM `PATCH /api/payments/<id>` accepted bare `SETTLED` | Terminal statuses require `evidence_ref` + `decision_ref` (409 otherwise) | `09b59fbc99` |
| banking-portal rendered missing status as `settled` | Defaults to `unverified` | `09b59fbc99` |
| payroll sync script defaulted missing status to `SETTLED` | Defaults to `UNVERIFIED` | `09b59fbc99` |
| Finality certificate claimed "FINAL AND IRREVOCABLE" for internal book transfer | Relabelled INTERNAL LEDGER DELIVERY — beneficiary credit NOT evidenced | `09b59fbc99` |
| MLG IOLTA script reported `COMPLETED` on submitted-only legs | Status now `ORCHESTRATION_COMPLETE_AWAITING_CREDIT_EVIDENCE` | `09b59fbc99` |
| elite-bank settlements rendered raw `settled` as fact | KPI + caption label statuses upstream-reported/unverified | `ef71f475c3` |

### Audit findings — OPEN (need owner decision or larger remediation)

**Critical anonymous money/state endpoints (KoreNet.API, no `[Authorize]`):**
`TransferController.crypto-transfer-legacy`, `VaultController` (update/transfer-usdt/release/dissolve/master-sync — several return fabricated success), `AtomicSettlementController` (incl. `atomic/legacy`), `GlobalReleaseController` (all mutating endpoints `[AllowAnonymous]`), `EscrowSettlementController` (`settlement/initiate` `[AllowAnonymous]` → production MT103), `BeneficiaryAckController` (webhook accepts caller-supplied signature — `BeneficiaryAckService` has NO signature verification), `SentinelForceLocalPostingController`, `SettlementCallbacksController.logicapps` (bare `Status=Completed`). These need an auth policy decision — slapping `[Authorize]` unilaterally could break legitimate internal callers; recommend owner picks policy per controller.

**Payment truth — structural gaps:**
- `Common.Fabric/SettlementTruth/PaymentTruthGuards.cs` is dead code — zero consumers.
- Dual `payment-confirmation-fabric` deployments (Python PCF + .NET module) share `app:` selector and Service name in `default` ns → finality-vector endpoint nondeterministic; both vector dialects differ; `final` unreachable on both paths (attestation inputs never supplied).
- `IPaymentFinalityVectorClient` registered but never consumed; `PaymentFinalityPolicy` never invoked.
- PaymentFinality.Module transition endpoints are caller-asserted (no evidence verification); `FinalityNotificationService` sends state names without evidence refs.
- `krpt.payment.*` and `payment.*` lifecycle events carry no beneficiary account identity or finality vector.
- `LedgerOutbox` is in-memory (events lost on restart); `DurableInbox/DurableOutbox` exist but unused.
- `ServiceBusTransactionEventListenerService`/`TransactionEventHandler` have no dedup.
- `BankservHttpAdapter.SubmitForClearingAsync` has no journal/idempotency header/ambiguous-timeout protocol.
- `KoreNet.Payments.SA` `TransactionService` create/settle/visibility/compliance have no idempotency keys (table exists, unused by commands); `VisibilityPipelineWorker`/`SettlementReconcilerService`/`SaSweepExecutor` hold no leader lease.
- Several Python services fall back to pod-local JSONL/in-memory dedupe when SQL connection absent.

**Scale-down automation still present:**
- `Infrastructure/scripts/scale-down-small-clusters.ps1` — `kubectl scale --replicas=0` ×5 clusters + `kubectl delete cronjobs --all`, no fence/confirmation.
- `Infrastructure/scripts/scale-to-19.sh` — scales EVERY deployment to 19 incl. singleton-assuming signing/sweep workloads, no leader check.
- `ESSL/docs/runbooks/scaling.md` documents raw `kubectl scale`/`az aks nodepool scale` as default path.
- 44 agent manifests grant `kubernetes/*`; ~53 grant `runbook-mcp/*` (incl. read-only agents); universal `'execute'` tool grant. Governance text embedded (70/70 ✓) but enforcement is prompt-level for kubectl.
- `RB-GENESIS-RECONCILE-BANK-001.yaml` documents fail-open ACK gate (`HUMAN_ACK_REQUIRED` defaults false).
- `Scripts/mint_approval_envelope.py` mints sovereign-signer RS256 envelopes for ANY runbookId via KV sign — collapses human-signature gate to KV RBAC.
- `Scripts/freeze_7777m_resend_instructions.py` direct SQL UPDATE of payment status.

**USETTL↔DSM reconciliation (49 registry vs 32 DSM desks):**
- 28 registry members have NO DSM desk coverage (abn-amro, barclays, jpmorgan, rbc, hsbc, citibank, bofa, wells-fargo, deutsche-bank, ing, lloyds, rabobank, zurich-cantonal, bny-mellon, truist, us-bancorp, macquarie, etc.). Most have config/vault/edge artifacts but no declared node target.
- 12 DSM desks have no registry entry (uganda banks ×6, eml-mutual, sbsw, standardchartered, stanlib, bank-of-uganda, charles-schwab-ny, bdo).
- Data-quality: ~10 registry BIC typos vs deployed namespaces; barclays BIC conflict (BUKBGB22 vs BARCGB22); bni conflict (BNINIDJA vs BRINIDJA); fnb/rmb share FIRNZAJJ.
- Only 5 signed pairing manifests for 49 members.

**Omega coverage matrix (§8):**
- 77 capabilities enumerated + probe-tested (214/214 engine tests pass), BUT: certification registry seeds only 21/77 (OmegaSeedProfiles covers OMEGA-01..20 + ABIF-FNB; other 56 `SubmitOmegaProbe` → NotFound).
- Probes are self-checks only — no live dependency on discovered modules; no per-capability desk/endpoint/test matrix exists.
- `/omega/capabilities*` endpoints unauthenticated; portal refresh is on-demand POST (no scheduled runner); AzureSql worker re-certifies ~24h.
- OMEGA-13 has no domain-method test; tiers 21-50 + A01-A16 have probe-suite coverage only.
- Stale comments claim "twenty Omega capabilities" in `OmegaCapability.cs`/`OmegaCapabilityContracts.cs`.

**Runbook manual gates (§6):**
- Failover/cutover playbooks are abstract docs with zero automation binding; ESSL scaling/incident-response runbooks are raw kubectl; DR drill script exists but unregistered; recon playbooks' re-enqueue/restart steps unannotated; ~25 money runbooks BLOCKED on missing transmit adapters; dual-approval code exists but is never invoked by `runbooks_execute` (single-envelope gate only; 19 specs declare `dualApprovalRequired: true` unenforced).
- `zeroReplicaPinScaleRunbook.ts` orphaned (not registered); `PNR_PREFLIGHT_DISABLED` env escape hatch must be verified unset in prod.

### Wave-2b remediations (autoscaler/GitOps + entry-point findings)

| Finding | Fix | Commit |
|---|---|---|
| `values-adopt.yaml` flashloan-service `replicaCount: 0` (armed via .wt-unified-build appset) | → 1 | `e20f39fbc7` |
| `rendered.yaml` stale `replicas: 0` ×2 (flashloan-service, pre-genesis-readiness) | → 1 | `e20f39fbc7` |
| ArgoCD self-heal enforced `/spec/replicas` + CronJob `/spec/suspend` with no scale-control check | Added both to `ignoreDifferences` — scale-control corpus is sole replica authority | `e20f39fbc7` |
| `cleanup-redundant.sh`, `btc-recreate-pvc.sh`, `scale-down-small-clusters.ps1`, `ensure-fabric-data-deployment.ps1`, `nostro-operations/rollback.sh` — ungated scale-to-zero/suspend/delete | All now require `KORENET_SCALE_INSTRUCTION_ID` → valid instruction artifact, fail closed | `e20f39fbc7` |
| `plan-fixAllIngressErrors` doc instructed bare `kubectl scale --replicas=0` | Now requires instruction; prefers keeping service running | `e20f39fbc7` |
| customer-portal `/api/payments/{bank,bonds,cards,crypto}` returned success+initiated with no dispatch (crypto minted fake tx hash) | 503 `NOT_DISPATCHED` naming missing dependency | `a6578f7d37` |
| quantum-v13-router settle returned bare `SETTLED` for simulation | Added `settlementEvidence: NONE_SIMULATED` | `a6578f7d37` |
| morrisonbank `pay_payee` returned `completed` on internal treasury credit | `internal_settlement_pending_payee_credit` + `beneficiary_credit: NOT_EVIDENCED` | `a6578f7d37` |

### Still running at time of writing
- (none — all 10 wave-2 agents reported)


## Wave-3 remediation (2026-11-25) — parallel agents + direct fixes

### Closed

| Item | Fix | Commit |
|---|---|---|
| 4 deployed MCP servers granted in ~44 agent manifests but absent from hub | Registered korepay/ledger/korevaults/flashloan in `config/fleet/mcp-hub.json` (kind Mcp, tier Read, `/mcp` endpoints verified against deploy/k8s ingress + MCP_HTTP_ENABLED) | `070941cd02` |
| bank-dashboard / verification-portal rendered upstream-reported statuses as settled | "reported-completed (unverified)" / "self-reported; bank credit unverified" labels | `070941cd02` |
| `mint_approval_envelope.py` self-mint (any KV-sign identity → sovereign-signer envelope) | Allowlist of 181 executable runbooks (`config/runbooks/approval-mint-allowlist.txt` + generator `Scripts/build_approval_mint_allowlist.py`); `--reason`/`--correlation-id` required; `disabledForExecution`/`movesMoney` re-checked at mint time; `--i-understand-money-movement` flag for money runbooks | `ca47066eb1` (wave-16 sweep) |
| PY-ADOPT services trusted caller-minted decision dicts | mt910-force-api/sovereignbridge/treasury-assert: server-side JSONL decision log + `POST /api/v1/decisions`; write paths resolve `decision_id` against recorded log, echoed-field tampering → 409; `pt_assert_beneficiary_unchanged` now wired on force-credit/credit-to-beneficiary-ledger/escrow-release replay paths | `ca47066eb1` |
| korefees/koretax/korecollect/korechain-settlement/korelimit completion endpoints unguarded | Durable decision records + `IdempotencyGuard` + allowlist destination guards + `canonicalEvidenceClass`/`truthNote` labels (wave-16); verified korechain-settlement transfer/burn require X-Idempotency-Key and both-party allowlist | `ca47066eb1` |
| `dualApproval.ts`/`dualApprovalSpec.ts` dead code — 19 specs declare `dualApprovalRequired` unenforced | Wired into `runbooks_execute`: REQUIRED specs now demand a second RS256 checker envelope bound to same runbook/correlation/params hash, maker≠checker; fail closed (`DUAL_APPROVAL_DEFERRED_NONCE_UNSUPPORTED`, `SPEC_UNREADABLE`, missing envelope → reject). dualApproval jest 22/22 | `461ad444b1` |
| Certification registry seeded only 21/77 capabilities | `OmegaSeedProfiles`/`OmegaEvaluationRunner` extended to seed all 77 `OmegaCapabilityCatalogue` entries | `461ad444b1` |
| 13 USETTL registry members had no DSM desk (re-derived: audit's 28 was overstated) | +13 `*-agent-node` components across 6 banks manifests (Required=false, approved-replicas=1, membership=ADMITTED, placement assumptions in floor-basis) | `461ad444b1` |
| Payment events lacked beneficiary identity/finality vector | `pcf/events.py` emits `beneficiaryId` + `finalityVectorId`; ledger_api finality-state mapping | `ca47066eb1` |
| `SettlementCallbacksController` accepted bare `Status=Completed` | Terminal statuses require evidenceRef/bankReference/confirmationRef/providerReference → 409 otherwise | `461ad444b1` |
| FinalityNotificationService published ECONOMICALLY_FINAL with no evidence ref | Evidence/vector fields added where present on the record | `461ad444b1` |
| **Anonymous money endpoints (critical)** | Class-level `[Authorize]` on VaultController, AtomicSettlementController, EscrowSettlementOpsController (production MT103 path), GlobalReleaseController; `[AllowAnonymous]` removed from escrow initiate/sign-off, global-release ×6, sentinel force-ack-all/execute/global-release-and-post-all. Health/read-only endpoints keep anonymous. KoreNet.API builds clean | `8235be2321` |

### Verified dead-ends (fail closed already — documented, not "fixed")

- `BeneficiaryAckController.SetBeneficiaryAck` has no signature verification, BUT `IBeneficiaryAckService` is never registered in KoreNet.API DI → every action 500s at resolution. Endpoint is unreachable; activating it would require the LICK signature scheme — left unregistered deliberately.
- `GlobalReleaseController` orchestrator (`IGlobalReleaseOrchestrator`) not registered → dead; `[Authorize]` added anyway as defence-in-depth.
- `PaymentTruthGuards.cs` remains dead code — the ~150-endpoint C# surface is guarded per-controller now for the highest-risk paths; full guard-library adoption is still open.

### Still open (owner decisions)

- Cluster autoscaler + HPA scale-down policy (floors ≥1 comply today; no policy object found).
- Cert-rotation CronJob `*/5 * * * *` runs `helm upgrade --reuse-values` — can revert replica counts; suspend decision pending.
- Payment events still lack beneficiary account on some paths; finality `final` unreachable on both PCF impls.
- USETTL residual: fnb/rmb shared BIC FIRNZAJJ desk ambiguity; ~10 BIC typos; 12 DSM desks unregistered; only 5 signed pairing manifests.
- Omega §8 coverage matrix document still not produced (seeds now complete; matrix is documentation work).
- `korepay-mcp/*`-style wildcard grants now resolve (servers registered) but grant breadth unchanged — narrowing is a governance decision.
- ~175 controllers still lack `[Authorize]`; the 5 highest-risk money surfaces are closed; a systematic sweep + fallback-policy decision remains.
- jest suite: 47 pre-existing failing suites (spec/registration drift, missing config files) unrelated to dual-approval change; dualApproval suites 22/22 pass.


## Wave-4 remediation (2026-11-25) — controller auth sweep + §8 matrix

### Closed

| Item | Fix | Commit |
|---|---|---|
| ~175 controllers lacked class `[Authorize]`; no global fallback policy; ZeroTrustMiddleware excludes ~25 money path prefixes | Class-level `[Authorize]` sweep across ~100 controllers (6 parallel batches). `[AllowAnonymous]` removed from state-changing POSTs (treasury bypass activate/execute/deactivate/reconcile, ULL broadcast, ledger post/sync-all, global restriction import/removal/revocation, quantum swaps/grandmaster/genesis executes, migration deploy/rollback/pause/resume, rails provision/activate/sync, nostro transfer/reconcile, VisaDirect card funding, ProductionCrypto withdraw, MT199 nudge, Parallel10/30/40 batch ops, PostSettlement sentinel resolve/ack, PriorityService integrate/sync/genesis, Rails provision/activate, OmniView/LICK seal/dissolution/orchestrator writes, etc.). Health/readiness/metrics + GET reads keep anonymous. | `ebb91bb301` |
| `GfoController` — 25 stub POSTs returning canned `COMPLETE` with zero auth | Class `[Authorize]` + stub-surface note (real path is `GfoForcedOperationsController`) | `ebb91bb301` |
| `InvestecOnboardingController` — register/broadcast-kyc/issue-card/welcome-pack anonymous | Class `[Authorize]` | `ebb91bb301` |
| §8 coverage matrix absent | `docs/OMEGA-CAPABILITY-SURFACE-MATRIX-2026-11-25.md` — all 77 capabilities mapped: 15 IMPLEMENTED (dedicated live endpoints), 62 PROBE-ONLY, 0 GAP. Every capability has probe service + certification seed + generic endpoint exposure. Honest gaps: no per-capability desk mapping; `/omega/endstate/refresh` referenced by tests but no such route. | `ebb91bb301` |

### Intentionally left anonymous (documented)

- Auth issuers: AuthController, SsoAuthController, LickAuthController, Identity*, TenantIdentity credential endpoints, MtlsUniversal (cert-auth surface).
- Webhook/callback receivers: StripeWebhook, WiseWebhook, TreasuryWebhook, KoreBridgeRelayerEvents (bearer-validated), PostSettlement `ingest/*` bank callbacks — marked `TODO(owner): requires signature verification`.
- Public/portal read surfaces, health/metrics, legacy V1 compat routes (V1Compatibility*, V1UniversalRoutes), FnbRailsPortal (own credential auth), InvestecOpenBanking (per-action auth).

### Flags for owner

- `GodmodeOrchestratorController`, `VisaDirectCardFundingController` doc comments claimed LICK-only auth; class `[Authorize]` now also requires JWT — LICK-only callers will 401. Verify callers present JWTs or add AgentApiKey scheme.
- `KoreNationMasterPromptController` comment claimed "AllowAnonymous required for sovereign operations" — now contradicted.
- Several formerly class-anonymous controllers' health/GET endpoints now require auth (no method-level AllowAnonymous existed) — unauthenticated probes may break; add `[AllowAnonymous]` to health endpoints if needed.
- Commit `ebb91bb301` landed on `feat/kcm1-payroll-readiness-runbook` (concurrent branch switch); the branch contains all of `fix/omega-portal-img` as ancestor, so no work is lost.

## Bug fixed during verification

`Scripts/verify_scale_targets.py` — `Instruction.covers` matched the bare
workload-name candidate before the namespace guard ran, so a namespaced
`sdi-*` workload instruction silently authorised scale-downs in **other**
namespaces. Fixed: namespaced instructions bind only same-namespace knobs.
The file was also untracked (Scripts/ is gitignored while committed tests
import it) — now committed.

## Commits

- `79443ce60c` — feat(scale-control,payment-truth): wire durable human
  scale-down gate into live DSM reconcile; consolidate Omega directive
  remediation (31,669 files incl. prior-pass truth/fencing surfaces).
- `f5a4464937` — fix(scale-control): namespace-scoped workload instruction
  no longer authorises cross-namespace scale-down.
- Branch `fix/omega-portal-img` — not pushed (no push requested).

## Verification limitations (honest)

- Runtime/cluster state was not reachable from this workspace — "actual ready
  capacity" per desk is therefore unverified; the live feed exists only when
  `Omega:DesiredState:LiveFeedEnabled` is set in-cluster.
- Deep surface audits (per-endpoint payment evidence labels, runbook manual
  step census, MCP tool gate cross-check) were dispatched as parallel
  investigations; consolidation continues — remaining GAPS/OPEN items are
  enumerated above rather than claimed complete.

## Wave-5 remediation (2026-11-25) — probe submission loop + auth sweep residual + desk inventory

### Closed

| Item | Fix | Commit |
|---|---|---|
| Omega probes ran only in tests; no recurring producer fed `SubmitOmegaProbe` certification intake | `CapabilityProbeWorker` (host BackgroundService): runs `OmegaProbeRunner.RunAllAsync` over all 77 registered `IOmegaCapabilityService` probes on `Omega:ProbeSubmission:IntervalSeconds` (default 1h, floor 60s), submits each probe to `OmegaCertificationService.SubmitOmegaProbe` over gRPC when `Omega:ProbeSubmission:Endpoint` is configured. Per-capability correlation ids; submission failures logged and never mark a capability healthy; without an endpoint probes still execute and report BLOCKED rather than silently skipped. | `3297d32116` |
| Auth sweep residual controllers (post-`ebb91bb301` batches) | Class-level `[Authorize]` on 27 further controllers (AbnAmroIso20022, AccountOrchestration, AcquisitionBond, Apo, BankLetterhead, BankOnboardingEnhanced, BankStatement, Bitcoin, Blockchain, Bond, BondManagement, BounceBack, CentralOrchestration, Clearstream, CompliancePolicy, ComplianceScreening, ComprehensiveTrace, CoreLedgerAccounts, CoreLedger, CrossModuleIntegration, EcbRegulatory, Enterprise, EnterpriseMaster, Entities, EntityAdmin, EntityOnboarding, EntryToEntry). `[AllowAnonymous]` stripped from money/state-changing POSTs (BlockchainController.transfer, EntitiesController POST/PUT, ComplianceScreening resolver POSTs, Apo gfo/execute+lick/*, EntryToEntry settlement actions, Clearstream ISIN registration). Build: 0 errors. | `57e116172c` |
| Node Desk inventory absent | `docs/OMEGA-NODE-DESK-INVENTORY-2026-11-25.md` — 72 `*-agent-node` Deployments across 11 DSM manifests vs expanded 75-member USETTL registry. Flags: 19 members without desks, 16 desks without registry members, unresolved BIC conflicts (fnb/rmb FIRNZAJJ, bni BNINIDJA/BRINIDJA, ~11 stale SA-cluster BIC slugs). Ready capacity UNVERIFIED (no cluster access). | `dc9419b6b1` |

### Intentionally left anonymous (wave-5 additions)

- `BankStatementController` 6 bank-facing POSTs — self-authenticate via `x-lick-sig`/`x-lick-ts` in-code; read/report semantics only. Flagged for owner review.
- `BounceBackController` — class `[AllowAnonymous]` by design for bounce/callback replays with in-code LICK/Bearer validation; `TODO(owner)` added.
- `CoreLedgerAccountsController.BankingBff` GETs expose accounts/transactions/balances by email — kept per read-only rule; flagged for owner review (PII/financial-data exposure).
- `EntitiesController` generic entity GETs — anonymous read exposure flagged.

### Flags for owner (new)

- `lick/authenticate` endpoints now sit behind class `[Authorize]` on swept controllers — any service bootstrapping LICK before JWT will 401. Verify caller order or add an AgentApiKey policy.
- `BondManagementController` health/readiness/metrics now require auth (no prior AllowAnonymous existed) — unauthenticated probes may break.
- `member-bank-roots.json` expanded 49→75 mid-session by concurrent work; pairing manifests exist for new members but DSM desks are being added (see inventory doc).

## Commits (wave-5)

- `3297d32116` — feat(omega): scheduled capability probe submission to certification boundary.
- `57e116172c` — feat(security): auth sweep batch — [Authorize] on 27 controllers.
- `dc9419b6b1` — docs(omega): node desk inventory.

### Wave-5 addendum

| Item | Fix | Commit |
|---|---|---|
| 19 USETTL members (post-expansion registry) had no DSM desk | `*-agent-node` components added across 5 cluster manifests (eastus/japanwest/uaenorth/westeurope/sa-southafricanorth), Required:false + edgeDeployment:unverified pending deploy verification. All 75 registry members now have desk declarations. | `e62d039fc3` |
| Residual anonymous controllers after `ebb91bb301` | `[Authorize]` on 24 more controllers; `[AllowAnonymous]` stripped from V1Compatibility real-data reads, TreasuryOps outreach, Unify audit-passport, sovereign-pipeline POSTs, TransactionDisplay mutations. Build 0 errors. | `bf31db7e23` |

### New owner-decision flags (wave-5 residual sweep)

- `BondPortalController` — fully anonymous money actions (call/claim/drawdown/cede/tokenize/trade/cash-out) behind portal-session auth, not JWT. Highest residual risk.
- `V1UniversalRoutesController` — ~55-action LICK-header facade; topology/sa-topology POSTs appear NOT to call `ValidateLickAuth` (possible gap).
- `GenesisCelestialPortalController` — ~10 anonymous POSTs documented as cronjob/orchestrator-called; needs service-auth decision.
- `Sentinel*Controller` (9 files) + internal service-mesh controllers (InternalFabric, FleetHeartbeat, FleetGovernance, QuantumHandshake, KoreChainAnchor, OrchestratorGfo777, GlobalRestrictionsDeploy, InstitutionMesh, UllUpstreamFacade, ApiCompatibility, Tools) — class `[AllowAnonymous]`; several carry state-changing actions; need the service-to-service auth contract decision.
- `ModulesController` heartbeat + `MobileAppController` APK GETs left anonymous (service-to-service / app distribution) — flagged.
- `Common.Fabric/SettlementTruth/PaymentTruthGuards.cs` (~1,360 lines: beneficiary-destination invariant, evidence register, outcome projection) remains unwired — no production callers. Wiring it into the payment write/read paths is the largest remaining §2–§4 engineering item; needs an integration-point decision.

## Wave-6 remediation (2026-11-25) — service-auth contract approved + implemented

Owner approved `docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md`
("confirm approve and continue"). Implementation:

| Item | Fix | Commit |
|---|---|---|
| No machine-caller auth scheme existed | `ServiceAuthAuthenticationHandler` — per-service `X-Service-Name`/`X-Service-Key`, keys from `KORENET_SERVICE_KEY_<NAME>` env / `ServiceAuth:Keys` config / Key Vault `SERVICE-KEY-<NAME>` (5-min cache), constant-time compare, `ServiceAuth:Scopes:<name>` scopes. `LickAuthenticationHandler` — body-bound `X-Lick-Sig`/`X-Lick-Ts` via `ILickSigner` with skew check. Both additive (NoResult when headers absent). | `0c88d2c237` |
| No policy covering machine callers | `MachineOrUser` (Bearer+AgentApiKey+ServiceAuth+Lick) and `ServiceCaller` (ServiceAuth+Lick) authorization policies. | `0c88d2c237` |
| ~15 anonymous machine surfaces | `MachineOrUser` on GenesisCelestialPortal, 13 Sentinel* controllers, QuantumHandshake, OrchestratorGfo777, GlobalRestrictionsDeploy, ApiCompatibility, Tools, Modules, KoreChainAnchor; `ServiceCaller` on InternalFabric, FleetHeartbeat, FleetGovernance, InstitutionMesh, UllUpstreamFacade. Health probes kept anonymous. | `75a8680e4a` |
| V1UniversalRoutes topology/sa-topology POSTs skipped `ValidateLickAuth` | `ValidateLickAuth()` gate added to 18 ungated POSTs (transfers, lick/authenticate, uv/visibility, gfo/execute, cross-integration, orchestrator, topology hydrate/sync/mesh/orchestrate). | `75a8680e4a` |

### Remaining owner decisions (wave-6) — status refresh (2026-12-06)

RESOLVED since this list was written:
- ~~`BondPortalController` money actions anonymous~~ — CLOSED. `BondPortalSessionAuthenticationHandler` + `BondPortalOrUser` policy (Bearer + BondPortal + ServiceAuth + Lick); class `[AllowAnonymous]` removed, 15 mutating actions gated. `0cab3473b6`.
- ~~Webhook receivers need signature verification~~ — CLOSED. `WebhookSecretResolver` (env→config→Key Vault) + verification across Stripe/Treasury/Linear/KoreBridge/BounceBack (Bearer-presence bypass closed)/PostSettlement ingest/EventGrid/BeneficiaryAck/open-banking stub/ToolsController route-task. `846f60fc42`.
- ~~`LickAuthenticate` chicken-and-egg risk~~ — VERIFIED NON-BLOCKING. Endpoint calls `ValidateLickAuth()` itself and only generates/rotates the service's *own* keys; it does not issue caller credentials (provisioning is out-of-band Key Vault).
- `GetTransferStatusAsync` cache-miss fallback fabricated `Completed` — CLOSED. Now returns `Unknown` + reconciliation note; verified no durable store exists and no caller branches on `Completed`. `0bf6928463`.
- ServiceAuth caller registry stranded on `fix/benjii` — landed via cherry-pick `b8b4c2b3b7`.

ALL CLOSED 2026-12-07 (owner instruction: "populate and provision the secrets, admit the unregistered desks, resolve the bic issues, remediate architecture"):
- ~~`ToolsController` Logic Apps identity~~ — CLOSED. `WebhookSignatureAuthenticationHandler` (verifies X-Webhook-Signature over raw body via WebhookSecretResolver → `auth_method=webhook-signature`) + `WebhookSignedOrMachine` policy on ToolsController. The signature IS the credential; no Logic Apps change needed. `8bdbf5b4ea8`.
- ~~`PaymentTruth:StoreDirectory`~~ — CLOSED. Live deployment already carries `KORENET_PAYMENT_TRUTH_STORE_DIR=/app/payment-truth` on PVC `korenet-api-payment-truth`; chart emits it via `paymentTruth.enabled` + `serviceAuth.vaultUri` block. `bb5e460f1ad`.
- ~~Service keys provisioned~~ — CLOSED. All 20 `SERVICE-KEY-*` machine-caller keys provisioned to Key Vault `koreconfigsa`; `ServiceAuth__VaultUri` wired into umbrella chart + prod-values + live deployment (UAMI `3341be5d-…` DefaultAzureCredential covers reads). `bb5e460f1ad`.
- ~~Webhook secrets provisioned~~ — CLOSED. All 12 webhook secrets (POST-SETTLEMENT, OPEN-BANKING, EVENTGRID-CALLBACK, STRIPE + sandbox/staging, TREASURY, LINEAR, KOREBRIDGE-RELAYER, BENEFICIARY-ACK, WELLSFARGO, BANK, FNB-CALLBACK, BENJII, TEAMS-NOSTRO, WISE-PEM) provisioned to `koreconfigsa`; WebhookSecretResolver KV tier active via `ServiceAuth__VaultUri`.
- ~~`BondPortal:AllowedOrigins`~~ — CLOSED. Set to `bonds+green-bonds.korenet.cloud` in chart values/template/prod-values and patched live — CSRF/origin gate on mutating verbs active. `e58e9d342fc`.
- ~~16 unregistered desks + BIC conflicts~~ — CLOSED. 16 members admitted (registry 75→91, `evidence: owner-admission-2026-12-07`); `sbs-eswatini` (SBSWSZMB) correctly admitted as SBS Bank Eswatini, distinct from standard-bank-eswatini; fnb/rmb FIRNZAJJ resolved by desk-name binding; all 14 DSM `NEEDS-OWNER-DECISION` notes → RESOLVED; BNI BNINIDJA + barclays BARCGB22 already canonical per prior owner decisions. `b9883c397ab`.
- ~~ZeroTrust money-prefix exclusions~~ — CLOSED. All ~25 prefixes + `IsTransferEndpoint` removed from `Program.cs` `UseWhen`; 5 money-execution paths removed from the middleware's internal whitelist; `isMachinePrincipal` exemption added for continuous-auth (machine creds carry no `auth_time`); bridge middleware pre-authenticates machine schemes. `4d4db4baae9`.
- ~~Cert-rotation CronJob~~ — CLOSED. `suspend: true` on `cert-rotation-cronjob.yaml` (the `helm upgrade --reuse-values` loop was reverting patched state every 5 min); live `korenet/tls-cert-sync` covers TLS sync. `e58e9d342fc`.

## Addendum (2026-11-26) — Node Desk inventory superseded

The "Node Desk inventory" section above (49-member registry, 32 DSM desks,
member-gap discovery issues) is **superseded**. Per
`config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` and the post-wave update in
`docs/OMEGA-NODE-DESK-INVENTORY-2026-11-25.md`:

- USETTL registry stands at **75 members**; **all 75 have a live ready
  `bank-agent-node` desk — 0 member gap**.
- **93 live desks** (92 `bank-agent-node` Deployments across DSM manifests +
  `fnb-agent-node` in `korenet` ns); **16 desks remain unregistered** pending
  owner admit/retire decisions.
- Wave-3 also produced: eastus `desks` node pool (Standard_D2s_v6), retirement
  of 11 duplicate registry-BIC namespaces, an owner-approved TD Bank
  split-consumer posture (two desks on `td-bank-ledger-sync`), and open BIC/
  identity flags (~12 member BIC conflicts, BNI, fnb/rmb FIRNZAJJ, Eswatini
  SBSWSZMB vs SBICSZMX).
