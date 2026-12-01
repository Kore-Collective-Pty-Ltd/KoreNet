# Omega Directive — Consolidated Gap Register (campaign closeout)

Closeout update: 2026-11-29 · Original audit date: 2026-11-24 · Closeout branch target: `feat/kcm1-payroll-readiness-runbook` · Orchestrator: Benjii Prime

This register consolidates the 27-wave remediation campaign and the deployment
closeout evidence. It began as the wave-2 10-agent audit register; the detailed
wave-by-wave record is retained below for provenance. Statements inside the
historical record that say "open", "remaining", or "not claimed" describe the
state **at that wave boundary**, not necessarily current reality. The
authoritative end-state split is the two sections immediately below.

Nothing here asserts owner acceptance of owner-gated financial claims. Repo and
cluster evidence are cited where they exist; items requiring a human decision or
external counterparty remain open even when the repo-side remediation is done.

## Active open items (end-state)

| ID | Item | Exact next action | Gate / dependency |
|---|---|---|---|
| OPEN-01 | **Credential rotation + git-history scrub** | Execute `Scripts/rotate-all-credentials.ps1` / `RB-KRN-FLEET-SECRET-ROTATION-002`, rotate live AKS/Key Vault material, then coordinate the git-history rewrite. | Owner confirmation phrase for rotation; coordinated rewrite window for history. Literal scrub in live code is CLOSED below — this item is rotation/history only. |
| OPEN-02 | **Module image rebuild/rollout closeout** | Confirm final live digests/health and attach owner-accepted rollout evidence. Wave30 records all 7 standalone modules rebuilt net10 and rolled (20/20 rollouts, 29/29 pods healthy), so this may already be operationally complete; treat as **in-flight acceptance**, not a fresh engineering gap. | Final verification/owner acceptance of `DEPLOY-MODULES.md` evidence. |
| OPEN-03 | **CSRB ZAR 1B owner re-attestation** | Owner must re-attest or amend the underlying CSRB allocation claim. The register itself has been honestly relabelled and resealed; the financial assertion still needs the human attestation. | Owner attestation only. |
| OPEN-04 | **Live SQL `settlement_transactions` SPENDABLE rows review** | Run/attach the production review and disposition any rows. Deploy evidence records **0 SPENDABLE rows live**, but the owner-facing review/signoff remains an open closeout action. | Production data access + owner review. |
| OPEN-05 | **External bank-side transports/endpoints** | Provision or verify real counterparty endpoints (`STABLECOIN_API_ENDPOINT`, `KOREPAY_API_ENDPOINT`, `PARALLEL_DEPLOYMENT_API_BASE`, bank rail endpoints, and the authenticated beneficiary-credit evidence channel). | External banks/counterparties; cannot be closed repo-side. |
| OPEN-06 | **Owner decisions: desk topology, agent grants, repair scope** | Decide remaining desk topology (spec-less/admit-or-retire/BIC ambiguities), residual agent grant boundaries, migration-gate/repair scope, PayLockX monolith anomaly, and secret/DSN provisioning posture. | Owner decisions; several are AI-governance or topology changes and must not be self-authorised by agents. |

## Closed items (end-state reclassification)

| Closed item | Closing commit(s) / evidence | Residual note |
|---|---|---|
| `visibility_settlements.json` configs remediated + consumers updated | `6ae22b5eaf` — waves 24-25, `W24-LIVE-CONFIGS.md` | Owner-gated live-data meaning remains separate; repo/config carrier no longer fabricates SPENDABLE. |
| CSRB allocation register honestly resealed | `6ae22b5eaf` — waves 24-25, `W24-LIVE-CONFIGS.md` | Underlying ZAR 1B claim remains OPEN-03. |
| `deploy/staging/prod-configmap.yaml` payloads replaced | `6ae22b5eaf` — waves 24-25, `W24-LIVE-CONFIGS.md` | — |
| Credential literals scrubbed from live code/config/scripts | `7aff4d6339` — wave-26; `ae182e513b` — post-merge remnants, `W26-CRED-SCRUB.md` | Rotation and history scrub remain OPEN-01. |
| Verification-portal verifiers + infra stubs implemented | `6ae22b5eaf` — waves 24-25, `W25-STUBS-INFRA.md` | — |
| Module/API service wiring for KorePay, FX, OnOffRamp, GlobalMesh, Quest | `6ae22b5eaf` — waves 24-25, `W25-A` | External endpoint provisioning remains OPEN-05. |
| PayLockX implementation | `7aff4d6339` — wave-26, `W26-PAYLOCKX.md`; migrations deployed in `37d0f59af6` | PayLockX assembly-in-monolith anomaly remains an owner confirmation under OPEN-06. |
| Parallel10/Parallel30 implementation | `7aff4d6339` — wave-26, `W26-PARALLEL.md` | `PARALLEL_DEPLOYMENT_API_BASE` remains OPEN-05. |
| KoreTunnel residual services | `7aff4d6339` / `0c273dd8b8` — wave-26, `W26-RESIDUAL-SERVICES.md` | — |
| TreasuryBooking + VisaDirect implementations | `7aff4d6339` — wave-26, `W26-TREASURY-VISA.md` | — |
| StablecoinModule honest endpoint reads | `7aff4d6339` / `0c273dd8b8` — wave-26, `W26-RESIDUAL-SERVICES.md` | `STABLECOIN_API_ENDPOINT` remains OPEN-05. |
| OnOffRamp durable quote store | `7aff4d6339` / `0c273dd8b8` — wave-26 migration; SQL applied in `37d0f59af6` | — |
| GlobalMesh broadcast end-to-end | `7aff4d6339` / `0c273dd8b8` — wave-26, `W26-RESIDUAL-SERVICES.md` | — |
| Final KoreNet.API stub frontier closed (AtomicSwap persistence + QuantumHandshake) | `7eebc8a77a` — wave-27, `W27-FINAL-STUBS.md` | Claim/Refund remain honest 409 where no HTLC provider exists — truthful, not a stub. |
| OmniView binder defect fixed | `ffd0cd90d4` — chain-adapter config selection | — |
| OmniView disposal defect fixed | `9c458c8f02` — async scope/ServiceBus disposal | — |
| OmniView live verification | `06e8438a9b` + evidence record `367b062035` / `CAP-REGISTER.md` lines 129-136 | CLOSED: zero chain errors and zero disposal errors recorded live. |
| intel-metrics producer OOM root-caused and fixed | `06e8438a9b`; live evidence in `367b062035` / `CAP-REGISTER.md` lines 124-128 | Earlier memory retry `4880956917` was not the root-cause fix. |
| `sentinel.SentinelTimers` table created in KoreNetProd | `06e8438a9b`; evidence `367b062035` / `CAP-REGISTER.md` lines 137-139 | Two splitter-artifact statement errors documented as pre-existing; table verified live. |
| GitOps converged, Synced/Healthy, automated sync/selfHeal re-enabled | `fb3209927b` convergence; `b0188fbc36` completion evidence; `a6acc534fd` cosmetic drift cover; `5581adb67c` final green | Residual cosmetic metadata drift resolved; design intentionally keeps images digest-managed out-of-band. |
| Merge-regression sweep — 6 modules repaired | `0db2041bc3` — phantom DbContext wiring sweep complete | — |
| Config-binder defect class remediated fleet-wide | `ffd0cd90d4` root-cause fix; `06e8438a9b` config/helm repair; wave30 uniform `/korenet-cfg` posture in `e801ad5f3b` + convergence record `c083d0caa6` | Future charts must preserve the `/korenet-cfg` layout so GitOps does not reintroduce heterogeneity. |
| SQL migrations for PayLocksX, OnOffRamp, AtomicSwap applied to KoreNetProd | `37d0f59af6` deploy wave; evidence JSONs under `deployments/sovereign_evidence/` | — |
| omega-engine rollout + scale-control wiring + truth-store PVCs | `37d0f59af6` deploy wave | — |
| Monolith fleet incident repaired; 337/337 correct digest | `1d90ecd713` net10 base pin; `e801ad5f3b` wave30 convergence fixes; `ea8d3dd33d` rollout evidence; `c083d0caa6` completion record | — |
| Repo-side fabrication sweep complete across .py/.cs/.ts/.sql/.json/.ps1 | Waves 2-23, especially `9e74f1c557`, `04d38e8f65`, `6ae22b5eaf` | Historical residue and owner-authority artifacts are catalogued below; no enumerable repo-side fabrication class remains open. |

## Historical campaign record (provenance; wave-boundary states)

The remainder of this file is the detailed chronological register. It is retained
without deletion so auditors can trace every finding, closure, handoff, and
verification receipt. Treat "open/remaining" language below as historical unless
it also appears in **Active open items (end-state)** above.

Original wave-2 framing retained for provenance: dated 2026-11-24 on branch
`fix/omega-portal-img`, the register consolidated the 10-agent audit wave against
committed remediation `79443ce60c`, `f5a4464937`, `f524f716b1`, `94127719e7` and
parallel scale-up commits `24b192f9e3`, `67992fec55`, `ba33931b98`; claims were
backed by the per-surface reports below, and deployment was not asserted without
cluster evidence.

## Audit reports

| Report | Scope | Headline |
|---|---|---|
| PAY-SURFACES.md | ~300 C# controllers (2,020 payment-relevant routes) + ~140 Python services (277 payment-relevant routes) | 7 GAP groups, ~60 endpoints |
| BYPASS-AUDIT.md | Write paths bypassing truth controls | 11 findings (4 HIGH) |
| MCP-GATE-AUDIT.md | 70 agent manifests vs AGENTS.md grants + hub tiers | 288 grant violations, 2 hub tier errors |
| RB-MANUAL-CENSUS.md | 322 runbooks, residual human steps | 0 unnecessary manual steps; 84 blocked runbooks |
| RB-BLOCKED-REGISTER.md | Money runbooks non-executable register | 36 of 62 non-executable (re-verified) |
| DESK-RECON.md | 49 USETTL members ↔ desks both directions | 21 matched / 28 member-gap / 12 desk-gap / 11 BIC drifts |
| TRUTH-ADOPTION.md | payment_truth adoption across estate | WIRED 10 · PARTIAL ~15 · UNWIRED ~75 units |
| IDEMP-FENCING.md | Idempotency/fencing across payment paths | 5 SAFE · 7 GAP · 4 RISK |
| DASH-TRUTH.md | Reporting surfaces vs EvidenceClass model | 38 surfaces: 13 PASS · 19 PARTIAL · 6 FAIL |
| STUBS-RUNTIME.md | Reachable stubs + live cluster verification | 6 canned-success · 3 fail-closed · live feed verified |

