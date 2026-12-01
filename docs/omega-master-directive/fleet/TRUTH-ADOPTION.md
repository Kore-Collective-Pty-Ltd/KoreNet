# TRUTH-ADOPTION — Payment-Truth Controls Adoption Audit

Read-only audit of payment-truth control adoption across the KoreNet fleet.
Canonical controls:

- Python: `services/shared/payment_truth.py` — `BeneficiaryDestinationGuard`,
  `PaymentInstruction`, `EvidenceClass`/`FactLedger`, `InternalOutcomeDecision`/
  `OutcomeDecisionLog`, `AtomicLegLedger`, `PaymentDedupe`, `require_live_posture`.
- C#: `Common.Fabric/SettlementTruth/PaymentTruthControls.cs` +
  `PaymentTruthGuards.cs` (`BeneficiaryDestinationInvariant`,
  `ISettlementEvidenceRegister`, `IInternalOutcomeDecisionLedger`,
  `IAtomicityGuard`, `IDuplicateExecutionGuard`, `PaymentTruthControls.*`).
- `services/shared/fencing.py` — leader-election fencing + `SubmissionJournal`
  (counted as PARTIAL adoption: it fences submissions but is not a truth control).

Classification: **WIRED** = imports/uses the canonical controls (inline
contract mirrors count as WIRED with a drift caveat); **PARTIAL** = payment path
with some integrity checks (fencing, provenance, dedupe, state machines) but no
canonical truth controls; **UNWIRED** = payment path with no truth controls.

Prior partial adoption confirmed: korebank-ledger, korepay, koresettle,
mt910-force-api, sovereignbridge, treasury-assert.

---

## WIRED (10)

### Python services

| Unit | Evidence | Notes |
|---|---|---|
| `services/korebank-ledger` | `app.py:41` `import payment_truth as _pt`; `app.py:61` `PaymentDedupe(` | Full import of shared module |
| `services/korepay` | `domain.py:88-98` dynamic import of `payment_truth` from shared dir | Uses shared contract for dedupe/decision checks |
| `services/koresettle` | `app.py:30-40` shared import; `app.py:151` `PaymentDedupe(` | Full integration incl. dedupe store |
| `services/mt910-force-api` | `main.py:58-110` inline PY-ADOPT mirror (`pt_instruction_hash`, `pt_beneficiary_fingerprint`, `pt_assert_beneficiary_unchanged`) | **Inline mirror, not an import** — drift risk vs `payment_truth.py` (see `IDEMP-FENCING.md:35`) |
| `services/sovereignbridge` | `main.py:79+` inline mirror of same contract | Same drift caveat |
| `services/treasury-assert` | `main.py:75+` inline mirror of same contract | Same drift caveat |

### C#

| Unit | Evidence | Notes |
|---|---|---|
| `Common.Fabric/SettlementTruth/TreasuryBypassService.cs` | `:179` `PaymentTruthControls.EvaluateCompletionClaim`, `:186` fail-closed branch | Wired; hosted via KoreNet.API DI |
| `Common.Fabric/SettlementTruth/ProofAcceptanceEngineService.cs` | `:351` `PaymentTruthControls.AcceptForPurpose`; `CompletionDecision` on result | Wired; settlement-truth evaluation path |
| `KoreSettlement.Module` | `Services/KoreSettlementService.cs:34` `EvaluateCompletionClaim`; `Services/KoreSettlementGrpcService.cs:219,268` `FailClosed` | WIRED — **but** sibling `Services/PostPaymentReportGrpcService.cs` (post-payment reporting path) has no control calls |
| `KoreIdBankSettlement.Module` | `Orchestration/ForceResettleOrchestrator.cs:181-206` `NewFact`/`BuildOutcome`/`AcceptForPurpose`/`FailClosed` | WIRED on force-resettle path |
| `Common.Fabric/DependencyInjection.cs` | registers `PaymentTruthControls`/guards | Canonical home — infrastructure, not a payment path itself |

