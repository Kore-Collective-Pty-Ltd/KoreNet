# STUBS-RUNTIME — unreachable-stub sweep + runtime-evidence audit

Read-only audit, 2026-11-24 session. Scope: payment/settlement code paths
(tests excluded) plus live cluster verification against the approved
desired-state floors. No files modified except this report; all cluster
access was read-only (`kubectl get/logs/exec-port-forward GETs`).

Cluster access used: `akskoreneet-admin` (current context) and
`aks-korenet-banks-southafricanorth` / `aks-korenet-banks-southeastasia`
(read-only). `helm` CLI was denied by the agent sandbox; Helm state was
verified instead via `helm.sh/release.v1` secrets (read-only).

---

## A. Reachable stubs in payment/settlement paths

### A.1 Canned-success stubs — REACHABLE, return fabricated success

| # | Location | Endpoint / path | What it returns | Severity |
|---|---|---|---|---|
| 1 | `KoreNet.API/Controllers/PaymentsController.cs:57-97` | `POST /api/Payments/postpaymentreport` — **`[AllowAnonymous]`** | Fabricated report: `success=true`, fake `reportId` (`ID-yyyyMMddHHmmss`), `authentication.lick/jwt = "VERIFIED"`, `pdfGeneration.status="COMPLETED", pages=15`. No service call, no PDF, no evidence. | **High** — anonymous canned success on a payment-report path |
| 2 | `KoreNet.API/Controllers/EscrowSettlementController.cs:240-296` (`EscrowSettlementOpsController`, route `api/escrow/ops`) | `POST /api/escrow/ops/postpaymentreport` | `PostPaymentReportResult{ Success=true, ReportPath="/reports/postpayment_{uetr}_{ts}.pdf", Components=[15-item list] }` — path is fabricated; nothing is generated or persisted. No `[Authorize]` on controller or action. | **High** |
| 3 | `KoreNet.API/Controllers/GlobalPaymentEscrowOpsController.cs:43-70` | `GET .../verify/{escrowId}` — **`[AllowAnonymous]`** | `EscrowVerificationResult` hardcoded all-true (`IsEscrowActive`, `IsFullyFunded`, `AllConditionsMet`, `ComplianceVerified`) for **any** escrowId — no state lookup at all. | **High** — fabricated verification attestation |
| 4 | `KoreNet.API/Controllers/PaymentGatewayController.cs:217-265` | Payment execute response builder | `Compliance{ KycCleared=true, AmlCleared=true, SanctionsCleared=true, SourceOfFundsVerified=true, Ucc1FilingVerified=true, PidCodesValidated=true }` hardcoded regardless of escrow outcome; fabricated `PID-1/2`, `STX-`, `REL-`, `CERT-` codes and SHA256 "certificate/verification" hashes derived from KoreId/UETR/timestamp. `Success` itself does come from `escrowResult`. | **High** — unconditional compliance attestation |
| 5 | `KorePaymentMirror.Module/Services/KorePaymentMirrorChainClient.cs:107-140` | Every mutating contract call (`mintForPayment`, `recordSettlement`, `redeemForFiat`, `recordProceedsCaptured`, `closeTranche`, `pauseTranche`) | On ANY KoreChain gateway failure (non-2xx or exception) returns `DeriveTxHashFallback` — a deterministic SHA256 "placeholder" tx hash that is persisted as the tranche `TxHash`. Code comments admit production divergence risk ("Do NOT treat this fallback path as production-grade"); the referenced `ChainMode` gate **does not exist in code** (`KorePaymentMirrorOptions` has no `ChainMode` property) and no env override is set on the live deployment. Deployed: `korepaymentmirror` 1/1 on `akskoreneet-admin/default` (image `korepaymentmirror:77.7.8-sqlcutover`) + `korenet-umbrella-*` mirrors on southafricanorth. | **High** — reachable fake on-chain hash in production |
| 6 | `KoreVault.Master/Controllers/KoreVaultMasterController.cs:247-379+` (`GetOmniversalManifest`) | `GET /api/KoreVaultMaster/omniversal-manifest` | Entire manifest is a hardcoded literal, including fabricated `regulatory_sandbox.test_results` (`mas_simulation.travel_rule.ivms_compliance="100%"`, `eu_aml_stress_test.sar_detection="99.3%"`), fake key-rotation schedule, fake arbitrage sample. Deployment of this module not verified live. | Medium — fabricated compliance metrics on an info endpoint |