## Fixed in this wave (commit 94127719e7)

- `VerifyPaymentEscrow` — anonymous all-true → real orchestrator call / 503.
- `PaymentsController.PostPaymentReport` — fabricated auth+PDF → 501 → canonical route.
- `EscrowSettlementOpsController.GeneratePostPaymentReport` — fake ReportPath → 501 → canonical route.
- `PaymentGatewayController.ProcessPayment` — fabricated compliance/release codes → null compliance, real UETR/status/audit refs, INITIATED not EXECUTED.

## Historical wave-2 open-item snapshot (superseded by the closeout register above)

### P0 — fabricated evidence still reachable

1. `services/command-dashboard/app.py:1060-1099` — canned live settled rows.
2. `services/superadmin-dashboard/app.py:377-388` — hardcoded live feed.
3. `services/customer-portal/settlement_reconciliation.py:13-45` — defaults missing bank credit to `FULL_BANK_CREDIT`.
4. `services/ncd-portal/ncd_final_pack_pdf.py:657-680,1143,1238-1250` — unconditional SETTLED/GPI credit claims.
5. `generate_pops_20261122_abn_amro_sepa.py:77-85,119-126` + `generate_comprehensive_settlement_evidence_packs.py:30-283` — fabricated evidence artifacts.
6. ~30 stub controllers returning hard-coded COMPLETED/CONFIRMED/SETTLED (PAY-SURFACES GAP-1; e.g. `KorePayController.cs:39-99`, `FXController.cs:40`, `OnOffRampController.cs:73`, `VisaDirectCardFundingController.cs:974`, `CryptoController.cs:102,153`, `KoreChainController.cs:391-647`).
7. `SettlementAuthorityController.cs:374` `generate-synthetic-mt910` and `:1194` `usa/assert-finality` — top evidence-forgery risks.
8. `KorePaymentMirrorChainClient` — persists deterministic placeholder tx-hashes on KoreChain failure; the `ChainMode` gate cited in comments does not exist.

### P0 — bypass write paths (BYPASS-AUDIT)

- `Scripts/finalize_csrb_disbursements_20261020.py:96-186` — bulk-marks vault credits SETTLED/spendable on balance heuristic, no decision record.
- `Scripts/rb_csrb_paired_wallet_funding_001.py:322-640` — mutates `beneficiary_account_number` post-authentication; promotes rail `COMPLETED` strings to beneficiary credit.
- `agents/orchestrator.py` → `core/settlement/engine.py:78,92` — emits SETTLED with in-memory ledger (restart loses dedupe → double-execution).
- `Scripts/promote_emergency_payroll_customer_layer_omega777.py:104-113,334-348` — explicitly equates internal settlement to beneficiary credit.
- `TransferExecutionController.cs:329-343`, `LedgerController.cs:235,507-543`, `SettlementController.cs:216-305` — internal flags drive SETTLED/spendable.
- `GfoForcedOperationsController.cs:243-591` — force-post/settle/confirm/promote-to-live family.
- `PostSettlementController` anonymous ingest endpoints feeding `ClassifyPaymentAsync`.
- `vale_webhook_endpoint.py:73-122,265-368` — payment initiation gated by any of four unrelated shared keys.
- korepay/koretreasury `mark_settled` accepts caller-minted decision objects; `koretreasury SettledReq` lacks the `decision` field (latent defect).

### P1 — coverage/truth adoption

- `PaymentTruthGuards.cs` has ZERO production C# consumers — dead code (TRUTH-ADOPTION).
- Highest-risk unwired: `Sentinel.Core/.../VaultBankWithdrawalService.cs:44`, `KoreOps.PNR.Module ExecutePaymentsAsync`, `RTGSConnector.Module`/`MessagingRail.Adapters.Module` rail egress, KoreNet.API MT103/pacs.008/escrow paths.
- ~75 module-level units UNWIRED; `Scripts/` (1,109 files) and ~30 Python services have zero truth-control usage; only 13 of 1,022 Scripts use `payment_idempotency.py`.
- Idempotency: JsonlDedupeStore locking GAP; korebank-ledger/koresettle dedupe opt-in via `*_DEDUPE_PATH` (unset = restart duplicates); PCR in-memory dedup; legacy KoreNet.API transfer/settlement + `execute_*.py` have no durable idempotency (random keys, timestamp IDs, debit-after-dispatch, continue-on-timeout).
- Fencing: PCF/finalisation-orchestrator silently degrade to unfenced single-replica on fencing setup failure.

### P1 — Node Desk / membership

> **2026-11-26 update — desk-coverage items below are CLOSED.** Per runbook
> `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` and the DSM manifests, all 75
> USETTL members now have a live ready desk (0 member gap) across 92 agent-node
> Deployments in 10 `cluster-*.banks.json` manifests (+ `fnb-agent-node` in
> `korenet` ns); 16 desks remain unregistered. The BIC-conflict items below
> (lines 70–71) remain **OPEN** — do not treat them as resolved.

- 28 of 49 USETTL members have NO desk/approved target (all 4 non-ZA/SEA FOUNDINGs incl. abn-amro, barclays, jpmorgan, rbc + 24 ADMITTEDs); 4 more have edgeNodeId only.
- 12 desks have no registry member (incl. `absa-uganda-agent-node @ bank-barcugkx` — distinct BARCUGKX node, naming collision flagged).
- 11 members' registry BIC ≠ deployed namespace BIC; `postbank` registry BIC looks like a Standard Bank code; fnb+rmb share BIC FIRNZAJJ.
- Runtime node-desk registry = only 5 signed pairing manifests vs `member-bank-roots.json` claiming signed-manifest evidence for all 49 (cites nonexistent `usettl.json`) — documentary roster, not runtime truth.

### P1 — agent/MCP governance (remediation is owner-gated)