**Caveat (repo-wide):** `PaymentTruthGuards.cs` types
(`BeneficiaryDestinationInvariant`, `ISettlementEvidenceRegister`,
`IInternalOutcomeDecisionLedger`, `IAtomicityGuard`, `IDuplicateExecutionGuard`,
`SettlementEvidenceClass`, `PaymentDestinationRequirement`) are referenced
**only** by `PaymentTruthGuards.cs` itself and
`Common.Fabric.Tests/SettlementTruth/PaymentTruthControlsTests.cs`. No
production C# consumer wires the destination guard, evidence register,
atomicity guard, dedupe guard or internal-outcome ledger. The guards exist but
are dead code outside tests.

---

## PARTIAL (15)

Payment paths with real checks (fencing journal, provenance guard, HMAC+dedupe,
state machines, governance revalidation) but **no** canonical truth controls.

### Python

| Unit | Payment path | Existing check | Minimal wiring point |
|---|---|---|---|
| `services/finalisation-orchestrator` | `app.py:29,71` fencing elector; signs approval envelopes for settlement finalisation runbooks | `fencing.py` leader election (`app.py:347,403` `NotLeaderError`) | Wrap runbook dispatch in `PaymentDedupe` + `require_live_posture()`; record `OutcomeDecisionLog` per finalisation |
| `services/payment-confirmation-fabric` | `pcf/app.py` — `/payments/{id}/confirmation`, `/finality-vector`, `/evidence`, `/nostro*` (reports payment truth); `pcf/watch.py:34` fencing | Fencing + internal `truth_mesh.py`/`ledger_truth.py` (own model, not canonical) | Adopt `FactLedger`/`EvidenceClass` in `pcf/ledger_truth.py` or map PCF dimensions onto `payment_truth` classes |
| `services/payment-confirmation-reconciler` | `pcr/app.py:133,158,204,250,305` — `/confirmations/reconcile*`, `/request`, `/status/{uetr}` | `pcr/loop.py:29` vendored `fencing.py`; `pcr/idempotency.py` | Add `PaymentDedupe` on `(payment_id, instruction_hash)` at `pcr/service.py` reconcile entry; `OutcomeDecisionLog` on reconcile verdicts |
| `services/shared/escrow_settlement_submitter.py` | `:209-409` on-chain escrow settlement submission (`SubmissionJournal` INTENT→SUBMITTED→CONFIRMED) | `fencing.SubmissionJournal` + `bank_acknowledgement_guard` | **Library — no production importer found** (only `test_escrow_settlement_submitter.py`). Wire `AtomicLegLedger` for the submit legs and `PaymentDedupe` at `:279` entry; then find/adopt callers |
| `services/inward-confirmation-ingestor` | `ici/app.py:144-317` — ingests MT910/MT900/MT199/camt.054/pacs.002/pain.002/camt.029/camt.056/MT940-950/camt.053/052 statements & acks | `ici/provenance.py:35` `require_genuine_statement_source`; evidence serialisation tests | Feed ingested confirmations into `FactLedger.record_fact()` with correct `EvidenceClass` (they are currently bespoke `InwardConfirmation` records) |
| `services/inward-collector` | `collector/app.py:111` `/api/v1/collect/run` — pulls bank statements feeding the ingestor | Collection config only | Tag collected evidence with `EvidenceClass` provenance at ingest boundary |
| `services/escrow-webhook` | `app.py:135` `/webhook/escrow/release`, `:176` lock, `:214` dispute — escrow settlement events | HMAC `verify_signature` (`:141`) + `_claim_delivery` dedupe (`:157`) | On release webhook, open `AtomicLegLedger` legs + `OutcomeDecisionLog` record; dedupe via `PaymentDedupe` |
| `services/fnb-agent-node` | `rtn.py` — RTN evidence emitter (CREDIT_EVIDENCE/DEBIT_ADVICE/EARLY_ACK → universal-settlement callback); `app.py` bank event ingest | LICK signing, event classification tables (`rtn.py:36-58`) | Classify emissions into `EvidenceClass`; require `FactLedger` ack before `EARLY_ACK` release path |
| `services/bank-agent-node` | `bank_agent/rtn.py:109-268` `classify_event`/`build_evidence_envelope`/`post_rtn_evidence`; `app.py:408,476,563` event/e2e ingest | PairingGuard + same RTN contract as fnb-agent-node | Same as fnb-agent-node |
| `services/postman` | `postman/rtn.py:42-159` `detect_early_ack`/`build_*_envelope`/`post_rtn_evidence`; `app.py:222` `/api/v1/postman/deliver` — delivers payment instructions to creditor BIC | Envelope build + HTTP delivery | `PaymentDedupe` on delivery; `BeneficiaryDestinationGuard` check that delivered destination == instructed destination |
| `services/fnb-bank-node` | `app.py:167` handshake, `:211` callback — FNB bank-node rail endpoint | Handshake/callback handling | Same RTN/evidence wiring as bank-agent-node |
| `services/bank-node` | `app.py:116` `/api/v1/banks/{bic}/callback` — generic bank callback receiver | Callback handling | Route callbacks through `FactLedger.record_fact()` with `EvidenceClass` |
| `services/event-compliance-monitor` | `eventcompliance/app.py:212` reconcile, rules/autohold on payment events | Rule engine + auto-hold (`autohold.py`) | Compliance verdicts should emit `OutcomeDecisionLog` records (fail_closed/accept_for_purpose) |

