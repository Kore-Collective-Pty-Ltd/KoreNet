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