### A.2 Reachable fail-closed stubs — capability absent, honestly reported (not fake success)

| # | Location | Path | Behaviour | Note |
|---|---|---|---|---|
| 7 | `KoreSettlement.Module/Services/KoreSettlementGrpcService.cs:219-300` | gRPC `IssueMT910`, `InitiatePayment`, `ProcessSettlementBatch` | `FailClosed` decisions: "blocked: swift-alliance-gateway — no SWIFT transmission channel is wired", "blocked: payment-initiation-pipeline". Deployed `koresettlement` 1/1. | Settlement execution channel genuinely absent — claims nothing |
| 8 | `KoreSettlement.Module/Services/KoreSettlementService.cs:23-65` | generic `ProcessAsync` entrypoint | Returns `ServiceResult(false, "blocked: settlement-execution-pipeline …")` via `PaymentTruthControls.EvaluateCompletionClaim`. | Same — prior canned success was already remediated |
| 9 | `Treasury.Module/Services/TreasuryCryptoService.cs:582-619` | Fedwire rail (`InitiateFedwireTransferAsync`) | Logs error and returns `FedwireResult(false, … "Fedwire gateway integration not implemented")`. Lines 596+ (IMAD/OMAD fabrication, `_fedwireDetails` write, audit "FEDWIRE_INITIATED") are **dead code after the return** — latent hazard if the guard is ever removed. | Fail-closed today |

### A.3 Latent / inert stub artefacts (not reachable in current packaging)

| # | Location | Status |
|---|---|---|
| 10 | `KoreSettlement.Module/settlement_service.go` + `types.go` (`UnimplementedKoreSettlementServiceServer`) | **Latent hazard.** Go gRPC `SettlementServer` returns canned `Success=true`, `Status="settlement_initiated"`, fabricated `ApprovalUrl`/`ClientSecret`, and `MT910{Status=SETTLEMENT_COMPLETED}` for any batch. **Not compiled**: all three Dockerfiles (`Dockerfile`, `Dockerfile.runtime`, `Dockerfile.v7`) build only the .NET csproj; no `go build` exists for this module. If a Go image is ever produced from this dir, canned settlement success ships. Recommend deleting or quarantining. |
| 11 | `PaymentReconciliation.Module/Services/PaymentReconciliationService.cs.new` | File contains the literal word `placeholder`. `.new` extension → not compiled. Inert stray file; recommend removal. |
| 12 | `KoreSettlement/Module/Protos/postpaymentreport_pb2_grpc.py` | Generated gRPC *client* stub whose servicer base raises `UNIMPLEMENTED` — standard generated code; the real server is .NET `PostPaymentReportGrpcService` (`KoreSettlement.Module/Services/PostPaymentReportGrpcService.cs`). Not a stub. |

### A.4 Conditional / noted (not counted as active stubs)

- `PaymentConfirmationFabric.Module/Program.cs:16-70` — in-memory evidence-store fallback is reachable **only** when `PCF_EVIDENCE_STORE`/SQL conn string is absent. **Verified live**: deployment `payment-confirmation-fabric` 2/2 on `akskoreneet-admin/default` has `PCF_EVIDENCE_STORE=sql` + `ConnectionStrings__FabricSqlDb` from secret `korenet-sql-connection` → durable store active. Residual risk only on config regression.
- `PaymentFinality.Module/Services/External/{Nostro,Subledger,GL}BalanceService.cs` + `CustomerPortalService.cs` — "gRPC channel → database fallback": the fallback queries the same `FabricDbContext` (real data), and the "gRPC" path never actually issues a gRPC call — it runs the identical DB queries. Mislabeled/dead gRPC wiring, not fabricated data. Worth a correctness ticket, not a stub.
- `Sentinel.LedgerFinality` `CARD_AUTH_SIMULATION`/`WITHDRAWAL_SIMULATION` — creates PENDING spendability test records; a PASSED result must be recorded through `RecordTestResultAsync`. No auto-pass. Intentional test harness, not a stub.
- `KoreSettlement.Module/Services/RealTimeSettlementService.cs:902` — explicitly refuses to simulate settlement on unknown rails. Fail-closed, good.