### C#

| Unit | Payment path | Existing check | Minimal wiring point |
|---|---|---|---|
| `KoreNet.API` | `Services/SwiftMessageService.cs:103` MT103 gen, `:159` pacs.008 gen; `Services/EscrowSettlementService.cs:22-28` escrow settle/dispatch/rollback; `Services/ISO20022OrchestratorService.cs` orchestration | Hosts wired `Common.Fabric.SettlementTruth` services via `Program.cs:481-1370` DI — but its **own** payment paths never call `PaymentTruthControls` | Call `PaymentTruthControls.EvaluateCompletionClaim`/`FailClosed` in `EscrowSettlementService` dispatch + `SwiftMessageService` emission; `PaymentDedupe` equivalent (`InMemoryDuplicateExecutionGuard`) on instruction IDs |
| `KoreNet.TransactionGate` | `SettlementReleaseGate.cs:35` `RevalidateBeforeReleaseAsync` — final gate before irreversible settlement ops | Own governance layer revalidation (liquidity/reserve/final-settlement/compliance layers) | Add `PaymentTruthControls` decision-record check alongside layer verdicts; fail closed when no authoritative record |
| `KoreNet.Ledger.Core` | `Services/PromotionEngine.cs:204-207,708-758` — ledger promotion Recognized→…→Settled→Immutable state machine | Strict transition validation | On `Promoted→Settled` require settlement evidence fact (`ISettlementEvidenceRegister`) |
| `PaymentFinality.Module` | `Services/PaymentFinalityService.cs:346,534,541` **wired**; but `Services/ParallelFinalityProcessorService.cs:28` parallel payment processing and `Services/RtnFinalityProjectionService.cs:161` settled-walk projection have no control calls | Mixed | Route `ParallelFinalityProcessorService` batches through `PaymentTruthControls`; projection reads `FactLedger` |
| `GBCC.TransactionFlow` | Recognition→Settlement ledger promotion (`Controllers/GbccDashboardController.cs:37,101`) | Two-ledger promotion model | Settlement-ledger promotion should require `SettlementEvidenceClass.RAIL_SETTLEMENT`+ fact |
| `Validation.Module` | `Services/ValidationService.cs:114-125` MT103/pacs.008 message validation | Syntax/rule validation only | Validation pass ≠ settlement truth — pair with `PaymentTruthControls` at dispatch |