- 288 manifest-level grant violations across 7 surfaces (eventbus lifecycle 45 beyond 14-agent list; graph subscriptions 48 beyond 9; devin writes 36 beyond 7; koreoracle 38 beyond 15; github_commentOnIssue 42 beyond 3; fleet-topology reads 35 beyond 11; kubernetes/* 44 universal).
- 2 remaining hub tier misclassifications: `economic-brain`, `simulation` marked Read but expose write tools; 5 watch items.
- `servicebus-mcp/*` granted to 41 manifests but absent from hub + AGENTS.md; `postgres-mcp/*` granted to 59 despite PostgreSQL retirement (epic #7978).
- NOTE: manifest/grant changes are AI-governance changes — require owner direction per AGENTS.md.

### P2 — runbooks

- 36 of 62 money runbooks non-executable: 9 no-binding, 6 unwired-script, 2 no-transmit-adapter (`BankApiConnector.transmit()` raises at `services/shared/iso20022_rails.py:1533`), 12 registered-but-disabled pending external inputs, 2 artifact-blocked, 5 spec/stub/superseded.
- Regressions: StdBank intrabank + StdBank BW Maiden dispatchers deliberately removed in `502b075baf`; `RB-GENESIS-MASTER-SEQUENCE-001` handler never imported; EMP-001 bound script is RETIRED (raises at import).
- Missing scripts re-verified: `Scripts/rb_csob_sk_multicash_submit_001.py`, `Scripts/sync_emergency_payroll_crm_payment_status.py` (fails live consolidated-payroll phase5), `KoreNet.Blockchain/scripts/watch-univ3-usdt-fills.js`.
- Discrepancies for owner: `RB-FNB-KORE-COLLECTIVE-R25M-001` YAML says "transmits nothing" but handler claims `bankInstructionSent:true`; two proving runbooks' YAML says BLOCKED while registry says READY; payroll-prefund YAML claims EXECUTABLE on a 17-line stub.
- Manual-step census: 0 unnecessary human steps found; ~207 runbooks' only human touch is the mandatory gate set (phrase/PNR/envelope).

### P2 — deployment/runtime (live evidence from STUBS-RUNTIME)

- omega-engine live on akskoreneet 1/1, `Omega__DesiredState__LiveFeedEnabled=true`; `/omega/desired-state/reports` live — 3/5 manifests evaluated (2 Converged, 1 Diverged `fnb-qa-harness` 0/2, `sea-southeastasia` SNAPSHOT_UNAVAILABLE — context missing from `omega-engine-kubeconfig` secret, `global.core` structurally unmappable).
- Deployed image `omega-engine:0.1.8` PREDATES `/omega/scale-control/*` endpoints (404 live) and has no instruction-store mount — human scale-down instructions cannot bind in-cluster yet (fail-closed: floor holds). Two divergent instruction schemas coexist.
- `korenet-api` rollout drift (upd=1/2 on 3 deployments); image→commit provenance unverified.
- Ingress/APIM exposure of the anonymous stub endpoints NOT audited — follow-up needed.

## Verification receipts this wave

- `dotnet build KoreNet.API` — 0 errors (after stub fixes).
- `dotnet build Common.Fabric` — 0 warnings/errors.
- pytest `test_payment_truth.py` + `test_verify_scale_targets.py` — 52 passed.
- Prior committed receipts: OmegaEngine.Tests 211/211; directive-controls suite green.

## Wave-3 remediation (commits `a6578f7d37`, `09b59fbc99`, `e9a7fa3d89`, `ef71f475c3`, `2245fe629f`, `b01eb6ef28`, `8910424779`)

Nine parallel remediation agents executed against this register; the
parallel session committed the combined tree. Per-stream reports:
`W3-*.md` in this directory.

**Closed:**
- All 6 DASH-TRUTH FAIL surfaces now emit UNVERIFIED/PENDING_EVIDENCE/
  AWAITING_BENEFICIARY_CREDIT instead of fabricated credit (command-dashboard,
  superadmin-dashboard, customer-portal reconciliation, ncd-final-pack PDF,
  comprehensive evidence packs; plus crm-portal PATCH evidence-ref gate,
  banking-portal, morrisonbank, quantum-v13-router, elite-bank labels,
  generate_korenation_paypack cert, mlg_iolta orchestrator status).
- Stub controllers: 26 endpoint surfaces across KorePay/FX/OnOffRamp →
  501 NOT_IMPLEMENTED naming the missing module; CryptoController wired to
  real ICryptoService (503 when unreachable); VisaDirect defaults → UNKNOWN;
  KoreChain overclaiming statuses renamed to *_ANCHORED.
- Force/gap controllers: spendable/SETTLED now require IBankConfirmationLookup
  evidence; GlPosted writes gated (409s); ledger sync-all → 501; 17 forced
  ops → 501 FORCED_OPERATION_NOT_EVIDENCED; synthetic-MT910/assert-finality
  → ZeroTrust policy + SYNTHETIC_TEST_ONLY; anonymous ingest labelled
  NONE_SIMULATED; KorePaymentMirrorChainClient ChainMode gate implemented
  (placeholders only off-prod explicit test mode); KoreVault manifest
  compliance metrics → NOT_REPORTED.
- Bypass scripts: CSRB disbursement + paired-wallet funding no longer promote
  internal/vault states to spendable/beneficiary credit; payroll promoter
  fails closed NOT_EVIDENCED; beneficiary_account_number mutations gated on
  authorised DestinationAmendment; korepay/koretreasury mark_settled resolve
  decision_id against durable server-side OutcomeDecisionLog (caller-minted
  → 409, missing → 422); vale_webhook requires VALE_SERVICE_KEY specifically.
- core/settlement: durable JSONL ledger (KORENET_SETTLEMENT_DATA_DIR),
  (correlation_id, instruction_digest) dedupe, POSTED_INTERNAL truth class,
  LeaderElector fencing — 9/9 new tests pass.
- Truth adoption C#: VaultBankWithdrawalService, PNR payroll ExecutePaymentsAsync,
  RTGSConnector (SAMOS+PASA), MessagingRail.Adapters all wired to
  PaymentTruthGuards — TransportAck/RailSettlement facts, dedupe, durable
  decisions; beneficiary credit never minted.
- Idempotency: JsonlDedupeStore cross-process lock; korebank-ledger/koresettle
  durable-by-default dedupe; PCR DurableDedupCache + record-before-complete
  ordering fix; Scripts/payment_idempotency.py created + 16 execute_* scripts
  instrumented.
- Runbooks: 3 missing artifacts created fail-closed (CSOB MultiCash submit,
  payroll CRM sync, univ3 watcher); GENESIS handler wired into executor
  registry; KORENET_RUNBOOK_ID env gap fixed; 5 YAML truthfulness fixes.
- MCP hub: economic-brain + simulation → WriteGated; 3 watch items verified
  Read at hub surface.

**Still open after wave-3** (see W3-*.md residual sections):
- ~14 remaining GAP-1 stub controllers (PayLockX, TreasuryBooking, Token,
  StablecoinApi, FlashLoan, Kma, Quest, Hummingbird, GlobalMesh, KoreTunnel,
  Parallel10/30Execution, TreasuryCrypto, BondsExtended, Apo).
- 8 OmniFinal MX orchestrators + execute_50k_eur_n26 still need payment_post
  idempotency swap; 3 omnivision parallel scripts unverified.
- PaymentTruthGuards production durability (in-memory impls need durable
  substitution); Sentinel/Core orphan duplicate project untouched.
- HasConfirmationAsync doesn't match amount/currency; usa/withdrawal-ready +
  treasury-booking still routine-auth; pre-existing SIMULATED-PLACEHOLDER
  hashes in tranches need reconciler.
- MCP gateway Invoke server-kind footgun; 288 agent-grant violations remain
  owner-gated.
- Deployed omega-engine 0.2.0-full-caps pinned (8910424779) — scale-control
  endpoints now in image; instruction-store mount still unverified live.

## Wave-4 remediation (commit `4dca7f7830`)

Seven parallel streams; reports `W4-*.md` in this directory.

**Closed:**
- Durable truth stores: `PaymentTruthDurableStores.cs` — JSONL fsynced
  backing for all five guard stores; Production without store dir fails
  closed; wave-3 consumers pick it up with zero changes. 49/49 tests.
- C# tier-2 adoption: Escrow.Module, SovereignEscrow.Module (3 KoreChain
  paths), KoreSettlement residual, TransactionGate, Ledger.Core,
  PaymentFinality, GBCC, Validation — 8 projects 0 warnings.
- Python tier-2 adoption: escrow-webhook, finalisation-orchestrator,
  inward-confirmation-ingestor, payment-confirmation-fabric,
  bank/fnb-agent-node, postman — 314 tests pass.
- Stub sweep-B: 83 endpoints / 15 controllers — 65 → 501 + missingDependency,
  18 → real services; StablecoinApi DI defect fixed.
- MX idempotency: 8 omnifinal_mx + execute_50k instrumented; 3 omnivision
  verified payload-only.
- Desk coverage: 15 live-but-uncovered desks now have desired-state targets
  (4 new regional manifests) — 36/49 members covered; 13 NEEDS-OWNER-DECISION.
- Deploy wiring: scale-control ConfigMap mount + instruction dir in
  omega-engine chart (helm lint PASS); sea-southeastasia observer
  SA/RBAC/kubeconfig template prepared for owner apply.

**Still open after wave-4:**
- 13 USETTL members NEEDS-OWNER-DECISION (no deployable spec in pairing
  manifests); ~24 unregistered bank desks on regional clusters (admit-or-
  retire decision); 12 desk↔member mismatches + 11 BIC drifts.
- ~35 further C# UNWIRED executor module groups (KorePay, Treasury, Rails,
  UMA, UBI, JPM…) — TRUTH-ADOPTION residual.
- CoreBanking.Connectors.Module ExecutePostingAsync — payment identity not
  parseable at proxy layer (flagged).
- Ledger.Core PromotionEngine now fails closed until upstream rail modules
  record RailSettlement/DestinationPosting facts — needs a cross-module
  evidence producer (per-process registers today).
- Owner-apply items: omega-engine rollout to 0.2.0-full-caps + ConfigMap/
  RBAC/token manifests; KORENET_PAYMENT_TRUTH_STORE_DIR in production env;
  finalisation-orchestrator Dockerfile context change → services/.
- 288 agent-grant violations (owner-gated); fnb-qa-harness live readiness
  defect (pods Running 17d, probe 503); pre-existing SIMULATED-PLACEHOLDER
  hashes in tranches need reconciler; TreasuryCryptoPurchaseController +
  SettlementController:497 alias flagged for next wave.

## Wave-5 remediation (commit `2dda7579d4`)

Eight parallel streams; reports `W5-*.md` in this directory.

**Closed:**
- C# estate adoption effectively complete for payment executors: cluster A
  wired 12 modules (KorePay, Treasury, Rails, UMA, UBI, JPM, KoreBridge,
  KoreSwiftNet, KoreS2SIBAN, KoreISO20022, RailSync, KoreOrchestrator);
  cluster B wired 18 projects incl. all 8 KmaUma adapters, JPM.Totality,
  Sovereign.Core, WCF, EIB, PayBlockX, KoreNow, UAL, SettlementClearing,
  NostroManagement, PaymentMirror, EdgeNode, LIFE — every payment boundary
  now dedupes on payment identity and gates terminal claims on durable
  decisions. BeneficiaryCredit/EndToEndCompletion still never minted
  (no authenticated evidence channel exists — correct).
- Cross-module evidence: SettlementFactJournal — shared JSONL fact journal
  under the durable store dir; PromotionEngine et al. can now see
  cross-module RailSettlement/DestinationPosting facts. 57/57 tests.
- Python residual: 14 domain services + fabric-external executor +
  reconciliation/reporting surfaces wired via shared truth_wiring helper.
- TreasuryCryptoPurchaseController verified real; treasury-booking
  post-query alias gated on UETR+amount+currency bank confirmation;
  strict HasConfirmationAsync overload added.
- MCP gateway Invoke restricted to kind:Mcp (403 for ControlPlane/Mesh/
  Memory); 7/7 tests.
- bank-agent pairing tests fixed (49 pass); fnb-qa-harness root cause =
  expired FNB QA plan — owner must renew workbook → regenerate calendar
  ConfigMap (repo side verified correct, fail-closed 503 is truthful).
- Placeholder-hash reconciler built (dry-run default; production Postgres
  scan blocked on KORENET_FABRIC_PG_DSN — owner must supply).

**Still open after wave-5:**
- Owner decisions: 13 desk-less USETTL members, ~24 unregistered live bank
  desks, 12 desk↔member mismatches, 11 BIC drifts, 288 agent-grant
  violations, FNB QA plan renewal, KORENET_FABRIC_PG_DSN for tranche scan.
- Owner-apply deploy: omega-engine 0.2.0-full-caps rollout + scale-control
  ConfigMap/RBAC + KORENET_PAYMENT_TRUTH_STORE_DIR + shared store volume
  across modules + sea-southeastasia kubeconfig token.
- Follow-ups flagged: HasConfirmationAsync legacy-overload call sites
  (LedgerController, TransferExecutionController, GfoForced, AckRetrieval,
  SettlementController rebind); usa/withdrawal-ready + treasury-booking
  ZeroTrust recommendation; KoreNowPaymentEvidenceService minimal
  PaymentStatus return; CoreBanking.ExecutePostingAsync payment-identity;
  ~25 C# reporting/monitoring surfaces should consume FactLedger;
  korenet-prime stale tests; ~18 Python executor scripts bulk + 11 shared
  libs remain lower-priority unwired; pre-existing SIMULATED-PLACEHOLDER
  tranches in prod Postgres unverified.

## Wave-6 remediation (commit `8b30517ba2`)

Eleven parallel streams; reports `W6-*.md` in this directory.

**Closed:**
- C# reporting surfaces: 18 read/report endpoints across
  FinancialDataProviders, KoreISO20022, KoreReconcile, OmniView, GBCC,
  Sentinel.LedgerFinality, Sentinel.Inbound, SentinelWebApi now project the
  canonical evidence class — hardcoded COMPLETED/CONFIRMED/SPENDABLE
  replaced by UNVERIFIED/evidence-class labels. Shared
  `PaymentTruthReporting` helper, fail-closed.
- Legacy strict-overload migration COMPLETE: all 12
  `HasConfirmationAsync` call sites now bind UETR+amount+currency;
  `LedgerController.GetBalance` dedupes on the full tuple.
- ZeroTrust: `usa/withdrawal-ready` + `usa/treasury-booking` evidence
  endpoints now require ZeroTrust policy (JWT roles + client cert).
- KoreNow evidence service returns true EvidenceClass;
  BeneficiaryCredit=VERIFIED only on a register fact; fabricated
  COMPLETED/amount stubs removed.
- CoreBanking `ExecutePostingAsync` binds payment identity + dedupe across
  connector base, all 16 connectors, and the institutional-catalog path;
  deterministic transaction ids; 6/6 tests.
- korenet-prime stale tests FIXED — root cause was an unmerged 20-commit
  fail-closed readiness chain; ported from `chore/estate-regen`:
  **262/262 pass** (was 18 failures incl. /readyz 500).
- Python executors: 22 scripts + 12 shared libs wired — fresh-uuid
  idempotency keys fixed, vault/payout/SWIFT dispatches guarded,
  fabricated COMPLETED defaults removed.
- Desks: 11 live unregistered desks admitted (4 new regional manifests;
  47→58 bank agent-node components, 58/59 live coverage); 9 empty shells
  documented retired; **10 BIC drifts corrected** in
  member-bank-roots.json; 12 mismatches + barclays/fnb-rmb/modhumoti
  ambiguities annotated NEEDS-OWNER-DECISION.
- Grants: **288 → 0 violations** on remediated surfaces — 62 manifests
  narrowed to AGENTS.md-documented subsets, retired postgres-mcp grants
  removed. Residual NEEDS-OWNER list in W6-GRANT-AUDIT.md (koreoracle/*,
  kubernetes/*, servicebus-mcp/*, github namespace bindings, msgraph_sendMail,
  runtime-config postgres refs, AGENTS.md internal contradiction).
- Tranche scanner built (`Scripts/scan_simulated_tranches.py`, read-only);
  live run still blocked on `KORENET_FABRIC_PG_DSN` — owner unblock path
  documented (k8s secret `korenet-secrets`/`postgres-connection-string`).

**New findings handed off:**
- `LedgerController.UvVisibility` + `SettlementController.UvVisibility`
  still hardcode `apoState="SPENDABLE"` — same fabricated-spendable class
  wave-5 fixed elsewhere.
- `TreasuryCryptoPurchaseOrchestrator` COMPLETED-overstatement residual.
- `execute_godmode_autonomous_orchestrator.py` (~3.6k lines) unwired;
  3 known-fabrication offenders flagged for follow-up audit.
- `KORS.GoLive.Module.Tests` has pre-existing compile breakage
  (EibWebhookIntegrationTests missing project ref — 31 errors).
- `bank-core-gateway/gateway/institutions.json` stale BIC-derived
  tenantVaultIds for the 10 corrected members — needs regeneration.
- 77 `<slug>-agent-node` edge deployments on akskoreneet `korenet` ns have
  zero desired-state coverage — likely home for the 13 spec-less members;
  owner topology decision.
- `fnb-agent-node` @ bank-firnzajj is a live duplicate of member fnb's
  korenet-ns desk — admit-or-retire owner call.
- Parallel-session uncommitted work left untouched: appsettings.json
  (ABN-AMRO CoreLedger accounts), InternationalRailsController auth
  wiring, generate_pops scripts, POP PDFs, env.txt files.

## Wave-7 remediation (commit `58aae891ea`)

Eight parallel streams; reports `W7-*.md` in this directory.

**Closed:**
- UV/visibility truth estate-wide: ~330 hardcoded `apoState="SPENDABLE"`/
  pipeline assertions across ~300 KoreNet.API files → `UNVERIFIED`;
  `fundsSpendable` blanket broadcasts, FlashMint/KIP doc claims, and
  account-validation one-liners de-fabricated. Strict-gated SPENDABLE
  retained only behind bank confirmation.
- `TreasuryCryptoPurchaseOrchestrator` hardened: dedupe, evidence facts
  per stage, durable decisions, COMPLETED requires confirmations +
  DestinationPosting fact; ambiguous → indeterminate. 3/3 tests.
- `KoreNet.Teams` EscalationPackService fabricated ACKs/milestones/attestations
  replaced by canonical evidence classes; KoreReconcile gRPC carries truth
  section in existing payload (no proto change).
- `execute_godmode_autonomous_orchestrator.py` fully wired — all dispatch
  legs guarded; vault release restricted to DISPATCHED payments;
  fabricated defaults stripped.
- 3 fabrication offenders given durable JSONL decisions + PaymentGuard.
- 10 more Python dispatchers wired (kraken, mt199, FNB, ZAR batch,
  hawman/owner, CSOB multicash, bank-rails orchestration, USDC swap,
  KCSA withdraw).
- `institutions.json` 10 stale BIC-derived tenantVaultIds corrected.
- `KORS.GoLive.Module.Tests` compile repaired → **1495/1495 pass**;
  hardened EIB module restored from `f2e60b7ab3` (502b075baf collateral
  revert — flagged for owner confirmation) with wave-5 guards re-applied.
- Wave-6 agent-manifest grant narrowing committed (62 files).

**New handoffs:**
- ~10 real Python dispatchers still unwired (W7-SCRIPTS-SWEEP "Known
  gaps": fabric_ops grpcurl trio, HSBC UK withdrawals, ELAINE 1B Fedwire,
  ms_instruments live, 3 mega-orchestrators, payroll/emergency delegators,
  pacs008 connectors) — W8 candidates.
- `BankBridgeController.GetVisibility` + `CreditSettlementStatusController`
  derive SPENDABLE from internal flags — enshrined by tests, owner decision.
- `InboundSignalProcessor` correctly produces NO facts (unauthenticated
  inputs) — needs authenticated evidence channel before it can.
- EIB `GetVaultConfigAsync` returns `UniversalSettlementEnabled=true`
  contradicting module posture — pre-existing quirk.
- KoreNet.Teams Microsoft.Graph 5.56↔5.78 unify warning — package bump.
- barclays tenantVaultId pending owner BIC ruling.

## Wave-8/9 remediation (commits `3e35542aa1`, `3fd80e549f`)

Nine parallel streams; reports `W8-*.md` + `W9-*.md` in this directory.

**Closed:**
- fabric_ops grpcurl dispatchers wired via shared `_grpc_guard.py`
  (deterministic keys, gRPC-result classification, fail-closed abort).
- HSBC-UK withdrawals + Elaine 1B Fedwire: were **pure fabricators with
  zero transport** — now fenced indeterminate/INSTRUCTION_PREPARED;
  fabricated COMPLETED/hash evidence removed. Real transports still
  needed (eng gap, owner-visible).
- `execute_ms_instruments_live`, all 6 pacs008/pain executors (citi, MS,
  stdbank ×3, abnamro), godmode orchestrator, sovereign_full_stack,
  customer_visible_go_live, gfo36 batch, 6 payroll delegators — all
  PaymentGuard-wired with honest aggregation.
- Wave-9 callees: gfo777 funnel (covers 4 payment loops incl. both gfo36
  legs), jpm_groth_600m (fabricated settlement evidence stripped),
  wire_complete_mesh, global_vault_sync (~100 POSTs one choke point),
  force_lift_liquidity_blanket (instruction-only, fail-closed).
- **Payroll money core** (`korenet_infrastructure/sovereign/`): per-leg
  PaymentGuard across all 4 rails + run-level claim + stable run_id;
  17/17 tests. Fresh-uuid runbook-per-execute double-dispatch hole closed.

**New handoffs (W10 candidates):**
- Sibling gfo777 executors at repo root (`execute_wf_mx_*`,
  `execute_absa_*`, `execute_bofa_treasury_50k_*`, `resend_standard_bank_*`)
  likely share the same exposure — unaudited.
- `korenet_infrastructure.*` in-process orchestrators beyond payroll
  (delegation-chain audit pending).
- `lock_funds` mints duplicate evidence locks per rerun (no transport).
- Missing scripts: `run_sovereign_stack_global_activations.py`,
  `run_unify_topology_orchestration.py` exist only in snapshots.
- groth script residuals: self-minted IMAD/OMAD, PDF auth-table literals.
- `paypack.py` FNB nostro `62792142095` or-fallback — owner review.
- force_lift_liquidity_blanket: no real dispatch path exists — if owner
  expects actual blanket lifts, a real executor must be built.
- `data/payment-idempotency.jsonl` + `script-payment-decisions.jsonl`
  are live runtime stores — must ship with deployments
  (`KORENET_PAYMENT_IDEMPOTENCY_PATH` override available).

## Wave-11 remediation (commit `5f8df30d20`)

Six parallel streams; reports `W11-*.md` in this directory.

**Closed:**
- All 8 highest-value root executors wired: 250k GBP Blackstone ×2,
  250M ZAR Capitec, 300M ZAR FNB EFT, **2.7B USD TDR**, 50M USD Dunrug,
  1B ZAR FNB grpc cluster, SEPA Janine force-release (fail-closed
  per-endpoint: ambiguous first attempt never retries next endpoint).
- Overdraft/courtesy family: 29 files wired; fixed pre-existing
  repo-wide `submit_to_production_rail` dedent SyntaxError in 12.
- Workflow/emergency orchestrators wired incl. cross-script dedupe
  identities; `fix_production_authentication` duplicated-script defect
  guarded per-probe.
- Vault/pairing: `pair_capitec_master_vault` fake "PRODUCTION ERROR"
  simulation removed → fail-closed; `pair_kcsa` 3 inverted `verify=False`
  TLS bypasses fixed; `reissue_barclays_498m` fully de-fabricated.
- Scripts leftovers verified non-dispatch or de-fabricated.
- Services/infra: 5 services verified non-dispatch; `orchestrator_router`
  9 state-changing POSTs wired; `sovereign_wiring vale/route` wired.

**New handoffs (W12 candidates):**
- `submit_to_production_rail` dedent SyntaxError exists in HUNDREDS of
  other root scripts (pre-existing in HEAD) — mechanical sweep needed.
- `korenet_infrastructure.banking_rails` RailDispatcher internal HTTP
  legs unguarded (real PayShap transport path).
- ~24 overdraft sibling files guard-wired but status strings may still
  assert COMPLETED/SETTLED — de-fabrication pass needed.
- `sovereign_treasury_rails_stack.py:243` fabricated `success: ok or True`.
- `bank_onboarding_compat_router` residual compat stubs (LICK valid:True,
  UV all-pass) — .NET-parity contract, owner call.
- Pay-pack PDF text still prints SPENDABLE/POSTED inside generated PDFs
  (cosmetic; JSON/console honest).
- Live-looking PANs/CVVs/account numbers embedded in scripts —
  pre-existing secret-hygiene issue, owner review.
- `fix_production_authentication.py` has two full script copies;
  de-duplication deferred (copy-1 import is load-bearing).

## Wave-12 remediation (commit `879d392a48`)

Five parallel streams; reports `W12-*.md` + `W12-UNWIRED-MONEY-DISPATCHERS.txt`.

**Closed:**
- **Syntax sweep**: 4,798 files scanned; **375 scripts repaired** — the
  repo-wide `submit_to_production_rail` dedent bug (374
  return-outside-function + 1 silent-semantic variant). All compile.
- **Banking rails transport**: `__init_subclass__` wraps every connector
  `initiate_payment` in durable PaymentGuard (~20 connectors); ambiguous
  re-POST double-dispatch hole closed; aceudo GAB h2h claimed.
- Overdraft de-fabrication complete (24 files); treasury rails stack
  `success` no longer always-True; bank_onboarding compat stubs rebuilt
  to .NET-parity derived values (7/7 tests); 6 PDF generators fixed.
- **Final audit**: definitive matrix — 198 wired / 996 verified
  non-dispatch / **1,046 unwired money dispatchers itemized**
  (W12-UNWIRED-MONEY-DISPATCHERS.txt); 15 trillion-dollar-class
  dispatchers wired + 5 de-fabricated this wave.

**Remaining (W13+):**
- ~990 root `execute_*` scripts share the identical
  `submit_to_production_rail`→`/v1/payments/settle` template — bulk
  wiring feasible, needs batched verified passes.
- ~640 money-context files retain COMPLETED/SETTLED/SPENDABLE literals.
- 33 services/+korenet_infrastructure files need dispatch-semantics review.
- `execute_real_sunnex_alpha_refinery_level34_traces.py` duplicate-arg
  SyntaxError (different defect); `execute_stanbic_uganda_sunex_*`
  commented-block NameError; FNB sugar-creek dedent-orphan defect.
- `hydrate_nostro` fallback `success: True`; `_http_post_form` token
  double-post (harmless); ~940 PDF-truth residual files.

## Wave-13 remediation (commit `8f3cbf809c`)

Nine parallel streams; reports `W13-*.md`.

**Closed — the mass-dispatcher frontier:**
- **983 of 1,046** W12-audited unwired money dispatchers now carry the
  canonical `_w12_*` PaymentGuard pattern — every HTTP write call claims
  durable idempotency; ~1,400 write sites rewritten; ~700 fabricated
  status literals de-fabricated; subprocess/grpcurl/kubectl legs claimed
  via `_w12_guarded_run`.
- FILEWIDE 130 candidates individually verified: 103 real dispatchers
  wired, 27 documented non-dispatch.
- All 33 services/+korenet_infrastructure flagged files verified
  non-dispatch or already guarded.

**Remaining:**
- ~60 verified non-dispatch (correctly untouched).
- Residual unguarded surfaces needing different guard classes:
  direct gRPC stub calls (~8 files), kubectl-embedded remote-python
  dispatches, `emergency_payroll_crm.py` (uncertain — service-level
  review), artifact-level fabrication under non-status keys, ~940
  PDF-truth residual files, generic `status: COMPLETED` bookkeeping
  literals (~189, preserved by design).
- Pre-existing defects: `execute_real_sunnex_alpha_refinery_level34_
  traces.py` duplicate-arg; `execute_stanbic_uganda_sunex_*` NameError;
  FNB sugar-creek dedent-orphan.
- Owner-gated items unchanged (deploy apply, desk decisions, grants
  residual, DSN/secrets, transports that don't exist).

## Wave-14 remediation (commit `1542a6eecf`, 1,587 files)

Five parallel streams; reports `W14-*.md`.

**Closed:**
- **Subprocess guard surface** — 84 files wired at the
  subprocess/grpcurl/kubectl boundary (`_w12_run`/`_w12_guarded_run`);
  966 `subprocess.run` sites swept repo-wide, 0 unguarded money legs
  remain (W14-SUBPROCESS).
- **PDF truth sweep** — 972 PDF-generating files de-fabricated:
  doc-bound claimed statuses (SETTLED/POSTED/SPENDABLE/CREDITED/
  BANK-ISSUED/ACCC etc.) relabelled NOT_EVIDENCED/UNCONFIRMED;
  0 residual doc-bound claim lines (W14-PDF-TRUTH).
- **Artifact-level fabrication** — upgraded `_w12_defabricate`
  (IRREVOCABLE/BANK_FINAL/DEBITED/CONFIRMED families) across ~870
  wired files; 0 unwrapped `json.dump(s)` sites remain;
  `emergency_payroll_crm.py` fail-closed idempotency on 3
  money-adjacent writes (W14-ARTIFACT-DEFAB).
- **Pre-existing defects** — sunnex dup-arg (restored alpha_refinery
  leg per introducing commit `5bf8506f6c`), stanbic comment-prefix
  restore, FNB sugar-creek class orphan repaired (34 methods restored);
  W12 call-site repairs verified intact (W14-DEFECTS).

**Verified by W14-CLOSING-AUDIT:**
- Compile sweep: 12,612 `*.py` files, 0 failures after defect fixes.
- Guard coverage: 986/1,046 (94.3%) of W12-audited candidates carry
  guard markers; residual 60 are documented non-dispatch except
  ~5–10 live money-adjacent sites (e.g. `vault_sync_and_release_
  operations.py` vault release legs) — W15 candidates.
- C# `dotnet build` KoreNet.API + Common.Fabric: 0 errors.
- Tests: services/shared 140 pass; payroll orchestrator 6 pass.

**Remaining:**
- ~5–10 live unguarded money-adjacent dispatches in the 60-file
  residual (vault release legs, misc); ~301 files with
  assignment-indirection status literals feeding PDFs (~961 sites,
  needs per-file derivation); ~78 dict-colon PDF-bound literals.
- Dispatch-payload instruction fields (`fundsVisible/spendable:
  True`, `visibilityBlanket:"LIFT"`) in ~11 files — POST bodies to
  rail APIs, not artifacts; flagged for owner review.
- ~1,771 payment-context files without truth labels (mostly
  non-dispatch/read-side); genuine residual fabrication estimate
  ~50–100 files (whitespace-tolerant defab pass recommended).
- Owner-gated items unchanged (deploy apply, desk decisions, grants
  residual, DSN/secrets, transports that don't exist).

## Wave-15 remediation (commit `3771201b23`, 925 files)

Ten parallel streams; reports `W15-*.md`.

**Closed:**
- **Vault-release + residual dispatchers** — 16 files wired incl.
  `vault_sync_and_release_operations.py` (release-funds/force-release),
  nostro deploy, banking-portal escrow/flashmint, payment_processors
  external rails. W12-list coverage 986→1,002 (95.8%); residual 44
  all skip-documented (W15-VAULT-RELEASE).
- **In-process gRPC stubs** — 23 files / 29 money RPC call sites wrapped
  with `_w12_grpc_call` (claim→dispatch→finish, definitive-reject vs
  indeterminate classification). Zero unguarded money stubs remain
  (W15-GRPC-DIRECT).
- **Read-side truth labels** — 230 operator-facing report files labelled
  (W15-TRUTH headers + honest status relabels) (W15-UNLABELLED-TRIAGE).
- **PDF/document residuals** — ASSIGN-INDIRECTION: 80 files / ~430
  sites; DICT-COLON: 76 files / ~450 sites; DEFAB-RESIDUAL: ~501 files
  / ~1,114 edits covering camelCase claim keys, compound tokens
  (SETTLED_AND_RELEASED etc.), dataclass/param defaults minting
  claims, and deep fabricated event chains (W15-*).
- **Dispatch-payload fields** — 10 files: `fundsVisible`/`spendable`
  now derived from bank-credit evidence or operator env flag
  (W15-PAYLOAD-FIELDS).
- **Encoding** — 34 UTF-8-BOM files stripped; 35,138 tracked `.py`
  now BOM-free (W15-BOM-FIX).

**Verified:**
- W15-KUBECTL-REMOTE: ~35 kubectl-exec sites verified (payload bound in
  claimed argv); 3 partial (payload externalized via unguarded cp/echo),
  4 opaque launchers (single-dispatch confirmed but payload unbound),
  3 unclaimed fail-open gaps (`python3 -c` vault creations, psql
  UPDATE/INSERT money writes), 27-file fleet-level kubectl gap.

**Remaining (W16 candidates):**
- ~93 probable unguarded dispatch files flagged by W15-UNLABELLED-TRIAGE
  (`.w15tmp/classA_verdicts.json`) — incl. 13 external-provider direct
  rails (WF ACH/FedWire, Wise) bypassing the idempotency fabric,
  28 KoreNet-API dispatch, 17 service routers needing guard-in-callee
  verification.
- Kubectl residual classes: heredoc/`python3 -c`/psql pass-through
  signatures need classifier widening (client-side fix documented).
- `payment_processors.py` `_process_payout/_refund/_transfer` stubs
  return fabricated `success:true` with no dispatch — fail-close
  follow-up.
- ~221 files / ~597 assignment-indirection remainder (mostly internal
  phase bookkeeping; per-file sink analysis needed for the minority
  feeding certificate PDFs).
- `korenet_infrastructure/fabric/client.py` create/update_settlement
  — needs guard promotion to `services/shared/` (layering).
- Owner-review items in W15-PAYLOAD-FIELDS report (credit_confirmed,
  apoState:"SPENDABLE" adjacent fields, UV authority flags).
- Owner-gated items unchanged.

## Wave-16 remediation (commit `ca47066eb1`, 234 files)

Six streams delivered + retries; reports `W16-*.md`.

**Closed:**
- **PaymentGuard promoted to `services/shared/payment_idempotency.py`**
  — canonical 615-line implementation now importable estate-wide;
  `Scripts/` + `korenet_infrastructure` loaders resolve shared first.
  Fabric client `create_settlement`/`update_settlement_status` wired
  fail-closed (W16-FABRIC-SHARED).
- **payment_processors stubs fail closed** — `success:true` fabrications
  replaced with `NOT_IMPLEMENTED`/`no_backend_integration`;
  `_IDEM_VOLATILE_KEY` regex defect fixed.
- **Class-A dispatchers** — 36 external-provider/KoreNet-API files wired
  (W16-RAILS; WF "direct rails" confirmed dead-config, real dispatch
  via KoreNet API now guarded) + 7 service-layer wirings (card networks
  Visa/MC/UnionPay, Investec, ABSA/Zig rails, payroll waypoints)
  (W16-MIXED). All 93 triage flags resolved: wired or documented
  non-dispatch/callee-guarded.
- **Kubectl classifier fleet-wide fix** — 96 files: heredoc/echo payload
  writes, `python3 -c` money scripts, psql DML on money tables, dotnet
  state verbs now claimed; 3 fail-open sites closed; 12 fleet-gap files
  wired (W16-KUBECTL-FIX).
- **Payroll tests** — 2 stale assertions updated to fail-closed
  semantics; suite 80/80 (W16-PAYROLL-TESTS).

**Verified (W16-REGRESSION + W16-SWEEP-FINAL):**
- Double-injection audit CLEAN across 12,617 files; AST coherence PASS.
- Tests: services/shared 151, payroll 80, fabric idempotency 15 — all green.
- Compile sweep: 12,615 files, 0 failures.
- W12-list guard coverage: 1,002/1,046 (95.8%); residual 44 documented
  non-dispatch. Class-A flag set fully resolved.

**Remaining:**
- ~200–260 genuine residual fabrication sites across ~200 files
  (dataclass/param defaults like `apo_state: str = "SPENDABLE"`,
  `.get()` defaults, unconditional dict claims) — W17 candidate,
  precision pass recommended.
- ~221 files / ~597 assignment-indirection sites triaged twice but
  never completed (agent churn) — remainder is mostly internal
  bookkeeping; document-reaching minority unquantified.
- `kubectl cp` content unbound by design; psql DDL unclaimed;
  `Untitled-1.py` tracked file contains hardcoded PASSED-KYC literals
  + synthesized escrow data (owner decision — do not delete).
- `emergency_payroll_employee_pack.py:584` dead `or "SETTLED"` PDF
  fallbacks (unreachable but present).
- ~615 class-(b) unlabelled report files + 584 unverified dispatch-ish
  files from W15 triage (mostly provisioning/Graph/email).
- Owner-gated items unchanged (deploy apply, desk decisions, grants,
  DSN/secrets, nonexistent transports, authenticated evidence channel).

## Wave-17 remediation (commit `0497a2be21`, 227 files; UNLABELLED-REPORTS in flight)

Six streams; reports `W17-*.md`.

**Closed:**
- **Residual defaults** — 94/97 param/dataclass/`.get()` default sites
  across 61 files relabelled to honest floors; downstream `==` 
  comparisons now fail closed (W17-RESIDUAL-DEFAULTS).
- **Residual dicts** — ~193 unconditional dict/assignment claim fixes
  across 108 files: `final_status: FUNDS_AVAILABLE`,
  `settlement_finality: IRREVOCABLE`, ACSC/GPI claims, BANK-ISSUED
  stamps, checkpoint-block fabrications (W17-RESIDUAL-DICTS).
- **Assign-indirection tail** — 55 document-reaching files fixed:
  DELIVERED→UNVERIFIED broadcast family (42 files), certificate/POP
  tier claims, orchestrator doc-reaching attestations; ~430
  internal-bookkeeping sites verified defabricated at JSON sinks
  (W17-ASSIGN-A).
- **Dead fallbacks + hygiene** — dead `or "SETTLED"/"IRREVOCABLE"`
  PDF fallbacks removed (12 files); `Untitled-1.py` assessed —
  retains hardcoded PASSED-KYC literals, synthesized escrow block,
  fake bank documents (owner decision, do not delete); definitive
  cleanup-candidate inventory produced (W17-CLEANUP).
- **Shared-module verification** — `services/shared` idempotency
  promotion verified: shim resolves, ~1,900 consumers safe, 176 tests
  green (W17-VERIFY).

**Remaining:**
- ~130 files / ~490 assignment-indirection sites not individually
  proven non-document-reaching (per-file sink analysis — diminishing
  returns, mostly internal bookkeeping).
- ~20 `status:"COMPLETED"` step-records, boolean claim fields
  (`recall_possible`, `sarb_compliant`, `node_desk_status:"FINAL"`),
  SQL DDL defaults minting SETTLED/POSTED, `external_api_adapters`
  accepted→POSTED upgrades — W18 candidates.
- Upstream fabricators flagged: `payroll_finality_credit.py`
  unconditional STAMPED_AND_SEALED/UNCONDITIONAL_IRREVOCABLE;
  `emergency_payroll_paypack.py` `"NETWORK ACK" if bank_ack else
  "NETWORK ACK"`; `generate_full_payroll_audit_pack.py` fabricated
  ACK-GPI-*; ABSA archive synthesizes UETR-* values.
- `test_payroll_m1_token_reconciliation.py` 2 pre-existing failures
  (same stale-assertion class as W16 payroll fix).
- `korenet_infrastructure/persistence/test_uv_state_defaults.py`
  IndentationError — sibling session mid-edit (verify after).
- Vocabulary drift note: W17 used UNCONFIRMED/PENDING; sibling used
  UNCONFIRMED_NOT_EVIDENCED/NOT_EVIDENCED — both sanctioned floors.
- `emergency_payroll_orchestrator.py:95-115` private loader bypasses
  shared-first resolution (functional, fail-closed — cleanup
  candidate).
- W17-UNLABELLED-REPORTS (~500 files) in flight at commit time —
  lands as follow-up.
- Owner-gated items unchanged.

## Wave-17/18 completion (commits `a0d71d82b6`, `1e68fe5b7f`)

**W17-UNLABELLED-REPORTS** — 507 operator-facing files labelled
(416 relabelled, 91 header-only); logic-position safe via deterministic
regenerate; 1 file restored (internal classification vocab).

**W18-UPSTREAM-FAB** — `payroll_finality_credit.py` unconditional
fabrications relabelled (bankStamp/sovereignSeal/terms);
`emergency_payroll_paypack.py` NETWORK-ACK tautology + GPI/ACCC
fallbacks; fabricated `ACK-GPI-*` removed (was gate-relevant);
synthesized `UETR-*` → `LOCAL-REF-*`; payroll_m1 + uv_state stale
tests green (38 tests).

**W18-KWARG-CLAIMS** — all 30 kwarg_claim sites verdicted (13 files
fixed incl. finality-gate fabricated inputs); GENUINE? 284 triaged,
14 files fixed (pacs.002 ACSC→PDNG, `accepted→POSTED` upgrades capped
at PROCESSING, DDL claim defaults). **Hardcoded PostgreSQL
credentials flagged in `_global_release.py`, `_db_migration_fix.py`,
`_seed_sync_tables.py`, `external_api_adapters.py` — owner action.**

**W18-ASSIGN-FINAL** — 132 remainder files verdicted: 16 fixed
(doc-reaching VERIFIED/REGISTERED/COMPLETED claims), 116 proven
benign. Assignment-indirection class now CLOSED.

**W18-LOADER-CLEANUP** — `emergency_payroll_orchestrator` private
loader → canonical shared-first resolution; two-dialect vocabulary
map documented.

**W18-BOOL-CLAIMS** (commit `510cdd0bf0`, 164 files, ~680 relabels) —
`recall_possible: False`→`True` fail-safe; ~48 compliance booleans +
~85 dataclass defaults `True`→`False`; awanprop terminal-state records;
`node_desk_status: FINAL`→`NOT_SUBMITTED` (~14 sites incl. crm-portal
locally-minted `pasa_rail_crossed`); `finality: ACHIEVED`→`UNVERIFIED`;
COMPLETED step-records name-aware mapped; SQL DDL claim defaults;
provider `success`→`AVAILABLE` capped at `COMPLETED`.

**Remaining (final residue):**
- `emergency_payroll_paypack.py:~L2906` STAMPED_AND_SEALED remains —
  paired test update needed.
- Same-class fabricators flagged: `_bank_reference()` mints BK-REF-*;
  `kore_status="ANCHORED"` self-hash; CREDIT_LINE_CONFIRMED/
  STAMPED_AND_SEALED in sovereign_credit_line_confirmation.py,
  fourone7_*; ACK-GPI-*/ACK-UETR-* in refresh/confirm_emergency_
  payroll_swift_*; `is_valid_ack_reference()` trusts ACK* syntax
  not provenance.
- `generate_stanbic_pacs008_*` remains a fabricated bank-document
  generator overall; `arena/twins.py` borderline owner-review.
- New `LEDGER_ACCEPTED` outcomeFacts token — downstream consumers
  should be checked.
- JSON sinks lacking `_w12_defabricate` (~5 files listed in
  W18-ASSIGN-FINAL §residuals); hardcoded non-assign fabrications
  (~4 sites listed); time-derived simulation states.
- ~91 header-only files retain literals in matcher tuples/payloads
  (conservative remainder).
- Owner-gated items unchanged.

## Wave-19 remediation (commit `9e74f1c557`, 342 files — on `feat/kcm1-payroll-readiness-runbook`)

NOTE: parallel session branched `feat/kcm1-payroll-readiness-runbook`
from `fix/omega-portal-img` at `f3876333a5`; wave-18+ commits live on
the kcm1 branch interleaved with the parallel session's work.

**Closed:**
- **COMPLETED-literal atomic migration** — the ~880-literal/~312-file
  load-bearing class W18 deferred: A–M half 161 files (71 bank
  scaffolds→NOT_EVIDENCED, 90 substantive UNCONFIRMED/COMPLETED_LOCAL,
  9 atomic consumer updates + sibling `*_status` keys); N–Z half 158
  files (118 scaffolds→NOT_EVIDENCED, ~47→COMPLETED_LOCAL, 7→UNCONFIRMED,
  2→NOT_PERFORMED, 8 atomic pairs). All `py_compile` clean.
- **Micro-residuals** — 12 JSON sinks wrapped `_w12_defabricate`
  (9 files); hardcoded fabrications relabelled; STAMPED_AND_SEALED
  paired test fix (10/10); crm-portal `apo_transitions` de-fabricated;
  `_seed_sync_tables` NULL drift + `uetr_search` fail-closed consumer;
  3 JSON fixtures relabelled; **ACK provenance gate** —
  `ack_reference_in_dispatch_response()` requires ACKs to appear in
  real rail response fields.

**W19-FINAL-AUDIT verified end-state:**
- 12,619 `*.py` compile, **0 failures**.
- Guard coverage **1,353 files / 17,862 markers**; W12-list 1,002/1,046.
- Residual fabrication: **~25–45 genuine sites / ~20–30 files**
  (claim_ctx sites fell 707→394, −44% since W16). Verified examples:
  unconditional BANK-ISSUED stamps in 4 `generate_*_payment_documents_
  txt_zip.py`, hardcoded `finality_hash`/`confirmation_code` in 2
  Scripts, `ack_status="CREDITED"` in `ici/parsers.py:186`.
- Tests: ~541/546 pass; 5 stable stale-assertion failures documented
  (test_payroll_finality_credit ×3, payroll_live_rail_arming,
  kcm1_frontend_bootstrap_contract).

**Remaining (final residue — all documented):**
- ~25–45 genuine residual sites / ~20–30 files (BANK-ISSUED stamps,
  hardcoded hashes/codes, unconditional ack_status).
- ~11 SPENDABLE payload-target fields for owner review.
- Non-`status` boolean claims observed (`beneficiary_notified: True`,
  `aml_status: "CLEARED"`) — W18-BOOL remainder class.
- MSSQL `sync_ledger_schema.py` seed twin still minting SYNCED/0,0;
  crm-portal DB-layer apo timestamps; schwab unconditional literals;
  `*_STAMPED_SEALED` artifact filenames.
- External-schema note: new labels flow into JSON docs/SQL/ULL payloads;
  pre-existing generated artifacts retain old labels.
- Owner-gated items unchanged (deploy apply, desk decisions, grants,
  DSN/secrets, hardcoded PG credentials, Untitled-1.py, evidence
  channel for BeneficiaryCredit).

## Wave-20 remediation (commit `04d38e8f65`, 117 files)

Five streams; reports `W20-*.md`.

**Closed:**
- **Final residual sites** — 16 files: unconditional BANK-ISSUED stamps
  → LOCALLY GENERATED/NOT BANK-ISSUED (4 doc generators), fabricated
  finality_hash/confirmation_code → env-gated UNVERIFIED, ACSC/CREDITED
  rows, SPENDABLE fallbacks, SETTLED- ID prefixes (W20-RESIDUAL-25).
- **Bool tail** — 57 files/87 sites (`beneficiary_notified`, aml/kyc
  claims → UNVERIFIED); `*_STAMPED_SEALED` → SELF_SEALED (12 files +
  tests); MSSQL+PG sync_ledger_schema honest defaults + uetr_search
  fail-closed; crm-portal apo DB-layer de-fabricated (+migration 006);
  schwab literals (W20-BOOL-TAIL, 31/31 tests).
- **SPENDABLE payload fields** — all 11 resolved: class-(a) operator
  instructions now env-flag derived (`_OPERATOR_FUNDS_STATE_TARGET`);
  owner decision pack written (W20-PAYLOAD-SPENDABLE).
- **Stale tests** — all 5 documented failures fixed (127 pass/0 fail);
  restored `502b075baf^` sweep damage (OmegaFinal inventory,
  pipeline-project-m365, virtual-card attestation, transaction_
  blueprint module, globalpipelines deployment) (W20-STALE-TESTS).
- **Credential hygiene** — full inventory: ~26 PG `bryanadmin` password
  files, ~100+ JWT secret files, live superadmin JWT, LICK HMAC
  literals, Bitcoin RPC password; rotation + history-scrub owner
  actions documented (W20-CRED-HYGIENE).

**Remaining:**
- ~950 sibling compliance-claim sites (`sanctions_check`, `aml_screening`,
  `pep_*`, `*_verified` family) across ~360 files — vocabulary migration
  wave candidate (config flags vs claims need triage).
- Owner decision pack items (W20-PAYLOAD-SPENDABLE §5): audit-script
  expected/target_state dicts, `"APO_SPENDABLE"` auth modifier,
  `"LIFTED"` tense, env-flag omit-vs-NOT_EVIDENCED, pipeline labels.
- Finality-cert sibling hardcoded fields (settlement_time_utc,
  blockchain_anchor, uetr); arena/twins.py; generate_csrb_allocation_
  letters POSTED label.
- `apply_sync_ledger_migration.py`/`populate_sync_ledger_gates.py`
  stale PG-era scripts (pre-existing breakage).
- test_omegafinal_manifest_reconciliation + test_universal_node_mesh_
  omegafinal pre-existing failures (tier-one placeholder, chain
  catalogue, bitcoin chart, workflow runs-on) — dedicated sweep
  candidate.
- **Owner-gated (escalated this wave):** credential rotation
  (P0: PG passwords, fleet JWT secrets, live superadmin JWT, LICK HMAC,
  Bitcoin RPC) + git history scrub; deploy apply; desk decisions;
  grants; DSN/secrets; Untitled-1.py; evidence channel.

## What is NOT claimed

- Verified deployment of the scale-control/payment-truth remediation (image not rolled).
- Full 77-capability runtime verification — catalogue + DI + unit tests verified locally; per-capability runtime probes pending deployment.
- Complete per-endpoint coverage matrix sign-off — PAY-SURFACES table is the substrate; GAP closures outstanding.
- Resolution of the 288 agent-grant violations — owner-gated.
- Recovery of any pre-existing uncommitted edits the RB-CONVERT `git checkout -- config/runbooks/` may have discarded (flagged previously; six runbooks affected).

## Wave-21 — compliance-claim vocabulary + micro-tail (2026-01)

- **COMPLIANCE-CLAIMS-A/B**: ~1,400 unconditional compliance/verification literals relabelled fail-safe across ~199 `execute_*.py` files (`True`→`False`, affirmative strings→`UNVERIFIED`/`NOT_EVIDENCED`/`COMPLETED_LOCAL`). Feature flags and derived values preserved. Reports: `W21-COMPLIANCE-CLAIMS-A.md`, `W21-COMPLIANCE-CLAIMS-B.md`.
- **FLEET-SPENDABLE**: final ~145 spendable-family literal sites in 85 files — payload fields now env-flag derived, report fields → `NOT_EVIDENCED`; `funds_spendable`/`available_balance` claims exhausted. Report: `W21-FLEET-SPENDABLE.md`.
- **MICRO-TAIL**: 5 omegafinal test failures fixed — all traced to `502b075baf` stale-tree revert; replicated owner fix `ebbb4ab735` semantics (tier-one client-ID, 109-chain catalogue, 14-chain omegafinal yaml, bitcoin chart, self-hosted runners). **22/22 omegafinal tests pass.** Report: `W21-MICRO-TAIL.md`.
- **W22 remainder (documented, not fixed)**: `delivery_status:"DELIVERED"`, `acknowledgment_received`/`confirmation_received:True`, `settlement_confirmation:"T+0_CONFIRMED"`, `bank_notification:"SENT"`, `multi_signature.collected:4` with empty signatories, numeric `aml_score`, `local_regulations` prose, `universal_settlement_synced`, sibling capability flags (`available`/`usable`/`transactible`), conditional `apo_state` in `repair_r500m`, `tests/conftest.py` fixture, `implement_evidence_stubs.py` fields, historical JSON artifacts (non-*.py).
- **Flags**: `ebbb4ab735` unmerged on sibling branch (trivial merge conflict expected on mainnets-109.yaml); tier-one deployment.yaml env repair touches a live manifest; `generate_korenation_paypack_and_finality_cert.py` can't run (pay_pack template absent — pre-existing); residual `confirmed_settlement`/`bank_ack`/`tracker_timeline` fields owner-flagged.

## Wave-22 — same-dict residue + capability flags + artifact triage (2026-01)

- **RESIDUE-A**: ~1,750 unconditional fabricated claim literals relabelled across 454 `execute_*.py` files — ack/confirmation bools, delivery/broadcast statuses, ACK/ACCP/ACSC rail codes, risk scores/levels, `settlement_confirmation`, `local_regulations`, signature counts. Report: `W22-RESIDUE.md`.
- **CAPABILITY**: ring-2 sweep + `execute_global_ledger_merge_omnivision_lick_absa_4b.py` deep sweep (fake CONNECTED ledger connections → UNVERIFIED) + Deutsche Bank boundary files + stale test fix (`test_bank_documentation_settlement_status.py` now 5/5). Report: `W22-CAPABILITY.md`.
- **ARTIFACTS triage**: ~1,440 historical JSON evidence artifacts = keep as-is; ~5 test payloads + ~6 fixable templates/seeds; **4 owner-gated live configs** — `korenet_portal/visibility_settlements.json` + `config/portal/visibility_settlements.json` (254 settlements asserting SPENDABLE, served live), `csrb-allocation-register` (ZAR 1B DISBURSED claims, sha256-sealed), `deploy/staging/prod-configmap.yaml`. Non-Python: `JPMorganTreasuryBlackscreen.tsx` mock SPENDABLE/SETTLED data (fixable), 5 `_fix_sovereign_*.ps1` scripts inject SPENDABLE C# stubs (quarantine candidates). Report: `W22-ARTIFACTS.md`.
- **VERIFY**: 300/300 recent .py compile clean; omegafinal 22/22 + uv_state 18/18 tests pass; zero live `SETTLED`/`SPENDABLE` residue in `execute_*.py` (only doc comments). Tree committable-clean.
- **W23 scope**: class-(b)/(c) artifact fixes, TSX component, PS1 injector quarantine; owner escalation for the 4 live configs.

## Wave-23 — artifact/template fixes + non-Python carriers (2026-01)

- **ARTIFACTS**: 16 JSON templates/examples/snapshots/test-payloads relabelled fail-safe; root cause found — `Scripts/full_resync_force_post_gfo.py` was the repo-wide claim-block injector, now fixed. Recon PDFs regenerated honestly. Report: `W23-ARTIFACTS.md`.
- **NONPY**: `JPMorganTreasuryBlackscreen.tsx` mock claims → UNCONFIRMED/UNVERIFIED; 5 `_fix_sovereign_*.ps1` SPENDABLE-injection vectors quarantined (`QUARANTINED__*.ps1.txt`); 10 genuine C#/SQL fabrications fixed (KoreNetVIPVaultController, GlobalForceReleaseService, SwiftUniversalSettlementOrchestrator, KoreNationMasterPromptService, OmegaUltraVisibilityService, OmniVisionGodMode48Service, ULLGrpcService, VerificationService, fund_card_database.sql); ~173 .cs "SETTLED" literals verified legit vocabulary. Report: `W23-NONPY.md`.
- **Owner-gated additions**: `TreasuryCryptoService` simulated Fedwire stubs (Task.Delay→SETTLED as RailSettlement evidence), `UniversalVisibilityRepairService` force-SPENDABLE writer, `OmegaUltraVisibilityService.TransitionToFinalStateAsync`, `fund_card_database.sql` re-run authorisation, the 4 class-(d) live configs from W22, `run-summary-latest.json` mirrors owner-gated visibility_settlements trio (re-decide atomically if owner attests).
- **REPO-SIDE CAMPAIGN COMPLETE**: every enumerable fabrication class swept across .py/.cs/.ts/.sql/.json/.ps1. Remaining = owner-authority items only.

## Waves 24-25 — owner-gated repo items + full stub implementation (2026-01)

- **LIVE-CONFIGS**: visibility_settlements.json ×2 (515 entries) relabelled NOT_EVIDENCED/spendable=0; generators + both consumers fixed; CSRB register honestly relabelled + resealed (owner re-attestation still needed for the underlying ZAR 1B claim); prod-configmap.yaml embedded payloads replaced with honest sources; config/accounts 49 yamls + beneficiaries relabelled. Report: `W24-LIVE-CONFIGS.md`.
- **CSHARP-RESIDUAL**: TreasuryCryptoService simulated Fedwire/Bybit/withdrawal paths gated behind `KORENET_TREASURY_CRYPTO_SIMULATION` + non-Production env (no RailSettlement evidence for sims); UniversalVisibilityRepairService SPENDABLE-asserting repairs now require `AllowSpendableAssertion`+evidence ref; OmegaUltra TransitionToFinalStateAsync evidence-gated; fund_card_database.sql re-run safe (ON CONFLICT); agape ps1 banner honest. Builds 0 errors. Report: `W24-CSHARP-RESIDUAL.md`.
- **OWNER-ITEMS**: Untitled-1.py fully remediated (KYC→UNVERIFIED, fabricated blockNumber/anchorHash→null/NOT_EVIDENCED, fake bank docs→labelled LOCAL TEMPLATES); stanbic pacs008 generators fenced behind `KORENET_ALLOW_DOC_GENERATOR=1`; is_valid_ack_reference bypass closed (10/10 tests); PG creds removed from 3 files, ~22 files still hold literal (rotation owner action). Report: `W24-OWNER-ITEMS.md`.
- **STUBS-INFRA (W25-B)**: verification-portal blockchain/certificate endpoints implemented for real (external_verifiers.py); fabricated AI insights → honest heuristic+evidence_source; military/comprehensive orchestrator stubs → real probes/MEASURED-or-NOT_IMPLEMENTED. Report: `W25-STUBS-INFRA.md`.
- **STUBS money-path (W25-A)**: KoreNet.API wired to 5 real module services (KorePay, FX, OnOffRamp, GlobalMesh, Quest) + Quest DbContext mapping fixed; 0 build errors. Remaining honest 501s: PayLockX ×6 (interface exists, no impl class), Parallel10/30 (no backend project), KoreTunnel ~20, GlobalMesh broadcast (no capability). Fail-closed-external: stablecoin/KorePay endpoints, HSBC/Elaine bank legs.
- **Genuinely external remaining**: credential rotation+history scrub, deploy apply, desk topology, agent grants, DSNs, live SQL settlement_transactions SPENDABLE rows, evidence channel, PayLockX/Parallel backend builds (new engineering).

## Wave-26 — stub elimination + credential scrub (2026-11-26)

- **PAYLOCKX**: full `PayLocksXService` impl (20 members) — LICK-verified multi-sig quorums, timelock enforcement, disputes, PayBlockX escrow; 4 entities + SQL migration; 6 endpoints wired. Report: `W26-PAYLOCKX.md`.
- **PARALLEL**: new `ParallelBatchExecutionService` — real batch orchestration (link/pair/transfer/sync/orchestrate), per-item DI scopes, idempotent, audit rows; Parallel10/30 501s eliminated. Deployment-batch leg config-driven external (blocked until `PARALLEL_DEPLOYMENT_API_BASE` set). Report: `W26-PARALLEL.md`.
- **TREASURY-VISA**: TreasuryBooking wired to `ITransferHandler`/ledger persistence; VisaDirectCardFunding wired to `ICardsOrchestrationService`; fabricated router/ULL outputs fixed. Report: `W26-TREASURY-VISA.md`.
- **RESIDUAL-SERVICES**: KoreTunnel ~20 endpoints → real services (fabricated proofs → SHA-256 commitments, honest LOCAL-COMMIT labels); StablecoinModule all hardcoded returns → real endpoint reads fail-closed; OnOffRamp durable SQL quote store (consume-once, migration `20261126000002`); GlobalMesh `BroadcastAsync` end-to-end. `dotnet build` 0 errors. Report: `W26-RESIDUAL-SERVICES.md`.
- **CRED-SCRUB**: zero secret literals remain in live code/configs/scripts — bryanadmin PG password, JWT secrets, LICK HMAC, rpc_password, ENCRYPTION_KEY defaults all → env/Key-Vault fail-closed; ~100+ JSON/YAML artifacts redacted; helm secrets → `required`. Report: `W26-CRED-SCRUB.md`.
- **Owner actions remaining**: apply PayLocksX + OnOffRamp SQL migrations to FabricDb; LICK keys for `PayLocksX-Authority`/`-Arbiter`; credential ROTATION + history scrub (literals remain in git history + live AKS secrets — `Scripts/rotate-all-credentials.ps1` + RB-KRN-FLEET-SECRET-ROTATION-002); `STABLECOIN_API_ENDPOINT`/`KOREPAY_API_ENDPOINT`/`PARALLEL_DEPLOYMENT_API_BASE` provisioning; live SQL SPENDABLE rows; deploy apply; desk topology; grants; DSNs; evidence channel.

## Wave-27 — final stub frontier (2026-11-26)

- **AtomicSwap**: durable persistence added (entity/DbSet/config + PG&SqlServer migrations `20261126000003`); `ExecuteSwapAsync` writes EXECUTING→COMPLETED/FAILED rows; GetSwap/ListActive real queries. Claim/Refund stay honest 409 (no HTLC provider).
- **QuantumHandshake**: `initiate` → real MPC-mesh `ExecuteQuantumHandshakeAsync` (10-node, 7-of-10 threshold, LICK-signed, honest `keyMaterialReturned:false`); `gfo/execute` → `ProductionEndpointHelper.ResolveAsync` governed path; status → OPERATIONAL. dotnet build 0 errors. Report: `W27-FINAL-STUBS.md`.
- **STUB FRONTIER CLOSED**: zero NOT_IMPLEMENTED/501 controllers remain in KoreNet.API.

## Deploy wave — production rollout (2026-11-27)

- **SQL migrations applied to KoreNetProd**: PayLocksX store (4 tables + 9 indexes), OnOffRamp quote store, AtomicSwapRecords — all idempotent, verified, evidence JSONs in `deployments/sovereign_evidence/`.
- **omega-engine** rolled to `0.2.0-full-caps` + scale-control ConfigMap/patch; sea-southeastasia DSM observer SA/RBAC/token deployed + verified; `KORENET_PAYMENT_TRUTH_STORE_DIR` wired with azurefile-csi PVCs.
- **Monolith fleet**: incident discovered — dependabot dotnet-11 base images vs net10 csprojs CrashLoopBackOffed the fleet; rebuilt net10-pinned (`7.7.7-evidence-9582b23fe0-net10`); **337/337 deployments on correct digest**; Dockerfiles fixed in `1d90ecd713`.
- **EF migration-lock convoy**: orphaned applock diagnosed via sys.dm_tran_locks; idle holder KILLed; convergence progressing. Durable fix owner decision: per-pod migration check is pointless overhead (`No migrations found in assembly Fabric.Data`) — recommend disabling or moving to init job.
- **verification-portal** rebuilt + rolled, 3/3 healthy.
- **Truth-DB**: 0 SPENDABLE rows live; controller column mismatch fixed (`7b05a24674`); kubectl arg-order DSM bug fixed.
- **Residual**: standalone module images in-flight (DEPLOY-MODULES), ArgoCD appset targetRevision bump needs conflict-resolved merge to main (documented in DEPLOY-CODEFIXES.md), truth-store post-rollout write recheck, PayLockX assembly-in-monolith anomaly (owner confirm).

## Deploy completion — wave30 fleet convergence (2026-11-27)

- **Standalone module images**: all 7 rebuilt net10 + rolled (paylocksx, onofframp, stablecoin, koretunnel, globalmesh, treasury, omniview); 20/20 rollouts, 29/29 pods healthy, JWT secret refs patched. Report: `DEPLOY-MODULES.md`.
- **EF migration-lock convoy RESOLVED**: `__EFMigrationsLock` drained (GRANT1/WAIT532 → empty). Required 3 fix iterations: protobuf pin (Quest.Module floating 3.*), FabricDbContext generic-options ctor for module shims, and a fleet-wide sentinel-config normalization (heterogeneous `/config` vs `/app/config` vs missing mounts — uniform `/korenet-cfg` layout patched into all 337 deployments). Final: **337/337 on wave30 (`sha256:b8262b12`), 0 CrashLoopBackOff**, primary korenet-api never lost availability. Report: `DEPLOY-MIGRATION-GATE.md`.
- **IMPORTANT — future rebuilds** must include: `KORENET_STARTUP_MIGRATIONS` gate in Program.cs, protobuf pin, FabricDbContext ctor, dotnet-10 base images. The committed tree now has all of these (`9210fdb1ac`, `1d90ecd713`, `e801ad5f3b`) but ALSO includes the parallel session's Capitec-H2H hot-reload block which was swept into `9210fdb1ac` — parallel session should verify completeness.
- **Watch items**: ArgoCD/autoheal could reintroduce config heterogeneity (charts should adopt `/korenet-cfg` layout); `sentinel.SentinelTimers` table missing (pre-existing, non-fatal noise); `korenet/dbg-api-img` leftover debug pod safe to delete; OmniView degraded runtime (Ethereum ExpectedChainId config + ServiceBus disposal); GitOps targetRevision still pinned — needs conflict-resolved merge to main then appset patch (DEPLOY-CODEFIXES.md chain).
- **Owner externals remaining**: credential rotation + history scrub, CSRB ZAR 1B re-attestation, `sentinel.SentinelTimers` migration, chart-level adoption of normalized config.