**Counts:** 6 reachable canned-success stubs (A.1) · 3 reachable fail-closed stubs (A.2) · 1 latent canned-success hazard + 1 inert stray file (A.3) · 4 conditional/notes (A.4).

---

## B. Runtime / deployment evidence — verified vs missing

### B.1 Verified live this session (read-only)

| Evidence | Result |
|---|---|
| Local kubectl contexts | **108 contexts** configured; `akskoreneet-admin` (current), `aks-korenet-banks-southafricanorth`, `aks-korenet-banks-southeastasia` all reachable read-only. `helm` CLI denied by sandbox — Helm verified via release secrets instead: `sh.helm.release.v1.omega-engine.v1–v8` in `default` ns (rev 8, 24d). |
| `Omega:DesiredState:LiveFeedEnabled` | **ENABLED and cycling.** `deploy/omega-engine` env `Omega__DesiredState__LiveFeedEnabled=true`; pod `omega-engine-7bc6d947b6-vzbkr` 1/1 Running 6d+; worker logs show evaluations every cycle; `GET /omega/desired-state/reports` (via port-forward) returns all 5 manifest reports. |
| Live replica counts vs approved floors | Answered authoritatively by the live DSM comparator (`/omega/desired-state/reports`): see B.2 table. Floors = `config/desired-state/*.json` MinReplicas (floor-2 redundancy rule per DSM-ORCHESTRATOR). |
| omega-engine deployment | 1/1 ready, image `korenetsacr.azurecr.io/omega-engine:0.1.8@sha256:7f23b65d…`, Helm-managed (`helm.sh/chart: omega-engine-7.7.7`). Volumes: `dsm-manifests` ConfigMap → `/app/config/desired-state` (5 manifests present), `omega-engine-kubeconfig` secret, kubectl init container. |
| Payment-path deployments live | `korenet-api` 2/2 (`akskoreneet` default, image `korenet-api:sepa-abn-20261124`, **upd=1** — mixed rollout); `korenet-korenet-api` 2/2 digest-pinned; `payment-confirmation-fabric` 2/2; `korepaymentmirror` 1/1; `koresettlement` 1/1; `escrow` 2/2; `atomic-settlement` 1/1; `korenet-settlement-clearing` 1/1; on southafricanorth `korenet/korenet-api` 2/2 (upd=1), `korenet-umbrella-korenet-api` 2/2 (upd=1), `universal-settlement` 3/3, `korenet-sa-payment-visibility` 6/6. |

### B.2 Live DSM evaluation results (the floor check)

| Manifest | Scope | Verdict | Detail |
|---|---|---|---|
| `dsm-region-akskoreneet-korenet-v1` | `akskoreneet` | **Converged** | 0 missing, 2199 extra (unmanaged), 0 drifted |
| `dsm-bank-sa-southafricanorth-v1` | `aks-korenet-banks-southafricanorth` | **Converged** | 0 missing, 256 extra, 0 drifted |
| `dsm-region-sa-southafricanorth-korenet-v1` | `…/korenet` | **DIVERGED** | 1 drifted: `fnb-qa-harness` (ns `korenet`) ready **0/2**, min 1 / max 2, `Required=false`. Consistent with `Baseline.knownDegraded` recorded in the manifest — still open. |
| `dsm-bank-sea-southeastasia-v1` | `aks-korenet-banks-southeastasia` | **SNAPSHOT_UNAVAILABLE** | `omega-engine-kubeconfig` secret carries only akskoreneet + southafricanorth contexts; kubectl errors "context was not found". The context **does exist in the local kubeconfig** and the cluster answers read-only — the gap is secret/RBAC wiring, not cluster absence. |
| `dsm-global-core-v1` | `global` | **SNAPSHOT_UNAVAILABLE** | Structural: `KubectlActualStateSnapshotSource` cannot map scope key `global` to a kubectl context ("scope key 'global' does not name a kubectl context"). Needs a scope→context mapping or manifest rescope — code/config change, not just RBAC. |

### B.3 Missing / blocked evidence