---

## UNWIRED (payment paths, no truth controls)

### Python — payment executors / rail writers

| Unit | Payment path (file:line) | Minimal wiring point |
|---|---|---|
| `services/external_integrations` | `vale_webhook_endpoint.py:265` `POST /api/vale/payment`, `:318` `/api/vale/transfer`; `providers/payment_processors.py`, `providers/financial_services.py`, `providers/card_networks.py`, `providers/muntaha_deposit_rail.py`, `providers/muntaha_vale_bridge.py:138` `deposit_m1_funds`, `webhooks/webhook_handler.py:475+` Stripe/card webhook handlers | `BeneficiaryDestinationGuard` at payment/transfer API entry; `PaymentDedupe` on provider submissions; `require_live_posture()` before any rail call |
| `services/banking-portal` | `app.py:2801` `POST /payments` + `/transfer` (`transfer_submit`), `:2931` `/etransfer`, `:3548` `/api/v2/payments/options` | Destination guard + dedupe in `transfer_submit` before forwarding to rails |
| `services/customer-portal` | `orchestrator.py:158` `route_transaction`, `:185` `orchestrate_settlement`, `:238` `manage_escrow`, `:424` `orchestrate_e2e_transaction`; `settlement_reconciliation.py` reporting | `OutcomeDecisionLog` per orchestrated settlement; `EvidenceClass` tagging in `settlement_reconciliation.enrich_settlement` |
| `services/morrisonbank` | `app.py:665` `POST /api/v1/transfers`, `:684` `POST /api/v1/payments`; `bank_core.py:19-21` simulated ledger (explicitly no external rails) | Internal ledger still posts payments — `AtomicLegLedger` + `FactLedger` on transfer/payment posts |
| `services/quantum-v13-router` | `main.py:327` `POST /api/v13/settle` — payment router/settle endpoint | `PaymentDedupe` + `require_live_posture()` at settle entry; route decision → `OutcomeDecisionLog` |
| `services/korepipeline` | `app.py:169` `POST /api/v1/gate/pre-routing` — pre-routing gate for payments | Gate verdict should emit `OutcomeDecisionLog` (fail_closed/accept_for_purpose) |
| `services/koreinternal` | `app.py:461` payment-intent, `:466` payout-intent, `:471` refund-intent | `PaymentDedupe` on intent creation; destination guard on payout |
| `services/koreup` | `app.py:455-465` same intent trio | Same |
| `services/life-os` | `app.py:290` `/api/v1/ledger/transfer`, `:340` `/api/v1/wallet/transfer`, `:826` `/api/v1/credit/repay`, `:275` ledger mint | `AtomicLegLedger` for transfers; `FactLedger` on repay/settle claims |
| `services/fnb-edge` | `app.py:227` `api_route` — FNB sovereign edge payment proxy | Forward-path evidence tagging + dedupe |

### Python — settlement/proposal domain services (all UNWIRED)

These expose `propose-settlement`/`propose-payment`/`propose-disbursement`/
`propose-payout`/`propose-charge` style endpoints — payment initiation
proposals with no truth controls:

| Unit | Key lines |
|---|---|
| `services/korefx-treasury` | `app.py:236` propose-settlement, `:224` deal confirm |
| `services/koretreasury` | `app.py:451` propose-settlement, `:464` settled |
| `services/koretradex-platform` | `app.py:350` LC propose-payment, `:458` invoice propose-settlement |
| `services/korechain-settlement` | `app.py:153` asset transfer, `:225` swap propose-settlement |
| `services/korecollect` | `app.py:201` `/cases/{id}/payment` |
| `services/korebilling` | `app.py:334` propose-charge, `:348` paid |
| `services/korefees` | `app.py:313` propose-charge, `:330` charged |
| `services/korecustody` | `app.py:290` account credit, `:304` propose-debit, `:383` instructions |
| `services/korecollateral` | `app.py:336` propose-margin-call |
| `services/korelend-platform` | `app.py:337` propose-disbursement |
| `services/korelimit` | `app.py:214` draw, `:224` repay |
| `services/koreinsure` | `app.py:336` propose-payout |
| `services/koregl` | `app.py:262` journal post (ledger posting = settlement-adjacent) |
| `services/koreone-chip` | `app.py:294` payment HSM-keys endpoint |
| `services/tier-one-trading` | `app.py:439,524,619` workspace/orchestration/proposals |

Wiring point for all: proposal→execution transitions should require
`OutcomeDecisionLog` records and `require_live_posture()`; executed legs recorded
in `AtomicLegLedger`.

### Python — reporting / intelligence surfaces (UNWIRED — read paths, lower risk)

`services/elite-bank` (`app.py:1459` GET /api/settlements),
`services/investec-pb` (`app.py:120-149` accounts/transactions/beneficiary-readiness),
`services/ncd-portal`, `services/crm-portal` (`shadow_payment_projection.py`),
`services/korerecon` (`app.py:228-373` reconciliations/breaks),
`services/korerecon-ops` (`app.py:314-435` reconcile/cases),
`services/omega10/settlement-intelligence`, `services/omega10/treasury-os`,
`services/omega30/settlement-risk-intelligence`,
`services/korenet-prime` (`app.py:514` /orchestrate),
`services/koreiso` (rail registry — borderline, read-only),
plus all `*-dashboard` services rendering settlement/payment truth panels
(`settlements-dashboard`, `ledger-dashboard`, `swift-dashboard`, `bank-dashboard`,
`treasury-dashboard`, `verification-portal`, `command-dashboard`,
`superadmin-dashboard`, etc.) — they **report** payment state without canonical
evidence classes; collapse risk per `DASH-TRUTH.md:90`.

### Python — shared libraries (UNWIRED — used by wired and unwired callers alike)

`services/shared/monetary_ledger.py`, `iso20022_rails.py`, `live_settlements.py`,
`kore_financial_pipeline.py`, `netting.py`, `payment_validator.py`,
`saga_orchestrator.py`, `settlement_modernization.py`, `reconciliation_ops.py`,
`payment_domains.py`, `treasury_foundation.py` — none import `payment_truth`.
These are the rails every service calls; controls must be enforced **here** or
at each call site. `shared/escrow_settlement_submitter.py` is PARTIAL (fencing).

### Scripts

`Scripts/` — 1,109 Python files; **zero** import `payment_truth` or `fencing`
(rg-verified). Root-level one-off executors (`ExecuteTransfersServerSide.cs`,
`ExecuteSwiftTransfersDirectly.cs`, `azure-functions-korenet-v777.cs`, and
hundreds of `trace_*`/`*_transfer_*.py` at repo root) post payments with random
idempotency keys — see `IDEMP-FENCING.md:34`. Bulk UNWIRED.

### C# — payment executors / rail writers (all UNWIRED)