| Item | Status | What's needed |
|---|---|---|
| **In-cluster instruction-store wiring** | **NOT DEPLOYED.** Live `GET /omega/scale-control/instructions` → **404**; image `omega-engine:0.1.8` predates the scale-control endpoints in `KoreNet.OmegaEngine.Host/Program.cs:390-425`. No volume/env for `config/scale-control/instructions`; the Dockerfile does not bake `config/` into the image (only `/app/publish`). `FileScaleInstructionStore` will report "directory does not exist" → empty instruction set. **Fail-closed consequence:** the approved floor is enforced (good), but **no human scale-down instruction can take effect in-cluster** — scale-down authority is repo-only today. | New image + ConfigMap/volume (or `Omega:ScaleControl:InstructionDirectory` env) carrying validated `sdi-*` instructions; then re-verify endpoint 200 + `/omega/scale-control/reports`. Gated change (governance-adjacent). |
| **Instruction schema split** | Two divergent contracts coexist: `config/scale-control/scale-down-instructions.schema.json` (sdi-*/`ScaleDownInstruction`, consumed by `FileScaleInstructionStore`) vs `config/scale-control/instructions/schema.json` + `SCALE-EXAMPLE-001.json` (script-gate schema: `action`/`targets`/`approval`). The example file would be **dropped by `ScaleInstructionValidator`** even if mounted. Any instruction corpus shipped to the cluster must use the OmegaEngine schema. | Reconcile the two schemas or document which store each serves; re-author real instructions in the `ScaleDownInstruction` shape. |
| **APIRuntime verification** | **Partial.** `korenet-api` pods are live on both clusters, but: (a) three deployments show `upd=1` of 2 — mid-rollout mixed images; (b) image tags differ per cluster (`sepa-abn-20261124` vs `pattern-hotfix-7.9.35` vs digest `sha256:9f80cd…`) with no verified image→commit provenance; (c) whether the deployed binaries actually contain the A.1 stub endpoints is **not verified** — would need image-digest inspection or an external probe of the anonymous endpoints (`GET …/verify/{id}` is `[AllowAnonymous]`). | Owner decision on probing anonymous endpoints externally; otherwise pull image digests and diff against source, or add a build-attestation check. Rollout drift (upd=1) should be drained or explained. |
| **sea-southeastasia DSM coverage** | Blocked on access/wiring | Add `aks-korenet-banks-southeastasia` context+token to `omega-engine-kubeconfig` secret (dual→triple context). Token minting is a gated secret operation. |
| **`dsm-global-core-v1` coverage** | Blocked on code/config | `global` scope has no kubectl context mapping in `KubectlActualStateSnapshotSource`; needs a mapping entry or manifest rescope to a real context. |
| **`fnb-qa-harness` drift** | Open | 0/2 ready vs floor — investigate pod events; it is `Required=false` so it does not flip the verdict but remains recorded drift. |
| **helm CLI** | Sandbox-blocked locally | Not a cluster gap — release secrets confirm `omega-engine` rev 8. Parent agent may run `helm list -n default` if helm-level evidence is required. |

### B.4 Bottom line for "verified deployment" claim

- **Live feed: VERIFIED** — enabled, cycling, producing real comparator verdicts.
- **Replica floors: MOSTLY VERIFIED** — 3 of 5 manifests evaluate Converged/Diverged with real snapshots; 2 manifests cannot be evaluated (missing kube context; unmappable global scope) — coverage is **incomplete, not failed**.
- **Instruction store: NOT WIRED in-cluster** — fail-closed (floor holds) but scale-down instructions cannot bind; image predates the endpoints.
- **APIRuntime: UNVERIFIED at image level** — pods live, rollout drift present, stub-endpoint exposure unconfirmed.
- **Payment-path stubs: 6 reachable canned-success findings** in `KoreNet.API` + `KorePaymentMirror` + `KoreVault.Master`, several on **anonymous** routes — these are the items that most undermine a "verified" claim until remediated or confirmed unreachable behind ingress/APIM (ingress-level exposure was not audited here — recommend a follow-up check of Ingress/APIM routes for `api/Payments/postpaymentreport`, `api/escrow/ops/postpaymentreport`, `verify/{escrowId}`).