| Module | Payment path (file:line) | Minimal wiring point |
|---|---|---|
| `KorePay.Module` | `Services/KorePayService.cs:61` `InitiatePaymentAsync`, `:154` `ProcessPaymentAsync` | `PaymentTruthControls` decision record + `InMemoryDuplicateExecutionGuard` on paymentId/UETR |
| `Treasury.Module` | `Services/TreasuryService.cs:78` `TransferToReserveAsync`; `TreasuryCryptoService.cs` | Same at reserve-transfer entry |
| `Rails.Module` | `Services/RailsService.cs:61,78,95,112` UETR-canonical rail ops | `UetrContract` exists — add `PaymentTruthControls.EvaluateCompletionClaim` on settle paths |
| `UMA.Module` | `Services/UMAService.cs:286` `ExecutePaymentAsync`; `UMAGrpcService.cs`, `FiatUMAService.cs` | Controls at `ExecutePaymentAsync` boundary |
| `UBI.Module` | `Services/UbiServices.cs:81` `ExecuteCycleAsync` disbursements | `AtomicLegLedger` per disbursement leg |
| `JPM.Module` | `Services/JpmOrchestrationService.cs:54` `ProcessPaymentAsync`, `:21-22` pacs.008 gen; `Controllers/JpmController.cs:137` CreatePaymentInstruction | `BeneficiaryDestinationInvariant` on instruction create; controls on ProcessPayment |
| `KoreBridge.Module` | `Services/BitcoinFiatBridgeRelayService.cs:17` `InitiateBridgeTransferAsync` | Dedupe + destination guard on bridge transfer |
| `KoreSwiftNet.Module` | `Services/SwiftNetGatewayService.cs:15-18` ProcessPayment/ProcessPain001/ProcessPacs008, MT↔pacs.008 transform | Controls on all three process paths |
| `KoreS2SIBAN.Module` | `Services/S2SIBANOrchestrationService.cs:53` `ProcessIBANTransferAsync`; `MT103BuilderService.cs:12` MT103 build | Destination guard before MT103 build; dedupe on IBAN transfer |
| `KoreISO20022.Module` | `Services/ISO20022OrchestrationService.cs:41+` orchestration; `BridgeRelayService.cs`, `DualLayerValidatorService.cs` | Controls at orchestration commit; validator ≠ truth |
| `RTGSConnector.Module` | `Services/SarbRtgsClient.cs:16` pacs.008 mTLS POST to SARB SAMOS; `Iso20022/Pacs008Builder.cs:12`; `Services/PasaSettlementClient.cs`; `Controllers/SarbRtgsController.cs`, `PasaController.cs` | `require_live_posture()` + `AtomicLegLedger` around the RTGS POST; pacs.002 ack → `FactLedger` `RAIL_SETTLEMENT` |
| `MessagingRail.Adapters.Module` | `Adapters/SEPAAdapter.cs:10`, `RTGSAdapter.cs`, `FedwireAdapter.cs`, `PASAAdapter.cs`, `ACHAdapter.cs`, `CHAPSAdapter.cs`, `PayShapAdapter.cs`, `FIXAdapter.cs`, `FpMLAdapter.cs`, `CardSettlementAdapter.cs` | Single choke point: `IMessagingRailAdapter` dispatch — enforce dedupe + live posture there |
| `RailSync.Module` | `Services/UetrSyncService.cs`, `ReversalService.cs:120-123` reversal matching, `LedgerSyncService.cs`, `SwiftGpiExternalTracker.cs`, `IdempotencyService.cs` | Reversal/settlement sync should read `FactLedger`; own `IdempotencyService` → migrate to `PaymentDedupe` semantics |
| `CoreBanking.Connectors.Module` | `Abstractions/CoreBankingConnectorBase.cs:118,159` posting with UETR; `Connectors/AvaloqConnector.cs:167` | Controls at connector posting boundary |
| `KoreOrchestrator.Module` | `Services/Implementations/NostroReconSettlementOrchestrator.cs:35`; `Services/OmegaMasterControlPlane.cs`; `KIPWorkflowService.cs`; `Infrastructure/PasaRailExecutionServiceHost.cs` | Settlement orchestrator → `PaymentTruthControls` + evidence register |
| `KoreOps.PNR.Module` | `Services/PnrEmergencyPayrollOrchestrator.cs:299` `ExecutePaymentsAsync` (EFT + pacs.008 transmit); `PnrExecutionAgentConsumerService.cs:167` | Payroll payout = money movement: `require_live_posture()` + `PaymentDedupe` + destination guard before `:296` transmit |
| `LIFE.Orchestrator` | `Services/LifeServices.cs:26` SettlementLane (`SATOSHI.Settle`, `KoreLedger.Post`), `:28,31` disburse lanes; `LaneStepInvoker.cs` | Lane invoker should enforce `OutcomeDecisionLog` per lane step |
| `KoreNet.JPM.Totality` | `kore-jpm-gateway-v2/Services/JPMPaymentGatewayService.cs:53` InitiatePaymentAsync, `:93` ProcessInternalTransferAsync, `:25` batch | Controls at gateway initiate/batch |
| `KoreNet.Sovereign.Core` | `Services/CommonwealthReserveService.cs:162` `DisburseBackstopAsync` | `AtomicLegLedger` + decision record on backstop drawdown |
| `WCF-Integration` | `Modern-WCF/src/Services/PaymentService.cs:21` ExecutePaymentAsync; `Infrastructure/PaymentProcessingService.cs:26` ProcessPaymentAsync, `:118` GenerateSWIFTMT103Async | Controls in `PaymentProcessingService.ProcessPaymentAsync` |
| `SovereignEscrow.Module` | `Controllers/SovereignEscrowController.cs:47` SettleEscrow, `:152` GetSettlement | `AtomicLegLedger` on settle; evidence on settlement read |
| `EmiratesIslamicBank.Module` | `Controllers/EIBDirectSettlementController.cs:18` direct settlement | Controls at settlement endpoint |
| `PayBlockX.Module` | `Services/IPayBlockXService.cs:12` InitiatePaymentAsync, `:25` SettlePaymentAsync | Controls on initiate + settle |
| `KoreNow.Module` | `Controllers/V8GatewayController.cs:113` Transfer (KYC→escrow→MT103→ledger→anchor pipeline) | Pipeline already sequenced — insert truth gates between MT103 and ledger steps |
| `UAL.Module` | `Controllers/UALController.cs:59` ProcessPayment, `:84` InitiateSettlement | Controls at both endpoints |
| `SettlementClearing.Module` | Settlement clearing service (KmaUma integration) | Clearing = settlement — evidence register required |
| `NostroManagement.Module` | `Services/NostroManagementKmaUmaIntegration.cs:166` UETR-canonical payment calls | Controls at UMA payment call boundary |
| `KorePaymentMirror.Module` | `Models/PaymentMirrorModels.cs` payment mirror event fan-out (reporting) | Mirror events should carry `EvidenceClass` so downstream can't collapse classes |
| `Sentinel.Core` | `Services/VaultBankWithdrawalService.cs:44,144-244` `SubmitToBankRailAsync` forced/PH/ZA/ABN AMRO transfers; `VaultManagementService.cs:597` `SubmitPaymentAsync`; `IBankRailClient.cs:22-93` `BankPaymentInstruction` | **Highest-risk unwired path** — vault→bank withdrawals. `require_live_posture()` + `BeneficiaryDestinationGuard` + `PaymentDedupe` at `SubmitToBankRailAsync` |
| `KoreNetMobileApp` | `Models/PaymentLifecycle.cs`, `Services/EcosystemGatewayService.cs` | Client reporting — tag lifecycle states with evidence classes |
| `EdgeNode.Service` | `Configuration/RoutingConfiguration.cs` settlement routing config | Routing decisions → `OutcomeDecisionLog` |
| UMA-integration adapters | `Banks.Module/Services/BanksKmaUmaIntegration.cs`, `Banking.Module/.../BankingKmaUmaIntegration.cs`, `CorridorManagement.Module/...`, `NodeManagement.Module/...`, `ToggleManagement.Module/...`, `UnifiedAccountView.Module/...`, `SettlementClearing.Module/...` — all define `KmaUmaPaymentRequest`/`KmaUmaPaymentResult` and call UMA payments | One shared `KmaUmaPaymentClient` wrapper enforcing controls fixes all seven |
| `ExecuteTransfersServerSide.cs`, `ExecuteSwiftTransfersDirectly.cs`, `azure-functions-korenet-v777.cs` (repo root) | Standalone transfer executors | Delete or wrap with `PaymentDedupe`/`require_live_posture` |

### C# — reporting / monitoring (UNWIRED — read/notify paths)

`Sentinel.Inbound.Module`, `Sentinel.LedgerFinality(.Module)`,
`Sentinel.ForceClear`, `Sentinel.Escalation.Module`, `SentinelWebApi`,
`OmniView(.Module)` (`OmniViewWebhookMonitorService.cs`),
`MLG.AnomalyHunt.Module` (detection engine),
`KoreReconcile.Data/.Services/.Core` (reconciliation workers, `UetrValidator`,
`DuplicateGuard` — own dedupe, not `PaymentDedupe`),
`FinancialDataProviders.Module` (S&P/Moody's/Fitch/GPI/Euroclear/Clearstream/
Bloomberg/PayBlockX UETR-search services — external evidence lookups),
`KoreISO20022.Module/Services/KoreISOUetrSearchService.cs`,
`SwiftGateway.Module/Services/ISwiftAndRtgsServices.cs:11-23` (pacs.008/002/
pain.001 validation + MT↔pacs translation),
`KoreNet.Teams` (notification composition), `KoreNet.Data.Reconciler`,
`GBCC.TransactionFlow` dashboard read paths.
These report payment state; they should consume `FactLedger`/`EvidenceClass`
rather than re-deriving "settled" from transport acks (see `DASH-TRUTH.md`).

---

## Counts

| Class | Count | Units |
|---|---|---|
| WIRED | 10 | 6 Python services + TreasuryBypassService, ProofAcceptanceEngineService, KoreSettlement.Module, KoreIdBankSettlement.Module, Common.Fabric DI (5 C# entries; KoreSettlement/PaymentFinality counted at module level where noted) |
| PARTIAL | 15 | 14 enumerated rows (13 Python + 6 C# rows incl. KoreNet.API, TransactionGate, Ledger.Core, PaymentFinality.Module, GBCC, Validation) — see tables |
| UNWIRED | ~75 | ~18 Python executors + ~15 Python domain/proposal services + ~25 Python reporting surfaces (incl. dashboard group) + 11 shared libs + Scripts bulk + ~35 C# modules/files groups + root scripts |

(PARTIAL/UNWIRED counts are module-level; grouped rows counted once. Dashboard
fleet counted as one grouped row in the table but ~20 individual services.)

## Top risks / recommended order

1. **`Sentinel.Core/Services/VaultBankWithdrawalService.cs:44`** — real
   vault→bank money movement with zero truth controls. Wire first.
2. **`KoreOps.PNR.Module` payroll `ExecutePaymentsAsync`** — EFT+pacs.008
   transmit path; add `require_live_posture()` + dedupe before `:296`.
3. **`RTGSConnector.Module` + `MessagingRail.Adapters.Module`** — actual rail
   egress (SARB SAMOS, SEPA, Fedwire, PASA, RTGS, ACH, CHAPS, PayShap). One
   choke-point wiring in `IMessagingRailAdapter` dispatch + `SarbRtgsClient`
   covers the fleet.
4. **`KoreNet.API` own payment paths** (SwiftMessageService, EscrowSettlement,
   ISO20022Orchestrator) — the API hosts wired SettlementTruth services yet its
   own MT103/pacs.008/escrow paths bypass them.
5. **Inline mirrors** (`mt910-force-api`, `sovereignbridge`, `treasury-assert`)
   — replace vendored copies with `import payment_truth` to kill drift
   (`IDEMP-FENCING.md:35` already flags this).
6. **`PaymentTruthGuards.cs` is dead code in production** — no C# caller uses
   the destination guard, evidence register, atomicity or dedupe guards. Either
   wire them into the modules above or the C# side is controls-on-paper only.
