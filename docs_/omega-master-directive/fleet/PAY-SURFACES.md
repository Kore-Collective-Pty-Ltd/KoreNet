# PAY-SURFACES — Payment-Related API Surface Audit

**Scope:** read-only audit of every payment-adjacent API surface in `C:\Code\KoreNetFinal\KoreNet` (Windows checkout):
`KoreNet.API/Controllers/*.cs` (~300 controllers, 6,304 route attributes) and `services/**/*.py` (~140 FastAPI/Flask apps, 5,491 route decorators).
**Only file written:** this report. No code was modified.

**Canonical evidence model (checked against every surface):**

- `services/shared/payment_truth.py` (1,257 lines) — `EvidenceClass`: `TRANSPORT_ACK`, `RAIL_SETTLEMENT`, `DESTINATION_POSTING`, `BENEFICIARY_CREDIT`, `END_TO_END`. Classes are strictly independent; `BENEFICIARY_CREDIT` requires authenticated evidence matching payment_id + amount + currency; `END_TO_END` requires a beneficiary credit. Internal decision records can never be beneficiary-credit evidence. `BeneficiaryDestinationGuard` distinguishes `beneficiary_credited` / `vault_delivered_instructed` / `vault_delivered_violation`.
- `Common.Fabric/SettlementTruth/PaymentTruthControls.cs` (401 lines) — `PaymentTruthDecision` (FailClosed/AcceptForPurpose/…), `SettlementFactKind` (TransportAck, RailSettlement, DestinationPosting, BeneficiaryCredit, InternalVaultDelivery), `PartialSettlementOutcome.IsComplete` requires `BeneficiaryCredited` (or `InternalVaultDelivered` **and** vault named in instruction).
- Truth-aware Python services: `korepay` (`domain.py` — credit is "a statement BY the beneficiary bank", never inferred from internal settled state), `koresettle`, `mt910-force-api`, `sovereignbridge`, `treasury-assert`, `korebank-ledger`.

**Classification legend:**
- **MONEY** — mutating endpoint that can move value, post ledger entries, release escrow/vault funds, or instruct a rail.
- **REPORT** — observe/status/read endpoint. Flagged where it *claims* settled/credited/completed states.
- **TRUTH-AWARE** — endpoint backed by the payment-truth model (durable decision + evidence refs required).
- **STUB/SIM** — returns hard-coded or simulated success/status (no real rail or ledger evidence).

---

## 1. C# Controllers — KoreNet.API

Generated exhaustively from every `[Http*]` attribute in `KoreNet.API/Controllers` (2,020 payment-relevant rows retained after filtering out pure health/readiness/metrics/cross-integration/status-only GETs). `Action` column shows the C# method name when resolvable.

| File | Line | Method | Route | Action | Auth |
|---|---|---|---|---|---|
| AbnAmroAccountInformationController.cs | 169 | POST | `api/v1/abnamro/account-information/validation/payment-activity` | public async Task<IActionResult> ValidatePaymentActivit |  |
| AbnAmroIso20022Controller.cs | 42 | GET | `api/v1/abnamro/iso20022/integration` | public IActionResult GetIntegrationPack() => Ok(new | anon |
| AbnAmroIso20022Controller.cs | 101 | POST | `api/v1/abnamro/iso20022/credentials` | public async Task<IActionResult> StoreCredentials( |  |
| AbnAmroIso20022Controller.cs | 134 | POST | `api/v1/abnamro/iso20022/initiate` | public async Task<IActionResult> Initiate( |  |
| AccountController.cs | 402 | GET | `api/[controller]/banks` | public IActionResult ListSupportedBanks() | anon |
| AccountOrchestrationController.cs | 101 | POST | `api/v1/account-orchestration/reconcile-all` | public async Task<IActionResult> ReconcileAll(Cancellat |  |
| AccountOrchestrationController.cs | 146 | GET | `api/v1/account-orchestration/balance/beneficiary` | public async Task<IActionResult> GetBeneficiaryBalance( |  |
| AccountOrchestrationController.cs | 149 | POST | `api/v1/account-orchestration/orchestrate/beneficiary` | public async Task<IActionResult> OrchestrateBeneficiary |  |
| AccountOrchestrationController.cs | 160 | GET | `api/v1/account-orchestration/balance/pool` | public async Task<IActionResult> GetPoolBalance(Cancell |  |
| AccountOrchestrationController.cs | 163 | POST | `api/v1/account-orchestration/orchestrate/pool` | public async Task<IActionResult> OrchestratePool([FromB |  |
| AccountOrchestrationController.cs | 174 | GET | `api/v1/account-orchestration/balance/nostro` | public async Task<IActionResult> GetNostroBalance(Cance |  |
| AccountOrchestrationController.cs | 177 | POST | `api/v1/account-orchestration/orchestrate/nostro` | public async Task<IActionResult> OrchestrateNostro([Fro |  |
| AcquisitionBondController.cs | 47 | POST | `api/v1/[controller]/create` | public async Task<ActionResult<AcquisitionBondCreationR |  |
| AcquisitionBondController.cs | 88 | POST | `api/v1/[controller]/{bondId}/claim` | public async Task<ActionResult<BondClaimResult>> Submit |  |
| AcquisitionBondController.cs | 161 | POST | `api/v1/[controller]/{bondId}/validate-attorney` | public async Task<ActionResult> ValidateAttorneyAccess( |  |
| AcquisitionBondController.cs | 192 | GET | `api/v1/[controller]/{bondId}/certificate/pdf` | public async Task<ActionResult> GetBondCertificatePdf(s |  |
| AcquisitionBondController.cs | 231 | GET | `api/v1/[controller]/{bondId}/lloyds-policy/pdf` | public async Task<ActionResult> GetLloydsPolicyPdf(stri |  |
| AcquisitionBondController.cs | 270 | GET | `api/v1/[controller]/{bondId}/comprehensive-documentation/pdf` | public async Task<ActionResult> GetComprehensiveDocumen |  |
| AcquisitionBondController.cs | 308 | POST | `api/v1/[controller]/{bondId}/sync/cosmosdb` | public async Task<ActionResult> SyncToCosmosDb(string b |  |
| AcquisitionBondController.cs | 339 | POST | `api/v1/[controller]/{bondId}/sync/koreledger` | public async Task<ActionResult> SyncToKoreLedger(string |  |
| AcquisitionBondController.cs | 371 | POST | `api/v1/[controller]/{bondId}/aml-kyc-screening` | public async Task<ActionResult> PerformAmlKycScreening( |  |
| AdminVaultController.cs | 63 | POST | `api/admin/vault/{vaultId}/sync-initialize` | public async Task<IActionResult> SyncAndInitializeVault |  |
| AdminVaultController.cs | 287 | POST | `api/admin/bridge/configure` | public async Task<IActionResult> ConfigureBridge([FromB |  |
| AdminVaultController.cs | 409 | POST | `api/admin/vault/{vaultId}/generate-proof-of-funds-pack` | public async Task<IActionResult> GenerateProofOfFundsPa |  |
| ApexSovereignController.cs | 56 | POST | `api/[controller]/treasury/orchestrate` | public async Task<ActionResult<ApexTreasuryResult>> Orc |  |
| ApexSovereignController.cs | 76 | GET | `api/[controller]/treasury/type/{type}` | public async Task<ActionResult<ApexTreasuryResult>> Get |  |
| ApexSovereignController.cs | 87 | GET | `api/[controller]/treasury/region/{region}` | public async Task<ActionResult<ApexTreasuryResult>> Get |  |
| ApexSovereignController.cs | 98 | GET | `api/[controller]/treasury/tier1-apex` | public async Task<ActionResult<ApexTreasuryResult>> Get |  |
| ApexSovereignController.cs | 114 | POST | `api/[controller]/payment-rails/orchestrate` | public async Task<ActionResult<SovereignPaymentRailResu |  |
| ApexSovereignController.cs | 134 | GET | `api/[controller]/payment-rails/type/{type}` | public async Task<ActionResult<SovereignPaymentRailResu |  |
| ApexSovereignController.cs | 145 | GET | `api/[controller]/payment-rails/instant` | public async Task<ActionResult<SovereignPaymentRailResu |  |
| ApiCompatibilityController.cs | 56 | GET | `api/treasury/transfers` | public async Task<IActionResult> GetTransfersCompat([Fr |  |
| ApiCompatibilityController.cs | 100 | GET | `api/treasury/transfers/{transferId}` | public async Task<IActionResult> GetTransferCompat(stri |  |
| ApiCompatibilityController.cs | 123 | GET | `api/treasury/recipients` | public async Task<IActionResult> GetRecipientsCompat([F |  |
| ApiCompatibilityController.cs | 159 | POST | `api/treasury/webhook` | public IActionResult TreasuryWebhookCompat([FromBody] o |  |
| ApiCompatibilityController.cs | 180 | GET | `api/wallet` | public IActionResult GetWalletsCompat([FromQuery] int p |  |
| ApiCompatibilityController.cs | 181 | GET | `api/wallets` | public IActionResult GetWalletsCompat([FromQuery] int p |  |
| ApiCompatibilityController.cs | 200 | POST | `api/wallet` | public IActionResult CreateWalletCompat([FromBody] obje |  |
| ApiCompatibilityController.cs | 201 | POST | `api/wallets` | public IActionResult CreateWalletCompat([FromBody] obje |  |
| ApprovalController.cs | 87 | POST | `api/[controller]/initiate-payment` | public async Task<IActionResult> InitiatePayment([FromB |  |
| ApprovalController.cs | 901 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ApprovalsV1Controller.cs | 147 | POST | `api/v1/approvals/for-payment` | public async Task<IActionResult> CreateForPayment([From |  |
| ArchitecturalWorkflowController.cs | 239 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| AssetLifecycleController.cs | 1035 | GET | `api/[controller]/nts/{networkTokenId}/audit-trail` | public async Task<IActionResult> ExportTokenAuditTrail( |  |
| AssetLifecycleController.cs | 1207 | POST | `api/[controller]/nts/{networkTokenId}/sovereign-bridge` | public async Task<IActionResult> SovereignBridgeToken(s |  |
| AtomicSettlementController.cs | 50 | POST | `api/[controller]/fednow` | public async Task<IActionResult> ExecuteFedNowSettlemen |  |
| AtomicSettlementController.cs | 65 | POST | `api/[controller]/ripplenet` | public async Task<IActionResult> ExecuteRippleNetSettle |  |
| AtomicSettlementController.cs | 80 | POST | `api/[controller]/cbdc` | public async Task<IActionResult> ExecuteCBDCSettlement( |  |
| AtomicSettlementController.cs | 95 | POST | `api/[controller]/atomic` | public async Task<IActionResult> ExecuteAtomicSettlemen |  |
| AtomicSettlementController.cs | 101 | POST | `api/[controller]/atomic/legacy` | public async Task<IActionResult> ExecuteAtomicSettlemen |  |
| AtomicSettlementController.cs | 118 | POST | `api/[controller]/infinity-settlement` | public async Task<IActionResult> ExecuteInfinityFundSet |  |
| AtomicSettlementController.cs | 132 | POST | `api/[controller]/pre-payment-test` | public async Task<IActionResult> ExecutePrePaymentTest( |  |
| AtomicSettlementController.cs | 145 | POST | `api/[controller]/batch` | public async Task<IActionResult> ExecuteBatchSettlement |  |
| AtomicSettlementController.cs | 160 | POST | `api/[controller]/remediate` | public async Task<IActionResult> RemediateExistingPayme |  |
| AtomicSettlementController.cs | 174 | POST | `api/[controller]/documents/retrieve` | public async Task<IActionResult> RetrievePaymentDocumen |  |
| AtomicSettlementController.cs | 188 | POST | `api/[controller]/documents/download` | public async Task<IActionResult> DownloadPaymentDocumen |  |
| AtomicSettlementController.cs | 201 | GET | `api/[controller]/documents/settlement/{settlementId}` | public async Task<IActionResult> DownloadSettlementDocu |  |
| AtomicSettlementController.cs | 311 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| AtomicSwapController.cs | 43 | POST | `api/[controller]/initiate` | public async Task<IActionResult> Initiate([FromBody] Sw |  |
| AtomicSwapController.cs | 72 | POST | `api/[controller]/{swapId}/accept` | public IActionResult Accept(string swapId) => Conflict( |  |
| AtomicSwapController.cs | 84 | POST | `api/[controller]/{swapId}/claim` | public IActionResult Claim(string swapId, [FromBody] Sw |  |
| AtomicSwapController.cs | 95 | POST | `api/[controller]/{swapId}/refund` | public IActionResult Refund(string swapId) => Conflict( |  |
| AtomicSwapController.cs | 106 | GET | `api/[controller]/{swapId}` | public IActionResult GetSwap(string swapId) => StatusCo |  |
| AtomicVaultTransferController.cs | 25 | POST | `api/v1/vault-transfers/atomic` | public async Task<IActionResult> Transfer( | authz:(Policy = NostroAuthorization.ManagePolicy)] |
| AutoApprovalController.cs | 67 | POST | `api/[controller]/force-execute-approved-payments` | public IActionResult ForceExecuteApprovedPayments() => |  |
| AutoApprovalController.cs | 200 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| BankBridgeController.cs | 347 | POST | `api/v1/[controller]/notify` | public async Task<IActionResult> NotifyBank([FromBody]  |  |
| BankBridgeController.cs | 624 | GET | `api/v1/[controller]/banks` | public IActionResult ListSupportedBanks() | anon |
| BankBridgeController.cs | 649 | POST | `api/v1/[controller]/mt103/retrieve` | public IActionResult RetrieveMt103([FromBody] BankBridg |  |
| BankBridgeController.cs | 719 | POST | `api/v1/[controller]/pop/retrieve` | public IActionResult RetrievePop([FromBody] BankBridgeD |  |
| BankBridgeController.cs | 798 | POST | `api/v1/[controller]/deposit-slip/retrieve` | public IActionResult RetrieveDepositSlip([FromBody] Ban |  |
| BankBridgeController.cs | 833 | POST | `api/v1/[controller]/swift-screen/retrieve` | public IActionResult RetrieveSwiftScreen([FromBody] Ban |  |
| BankBridgeController.cs | 872 | POST | `api/v1/[controller]/mt900/retrieve` | public IActionResult RetrieveMt900([FromBody] BankBridg |  |
| BankBridgeController.cs | 962 | POST | `api/v1/[controller]/mt910/retrieve` | public IActionResult RetrieveMt910([FromBody] BankBridg |  |
| BankBridgeController.cs | 1052 | POST | `api/v1/[controller]/mt950/retrieve` | public IActionResult RetrieveMt950([FromBody] BankBridg |  |
| BankBridgeController.cs | 1137 | POST | `api/v1/[controller]/payroll/mt910/retrieve` | public IActionResult RetrievePayrollMt910([FromBody] Pa |  |
| BankBridgeController.cs | 1245 | POST | `api/v1/[controller]/payroll/mt950/retrieve` | public IActionResult RetrievePayrollMt950([FromBody] Pa |  |
| BankBridgeController.cs | 1398 | POST | `api/v1/[controller]/statement-extract/retrieve` | public IActionResult RetrieveStatementExtract([FromBody |  |
| BankBridgeController.cs | 1480 | POST | `api/v1/[controller]/transfer-slip/retrieve` | public IActionResult RetrieveTransferSlip([FromBody] Ba |  |
| BankBridgeController.cs | 1518 | POST | `api/v1/[controller]/bank-slip/retrieve` | public IActionResult RetrieveBankSlip([FromBody] BankBr |  |
| BankBridgeController.cs | 1556 | POST | `api/v1/[controller]/ack-reply/retrieve` | public IActionResult RetrieveAckReply([FromBody] BankBr |  |
| BankBridgeController.cs | 1591 | POST | `api/v1/[controller]/settlement-confirmation/retrieve` | public IActionResult RetrieveSettlementConfirmation([Fr |  |
| BankBridgeController.cs | 1687 | POST | `api/v1/[controller]/unified-bilateral/retrieve` | public IActionResult RetrieveUnifiedBilateral([FromBody |  |
| BankBridgeController.cs | 1791 | POST | `api/v1/[controller]/force-posting` | public IActionResult ForcePosting([FromBody] ForcePosti |  |
| BankBridgeController.SovereignStack.cs | 225 | POST | `core-bank-documents/bilateral-retrieve` | public IActionResult CoreBankDocumentsBilateralRetrieve |  |
| BankBridgeController.SovereignStack.cs | 275 | POST | `pain001/retrieve` | public IActionResult RetrievePain001([FromBody] BankBri |  |
| BankBridgeController.SovereignStack.cs | 367 | POST | `pacs008/retrieve` | public IActionResult RetrievePacs008([FromBody] BankBri |  |
| BankBridgeController.SovereignStack.cs | 459 | POST | `pain002/retrieve` | public IActionResult RetrievePain002([FromBody] BankBri |  |
| BankBridgeController.SovereignStack.cs | 534 | POST | `pacs002/retrieve` | public IActionResult RetrievePacs002([FromBody] BankBri |  |
| BankDocumentationController.cs | 45 | POST | `api/bank-documentation/pop` | public async Task<IActionResult> GenerateProofOfPayment |  |
| BankDocumentationController.cs | 63 | POST | `api/bank-documentation/deposit-slip` | public async Task<IActionResult> GenerateDepositSlip([F |  |
| BankDocumentationController.cs | 81 | POST | `api/bank-documentation/release-notes` | public async Task<IActionResult> GenerateReleaseNotes([ |  |
| BankDocumentationController.cs | 99 | POST | `api/bank-documentation/mt103-confirmation` | public async Task<IActionResult> GenerateMt103Confirmat |  |
| BankDocumentationController.cs | 135 | POST | `api/bank-documentation/pay-pack` | public async Task<IActionResult> GeneratePayPack([FromB |  |
| BankDocumentationController.cs | 153 | POST | `api/bank-documentation/final-pack` | public async Task<IActionResult> GenerateFinalPack([Fro |  |
| BankDocumentationController.cs | 171 | POST | `api/bank-documentation/remittance-advice` | public async Task<IActionResult> GenerateRemittanceAdvi |  |
| BankDocumentationController.cs | 189 | POST | `api/bank-documentation/ott` | public async Task<IActionResult> GenerateOtt([FromBody] |  |
| BankDocumentationController.cs | 207 | POST | `api/bank-documentation/compliance-certificate` | public async Task<IActionResult> GenerateComplianceCert |  |
| BankDocumentationController.cs | 225 | POST | `api/bank-documentation/blackscreen` | public async Task<IActionResult> GenerateBlackscreen([F |  |
| BankDocumentationController.cs | 243 | POST | `api/bank-documentation/wire-confirmation` | public async Task<IActionResult> GenerateWireConfirmati |  |
| BankDocumentationController.cs | 312 | POST | `api/bank-documentation/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| BankDocumentationController.cs | 339 | POST | `api/bank-documentation/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BankDocumentationController.cs | 365 | POST | `api/bank-documentation/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BankDocumentationController.cs | 377 | POST | `api/bank-documentation/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BankDocumentationController.cs | 389 | POST | `api/bank-documentation/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BankDocumentationController.cs | 401 | POST | `api/bank-documentation/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BankDocumentationController.cs | 437 | GET | `api/bank-documentation/banks` | public IActionResult ListSupportedBanks() | anon |
| BankDocumentController.cs | 27 | GET | `api/v1/bank-documents/banks` | public IActionResult ListBanks() => |  |
| BankDocumentController.cs | 32 | GET | `api/v1/bank-documents/banks/{bankKey}/url` | public IActionResult GetBankUrl(string bankKey) |  |
| BankDocumentController.cs | 42 | POST | `api/v1/bank-documents/banks/{bankKey}/upload` | public async Task<IActionResult> UploadForBank( |  |
| BankingDocumentationUnifiedController.cs | 68 | POST | `api/swift-documentation/mt103` | public IActionResult SwiftMt103([FromBody] JsonElement  |  |
| BankingDocumentationUnifiedController.cs | 73 | POST | `api/swift-documentation/mt910` | public IActionResult SwiftMt910([FromBody] JsonElement  |  |
| BankingDocumentationUnifiedController.cs | 78 | POST | `api/swift-documentation/mt199` | public IActionResult SwiftMt199([FromBody] JsonElement  |  |
| BankingDocumentationUnifiedController.cs | 87 | POST | `api/payment-documentation/generate` | public IActionResult GeneratePaymentDocumentation([From |  |
| BankingDocumentationUnifiedController.cs | 92 | POST | `api/payment-documentation/pop` | public IActionResult GenerateProofOfPayment([FromBody]  |  |
| BankingDocumentationUnifiedController.cs | 115 | POST | `api/bank-documentation/mt103` | public IActionResult BankDocMt103([FromBody] JsonElemen |  |
| BankingDocumentationUnifiedController.cs | 120 | POST | `api/bank-documentation/deposit-slip-branded` | public IActionResult BankDocDepositSlipBranded([FromBod |  |
| BankingDocumentationUnifiedController.cs | 139 | GET | `api/open-banking/account-doc/balance` | public IActionResult GetOpenBankingBalance([FromQuery]  |  |
| BankLetterheadController.cs | 83 | GET | `api/v1/bank-letterhead/templates` | public IActionResult ListTemplates() => Ok(new { |  |
| BankLetterheadController.cs | 113 | GET | `api/v1/bank-letterhead/template/{bankCode}` | public IActionResult GetTemplate(string bankCode) => Ok |  |
| BankLetterheadController.cs | 173 | POST | `api/v1/bank-letterhead/generate/{bankCode}` | public IActionResult GenerateLetterhead(string bankCode |  |
| BankLetterheadController.cs | 215 | POST | `api/v1/bank-letterhead/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| BankLetterheadController.cs | 269 | POST | `api/v1/bank-letterhead/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BankLetterheadController.cs | 321 | POST | `api/v1/bank-letterhead/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BankLetterheadController.cs | 344 | POST | `api/v1/bank-letterhead/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BankLetterheadController.cs | 441 | POST | `api/v1/bank-letterhead/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BankLetterheadController.cs | 513 | GET | `api/v1/bank-letterhead/banks` | public IActionResult ListSupportedBanks() | anon |
| BankLetterheadController.cs | 559 | POST | `api/v1/bank-letterhead/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BankObservationController.cs | 38 | POST | `api/bank-observations/ack` | public Task<IActionResult> Ack([FromBody(EmptyBodyBehav |  |
| BankObservationController.cs | 42 | POST | `api/bank-observations/nostro` | public Task<IActionResult> Nostro([FromBody(EmptyBodyBe |  |
| BankObservationController.cs | 46 | POST | `api/bank-observations/gpi` | public Task<IActionResult> Gpi([FromBody(EmptyBodyBehav |  |
| BankObservationController.cs | 50 | POST | `api/bank-observations/inbound` | public Task<IActionResult> Inbound([FromBody(EmptyBodyB |  |
| BankOfAmericaController.cs | 38 | POST | `api/bank-of-america/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| BankOfAmericaController.cs | 71 | POST | `api/bank-of-america/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| BankOfAmericaController.cs | 115 | POST | `api/bank-of-america/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| BankOfAmericaController.cs | 169 | POST | `api/bank-of-america/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| BankOfAmericaController.cs | 207 | POST | `api/bank-of-america/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| BankOfAmericaController.cs | 267 | POST | `api/bank-of-america/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| BankOfAmericaController.cs | 294 | POST | `api/bank-of-america/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BankOfAmericaController.cs | 320 | POST | `api/bank-of-america/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BankOfAmericaController.cs | 332 | POST | `api/bank-of-america/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BankOfAmericaController.cs | 344 | POST | `api/bank-of-america/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BankOfAmericaController.cs | 356 | POST | `api/bank-of-america/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BankOfAmericaController.cs | 392 | GET | `api/bank-of-america/banks` | public IActionResult ListSupportedBanks() | anon |
| BankOnboardingAdminController.cs | 61 | GET | `api/bank-onboarding-admin/applications` | public async Task<IActionResult> ListApplications( |  |
| BankOnboardingAdminController.cs | 125 | GET | `api/bank-onboarding-admin/applications/{applicationId}` | public async Task<IActionResult> GetApplicationDetail(s |  |
| BankOnboardingAdminController.cs | 209 | POST | `api/bank-onboarding-admin/applications/{applicationId}/review` | public async Task<IActionResult> ReviewApplication( |  |
| BankOnboardingAdminController.cs | 343 | GET | `api/bank-onboarding-admin/applications/{applicationId}/audit` | public async Task<IActionResult> GetAuditTrail(string a |  |
| BankOnboardingAdminController.cs | 451 | POST | `api/bank-onboarding-admin/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| BankOnboardingAdminController.cs | 478 | POST | `api/bank-onboarding-admin/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BankOnboardingAdminController.cs | 504 | POST | `api/bank-onboarding-admin/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BankOnboardingAdminController.cs | 516 | POST | `api/bank-onboarding-admin/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BankOnboardingAdminController.cs | 528 | POST | `api/bank-onboarding-admin/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BankOnboardingAdminController.cs | 540 | POST | `api/bank-onboarding-admin/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BankOnboardingAdminController.cs | 576 | GET | `api/bank-onboarding-admin/banks` | public IActionResult ListSupportedBanks() | anon |
| BankOnboardingController.cs | 75 | POST | `api/onboard` | public async Task<IActionResult> SubmitApplication([Fro |  |
| BankOnboardingController.cs | 661 | GET | `api/onboard/banks` | public IActionResult ListSupportedBanks() | anon |
| BankOnboardingEnhancedController.cs | 239 | POST | `api/onboard/enhanced/uv/run-all` | public async Task<IActionResult> RunAllUvChecks([FromBo |  |
| BankOnboardingEnhancedController.cs | 909 | GET | `api/onboard/enhanced/banks` | public IActionResult ListSupportedBanks() | anon |
| BankProxyController.cs | 57 | POST | `api/v1/bank-proxy/overdraft/activate` | public async Task<IActionResult> ActivateOverdraft([Fro |  |
| BankProxyController.cs | 207 | POST | `api/v1/bank-proxy/channels/refresh` | public IActionResult RefreshChannels([FromBody] JsonEle |  |
| BankProxyController.cs | 229 | POST | `api/v1/bank-proxy/auth/oauth2/token` | public IActionResult IssueToken([FromForm] string grant |  |
| BankRegistrationController.cs | 59 | POST | `api/[controller]/institutional-vault` | public async Task<IActionResult> CreateInstitutionalVau |  |
| BankRegistrationController.cs | 108 | POST | `api/[controller]/sovereign-vault` | public async Task<IActionResult> CreateSovereignVault([ |  |
| BankRegistrationController.cs | 155 | POST | `api/[controller]/register-bank-account` | public async Task<IActionResult> RegisterBankAccount([F | anon |
| BankRegistrationController.cs | 270 | POST | `api/[controller]/generate-callable-bond` | public async Task<IActionResult> GenerateCallableInsura |  |
| BankRegistrationController.cs | 442 | POST | `api/[controller]/link-treasury-account` | public async Task<IActionResult> LinkTreasuryAccount([F | anon |
| BankRegistrationController.cs | 488 | POST | `api/[controller]/pair-bank-account` | public async Task<IActionResult> PairBankAccount([FromB | anon |
| BankRegistrationController.cs | 610 | GET | `api/[controller]/banks` | public IActionResult ListSupportedBanks() | anon |
| BankStatementController.cs | 55 | POST | `api/open-banking/statement/comprehensive` | public async Task<IActionResult> PullComprehensiveBankS | anon |
| BankStatementController.cs | 216 | POST | `api/open-banking/statement/comprehensive/pdf` | public async Task<IActionResult> PullComprehensiveBankS | anon |
| BankStatementController.cs | 286 | GET | `api/open-banking/statement/variants` | public IActionResult GetSupportedVariants() | anon |
| BankStatementController.cs | 374 | POST | `api/open-banking/statement/account-balance` | public async Task<IActionResult> GetAccountBalance([Fro | anon |
| BankStatementController.cs | 456 | POST | `api/open-banking/statement/account-transactions` | public async Task<IActionResult> GetAccountTransactions | anon |
| BankStatementController.cs | 611 | POST | `api/open-banking/statement/standard-bank/operational/comprehensive` | public async Task<IActionResult> PullStandardBankOperat | anon |
| BankStatementController.cs | 754 | POST | `api/open-banking/statement/standard-bank/operational/comprehensive/pdf` | public async Task<IActionResult> PullStandardBankOperat | anon |
| BankStatementController.cs | 927 | POST | `api/open-banking/statement/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| BankStatementController.cs | 954 | POST | `api/open-banking/statement/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BankStatementController.cs | 980 | POST | `api/open-banking/statement/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BankStatementController.cs | 992 | POST | `api/open-banking/statement/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BankStatementController.cs | 1004 | POST | `api/open-banking/statement/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BankStatementController.cs | 1016 | POST | `api/open-banking/statement/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BankStatementController.cs | 1052 | GET | `api/open-banking/statement/banks` | public IActionResult ListSupportedBanks() | anon |
| BarclaysBankController.cs | 44 | POST | `api/bank/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| BarclaysBankController.cs | 74 | POST | `api/bank/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| BarclaysBankController.cs | 104 | POST | `api/bank/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| BarclaysBankController.cs | 134 | POST | `api/bank/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| BarclaysBankController.cs | 164 | POST | `api/bank/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| BarclaysBankController.cs | 208 | POST | `api/bank/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| BarclaysBankController.cs | 235 | POST | `api/bank/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BarclaysBankController.cs | 261 | POST | `api/bank/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BarclaysBankController.cs | 273 | POST | `api/bank/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BarclaysBankController.cs | 285 | POST | `api/bank/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BarclaysBankController.cs | 297 | POST | `api/bank/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BarclaysBankController.cs | 333 | GET | `api/bank/banks` | public IActionResult ListSupportedBanks() | anon |
| BeneficiaryAckController.cs | 50 | POST | `api/ack/tx` | public async Task<ActionResult<BeneficiaryAckResult>> C |  |
| BeneficiaryAckController.cs | 70 | POST | `api/ack/tx/{txId}/ack` | public async Task<ActionResult<BeneficiaryAckResult>> S |  |
| BeneficiaryAckController.cs | 125 | POST | `api/ack/tx/{txId}/reveal` | public async Task<ActionResult<BeneficiaryAckResult>> R |  |
| BeneficiaryAckController.cs | 152 | POST | `api/ack/force-requests` | public async Task<ActionResult<ForceAckPolicyRequest>>  |  |
| BeneficiaryAckController.cs | 175 | POST | `api/ack/force-requests/{requestId}/approvals` | public async Task<ActionResult<ApprovalResult>> Approve |  |
| BeneficiaryAckController.cs | 201 | GET | `api/ack/force-requests/{requestId}` | public async Task<ActionResult<ForceAckPolicyRequest>>  |  |
| BeneficiaryAckController.cs | 218 | GET | `api/ack/force-requests/pending` | public async Task<ActionResult<List<ForceAckPolicyReque |  |
| BeneficiaryAckController.cs | 234 | POST | `api/ack/force-requests/{requestId}/execute` | public async Task<ActionResult<ForceAckResult>> Execute |  |
| BeneficiaryAckController.cs | 272 | POST | `api/ack/force-requests/{requestId}/reject` | public async Task<ActionResult> RejectForceAck( |  |
| BeneficiaryAckController.cs | 376 | POST | `api/ack/webhook/beneficiary-ack` | public async Task<ActionResult<BeneficiaryAckResult>> B |  |
| BhbBankController.cs | 44 | POST | `api/bank/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| BhbBankController.cs | 74 | POST | `api/bank/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| BhbBankController.cs | 104 | POST | `api/bank/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| BhbBankController.cs | 134 | POST | `api/bank/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| BhbBankController.cs | 164 | POST | `api/bank/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| BhbBankController.cs | 208 | POST | `api/bank/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| BhbBankController.cs | 235 | POST | `api/bank/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BhbBankController.cs | 261 | POST | `api/bank/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BhbBankController.cs | 273 | POST | `api/bank/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BhbBankController.cs | 285 | POST | `api/bank/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BhbBankController.cs | 297 | POST | `api/bank/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| BhbBankController.cs | 333 | GET | `api/bank/banks` | public IActionResult ListSupportedBanks() | anon |
| BinanceExchangeController.cs | 105 | POST | `api/v1/exchange/binance/withdraw` | public async Task<IActionResult> Withdraw([FromBody] Bi |  |
| BitcoinController.cs | 551 | GET | `btc/wallet/balance` | public async Task<IActionResult> GetWalletBalance() |  |
| BitcoinController.cs | 585 | GET | `btc/mempool/info` | public async Task<IActionResult> GetMempoolInfo() | anon |
| BitcoinController.cs | 732 | POST | `btc/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| BitcoinSwiftBridgeController.cs | 97 | POST | `api/[controller]/process-bridge-transfer` | public async Task<IActionResult> ProcessBridgeTransfer( |  |
| BitcoinSwiftBridgeController.cs | 297 | POST | `api/[controller]/generate-pacs008` | public async Task<IActionResult> GeneratePACS008([FromB |  |
| BitcoinSwiftBridgeController.cs | 453 | POST | `api/[controller]/validate-bridge` | public async Task<IActionResult> ValidateBridge([FromBo |  |
| BitcoinSwiftBridgeController.cs | 577 | GET | `api/[controller]/pending-reconciliations` | public async Task<IActionResult> GetPendingReconciliati |  |
| BitcoinSwiftBridgeController.cs | 659 | POST | `api/[controller]/reconcile-transfer` | public async Task<IActionResult> ReconcileTransfer([Fro |  |
| BitcoinWalletController.cs | 47 | POST | `api/bitcoin-wallet/pair` | public async Task<IActionResult> PairBitcoinWallet([Fro |  |
| BitcoinWalletController.cs | 87 | GET | `api/bitcoin-wallet/balance/{bitcoinAddress}` | public async Task<IActionResult> GetBalance(string bitc |  |
| BitcoinWalletController.cs | 116 | POST | `api/bitcoin-wallet/sync/ledger` | public async Task<IActionResult> SyncWithLedgerNano([Fr |  |
| BitcoinWalletController.cs | 145 | POST | `api/bitcoin-wallet/sync/exodus` | public async Task<IActionResult> SyncWithExodus([FromBo |  |
| BitcoinWalletController.cs | 174 | POST | `api/bitcoin-wallet/topup/enable` | public async Task<IActionResult> EnableContinualTopUp([ |  |
| BitcoinWalletController.cs | 214 | POST | `api/bitcoin-wallet/topup/execute` | public async Task<IActionResult> ExecuteTopUp([FromBody |  |
| BitcoinWalletController.cs | 247 | POST | `api/bitcoin-wallet/transfer/t0-release` | public async Task<IActionResult> ExecuteT0TransferWithR | anon |
| BitcoinWalletController.cs | 304 | POST | `api/bitcoin-wallet/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| BitcoinWalletController.cs | 331 | POST | `api/bitcoin-wallet/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BitcoinWalletController.cs | 357 | POST | `api/bitcoin-wallet/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BitcoinWalletController.cs | 369 | POST | `api/bitcoin-wallet/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BitcoinWalletController.cs | 381 | POST | `api/bitcoin-wallet/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| BlockchainController.cs | 65 | POST | `api/[controller]/transfer` | public async Task<IActionResult> ExecuteBlockchainTrans | anon |
| BlockchainController.cs | 720 | POST | `api/[controller]/bridge` | public async Task<IActionResult> BridgeTransfer([FromBo |  |
| BlockchainController.cs | 776 | POST | `api/[controller]/atomic-swap` | public async Task<IActionResult> AtomicSwap([FromBody]  |  |
| BofaTreasuryJournalStubController.cs | 36 | POST | `api/v1/treasury/journal-entry` | public Task<IActionResult> PostJournalEntry([FromBody]  |  |
| BofaTreasuryJournalStubController.cs | 41 | POST | `api/treasury/journal/log` | public Task<IActionResult> PostJournalLog([FromBody] Js |  |
| BofaTreasuryJournalStubController.cs | 45 | POST | `api/v1/transfers/execute` | public Task<IActionResult> PostTransfersExecute([FromBo |  |
| BondController.cs | 47 | POST | `api/v1/[controller]/callable-surety` | public async Task<ActionResult<BondCreationResult>> Cre |  |
| BondController.cs | 86 | POST | `api/v1/[controller]/promissory` | public async Task<ActionResult<BondCreationResult>> Cre |  |
| BondController.cs | 126 | POST | `api/v1/[controller]/{bondId}/drawdown/{stageType}` | public async Task<ActionResult> ExecuteDrawdownStage(st |  |
| BondController.cs | 158 | POST | `api/v1/[controller]/{bondId}/dispute` | public async Task<ActionResult<AssayerResolution>> Init |  |
| BondController.cs | 185 | GET | `api/v1/[controller]/{bondId}/certificate/pdf` | public async Task<ActionResult> GetBondCertificatePdf(s |  |
| BondController.cs | 217 | GET | `api/v1/[controller]/{bondId}/lloyds-policy/pdf` | public async Task<ActionResult> GetLloydsPolicyPdf(stri |  |
| BondController.cs | 249 | GET | `api/v1/[controller]/{bondId}/kore-collective-certificate/pdf` | public async Task<ActionResult> GetKoreCollectiveCertif |  |
| BondController.cs | 280 | POST | `api/v1/[controller]/groenewald-kweekkraal-trust` | public async Task<ActionResult<BondCreationResult>> Cre |  |
| BondController.cs | 395 | POST | `api/v1/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| BondController.cs | 457 | POST | `api/v1/[controller]/{bondId}/mature` | public Task<IActionResult> MatureBond(string bondId) => |  |
| BondController.cs | 470 | POST | `api/v1/[controller]/{bondId}/redeem` | public Task<IActionResult> RedeemBond(string bondId) => |  |
| BondController.cs | 483 | POST | `api/v1/[controller]/{bondId}/coupon` | public Task<IActionResult> PayCoupon(string bondId) => |  |
| BondController.cs | 497 | GET | `api/v1/[controller]/list` | public async Task<IActionResult> ListBonds([FromQuery]  |  |
| BondManagementController.cs | 48 | GET | `api/v1/[controller]/search` | public async Task<IActionResult> SearchBonds([FromQuery |  |
| BondManagementController.cs | 74 | POST | `api/v1/[controller]/cede` | public async Task<IActionResult> CedeBond([FromBody] Bo |  |
| BondManagementController.cs | 106 | POST | `api/v1/[controller]/drawdown` | public async Task<IActionResult> DrawdownBond([FromBody |  |
| BondManagementController.cs | 138 | POST | `api/v1/[controller]/call` | public async Task<IActionResult> CallBond([FromBody] Bo |  |
| BondManagementController.cs | 170 | POST | `api/v1/[controller]/claim` | public async Task<IActionResult> ClaimInsurance([FromBo |  |
| BondManagementController.cs | 201 | POST | `api/v1/[controller]/return` | public async Task<IActionResult> ReturnBond([FromBody]  |  |
| BondManagementController.cs | 232 | POST | `api/v1/[controller]/cancel` | public async Task<IActionResult> CancelBond([FromBody]  |  |
| BondManagementController.cs | 263 | GET | `api/v1/[controller]/{bondId}/verify` | public async Task<IActionResult> VerifyBond(string bond |  |
| BondManagementController.cs | 289 | POST | `api/v1/[controller]/tokenize` | public async Task<IActionResult> TokenizeBond([FromBody |  |
| BondManagementController.cs | 320 | POST | `api/v1/[controller]/trade` | public async Task<IActionResult> TradeBondTokens([FromB |  |
| BondManagementController.cs | 351 | POST | `api/v1/[controller]/cashout` | public async Task<IActionResult> CashOutBondTokens([Fro |  |
| BondManagementController.cs | 383 | GET | `api/v1/[controller]/{bondId}/documents/print` | public async Task<IActionResult> PrintAllDocuments(stri |  |
| BondPortalController.cs | 52 | POST | `api/v1/bond-portal/authenticate` | public async Task<ActionResult<ClientAuthResult>> Authe |  |
| BondPortalController.cs | 110 | GET | `api/v1/bond-portal/bonds/search` | public async Task<ActionResult<BondSearchResult>> Searc |  |
| BondPortalController.cs | 157 | GET | `api/v1/bond-portal/bonds/{bondId}` | public async Task<ActionResult<BondDetails>> GetBondDet |  |
| BondPortalController.cs | 188 | POST | `api/v1/bond-portal/bonds/{bondId}/call` | public async Task<ActionResult<BondCallResult>> CallBon |  |
| BondPortalController.cs | 236 | POST | `api/v1/bond-portal/bonds/{bondId}/claim` | public async Task<ActionResult<InsuranceClaimResult>> C |  |
| BondPortalController.cs | 277 | POST | `api/v1/bond-portal/bonds/{bondId}/drawdown` | public async Task<ActionResult<DrawdownResult>> Drawdow |  |
| BondPortalController.cs | 318 | POST | `api/v1/bond-portal/bonds/{bondId}/cede` | public async Task<ActionResult<CedeResult>> CedeBond(st |  |
| BondPortalController.cs | 358 | POST | `api/v1/bond-portal/bonds/{bondId}/verify` | public async Task<ActionResult<VerificationResult>> Ver |  |
| BondPortalController.cs | 392 | POST | `api/v1/bond-portal/bonds/{bondId}/tokenize` | public async Task<ActionResult<TokenizationResult>> Tok |  |
| BondPortalController.cs | 433 | POST | `api/v1/bond-portal/bonds/{bondId}/trade` | public async Task<ActionResult<TradeResult>> TradeBondT |  |
| BondPortalController.cs | 475 | POST | `api/v1/bond-portal/bonds/{bondId}/return` | public async Task<ActionResult<ReturnResult>> ReturnBon |  |
| BondPortalController.cs | 515 | GET | `api/v1/bond-portal/bonds/{bondId}/documents` | public async Task<ActionResult<DocumentListResult>> Get |  |
| BondPortalController.cs | 541 | GET | `api/v1/bond-portal/bonds/{bondId}/documents/{documentType}/pdf` | public async Task<ActionResult> DownloadBondDocument(st |  |
| BondPortalController.cs | 581 | POST | `api/v1/bond-portal/bonds/{bondId}/cash-out` | public async Task<ActionResult<CashOutResult>> CashOutT |  |
| BondPortalController.cs | 621 | POST | `api/v1/bond-portal/create-korechain-acquisition-bond` | public async Task<ActionResult<BondCreationResult>> Cre |  |
| BondPortalController.cs | 734 | POST | `api/v1/bond-portal/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| BondPortalController.cs | 761 | POST | `api/v1/bond-portal/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BondPortalController.cs | 787 | POST | `api/v1/bond-portal/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BondPortalController.cs | 799 | POST | `api/v1/bond-portal/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BondPortalController.cs | 811 | POST | `api/v1/bond-portal/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BondsExtendedController.cs | 50 | POST | `api/bonds/issue` | public async Task<IActionResult> IssueBond([FromBody] B |  |
| BondsExtendedController.cs | 120 | POST | `api/bonds/{bondId}/call` | public async Task<IActionResult> CallBond(string bondId |  |
| BondsExtendedController.cs | 152 | POST | `api/bonds/{bondId}/redeem` | public async Task<IActionResult> RedeemBond(string bond |  |
| BondsExtendedController.cs | 174 | POST | `api/bonds/{bondId}/claim` | public Task<IActionResult> ClaimBond(string bondId) |  |
| BondsExtendedController.cs | 188 | GET | `api/bonds/{bondId}` | public async Task<IActionResult> GetBond(string bondId) |  |
| BondsExtendedController.cs | 215 | GET | `api/bonds/portfolio` | public async Task<IActionResult> GetPortfolio() |  |
| BondsExtendedController.cs | 244 | POST | `api/bonds/{bondId}/coupon-payment` | public async Task<IActionResult> CouponPayment(string b |  |
| BondsExtendedController.cs | 432 | POST | `api/bonds/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| BondsExtendedController.cs | 459 | POST | `api/bonds/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| BondsExtendedController.cs | 485 | POST | `api/bonds/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| BondsExtendedController.cs | 497 | POST | `api/bonds/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| BondsExtendedController.cs | 509 | POST | `api/bonds/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| BounceBackController.cs | 349 | POST | `api/v1/swift/pacs004/dispatch` | public IActionResult DispatchPacs004([FromBody] JsonEle |  |
| BounceBackController.cs | 353 | POST | `api/v1/swift/mt103/dispatch` | public IActionResult DispatchMt103([FromBody] JsonEleme |  |
| BounceBackController.cs | 357 | POST | `api/v1/swift/mt202/dispatch` | public IActionResult DispatchMt202([FromBody] JsonEleme |  |
| BounceBackController.cs | 361 | POST | `api/v1/swift/mt910/dispatch` | public IActionResult DispatchMt910([FromBody] JsonEleme |  |
| BounceBackController.cs | 365 | POST | `api/v1/swift/mt199/dispatch` | public IActionResult DispatchMt199([FromBody] JsonEleme |  |
| BounceBackController.cs | 373 | POST | `api/v1/bank-connector/hsbc-hk/return` | public IActionResult HsbcHkReturn([FromBody] JsonElemen |  |
| BounceBackController.cs | 377 | POST | `api/v1/bank-connector/investec/credit-return` | public IActionResult InvestecCreditReturn([FromBody] Js |  |
| BounceBackController.cs | 394 | POST | `api/v1/coreledger/entries/reverse` | public IActionResult CoreLedgerReverse([FromBody] JsonE |  |
| BounceBackController.cs | 408 | POST | `api/v1/koreledger/reversal` | public IActionResult KoreLedgerReversal([FromBody] Json |  |
| BounceBackController.cs | 437 | POST | `api/v1/universal-visibility/uetr/{uetr}/credit-back` | public IActionResult UvCreditBack(string uetr, [FromBod |  |
| BounceBackController.cs | 441 | POST | `api/v1/railsync/uv/uetr/{uetr}/status` | public IActionResult RailSyncUvStatus(string uetr, [Fro |  |
| BounceBackController.cs | 554 | POST | `api/v1/payments/settle` | public IActionResult PaymentsSettle([FromBody] JsonElem |  |
| BounceBackController.cs | 573 | GET | `api/v1/bounce-back/audit/{uetr}` | public async Task<IActionResult> GetAudit(string uetr) |  |
| CardsController.cs | 40 | POST | `api/cards/orchestrate/activate` | public async Task<IActionResult> ActivateCard([FromBody | anon |
| CardsController.cs | 85 | POST | `api/cards/orchestrate/fund` | public async Task<IActionResult> FundCard([FromBody] Ca | anon |
| CardsController.cs | 206 | POST | `api/cards/lick/authenticate` | public IActionResult LickAuthenticate([FromBody] object |  |
| CardsController.cs | 220 | POST | `api/cards/uv/visibility` | public IActionResult UvVisibility([FromBody] object req |  |
| CardsController.cs | 234 | POST | `api/cards/gfo/execute` | public IActionResult GfoExecute([FromBody] object reque |  |
| CardsController.cs | 248 | POST | `api/cards/cross-integration/sync` | public IActionResult CrossIntegrationSync([FromBody] ob |  |
| CardsController.cs | 262 | POST | `api/cards/orchestrator/execute` | public IActionResult OrchestratorExecute([FromBody] obj |  |
| CardsController.cs | 276 | POST | `api/cards/orchestrate/production-mode` | public async Task<IActionResult> SetProductionMode([Fro |  |
| CardsController.cs | 291 | POST | `api/cards/orchestrate/reload` | public async Task<IActionResult> ReloadCard([FromBody]  |  |
| CardsController.cs | 306 | POST | `api/cards/orchestrate/release` | public async Task<IActionResult> ReleaseCard([FromBody] |  |
| CardsController.cs | 321 | POST | `api/cards/orchestrate/pair` | public async Task<IActionResult> PairCard([FromBody] Ca |  |
| CardsController.cs | 336 | POST | `api/cards/orchestrate/sync` | public async Task<IActionResult> SyncCard([FromBody] Ca |  |
| CardsController.cs | 351 | POST | `api/cards/orchestrate/initialize` | public async Task<IActionResult> InitializeCard([FromBo |  |
| CardsController.cs | 366 | POST | `api/cards/{cardId}/freeze` | public async Task<IActionResult> FreezeCard(string card |  |
| CardsController.cs | 377 | POST | `api/cards/{cardId}/unfreeze` | public async Task<IActionResult> UnfreezeCard(string ca |  |
| CardsController.cs | 388 | POST | `api/cards/{cardId}/deactivate` | public async Task<IActionResult> DeactivateCard(string  |  |
| CardsController.cs | 399 | POST | `api/cards/{cardId}/replace` | public async Task<IActionResult> ReplaceCard(string car |  |
| CardsController.cs | 411 | POST | `api/cards/{cardId}/set-limits` | public async Task<IActionResult> SetCardLimits(string c |  |
| CardsController.cs | 422 | GET | `api/cards/{cardId}/transactions` | public async Task<IActionResult> GetCardTransactions(st |  |
| CardsController.cs | 433 | GET | `api/cards/list` | public async Task<IActionResult> ListCards([FromQuery]  | anon |
| CelestialController.cs | 213 | POST | `api/[controller]/nostro-dominus` | public async Task<IActionResult> ExecuteCelestialNostro |  |
| ChatController.cs | 314 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ClaimImageAnalysisController.cs | 134 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ClaimProcessingController.cs | 225 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ClearingResolutionController.cs | 46 | POST | `api/clearing-resolution/execute` | public async Task<IActionResult> ExecuteLastMileClearin |  |
| ClearingResolutionController.cs | 105 | POST | `api/clearing-resolution/identify-stuck` | public async Task<IActionResult> IdentifyStuckTransacti |  |
| ClearingResolutionController.cs | 152 | POST | `api/clearing-resolution/classify-delay/{transactionReference}` | public async Task<IActionResult> ClassifyDelayCause( |  |
| ClearingResolutionController.cs | 200 | POST | `api/clearing-resolution/generate-ops-instruction` | public async Task<IActionResult> GenerateOpsResolutionI |  |
| ClearingResolutionController.cs | 274 | POST | `api/clearing-resolution/escalate/{transactionReference}` | public async Task<IActionResult> EscalateTransaction( |  |
| ClearingResolutionController.cs | 337 | POST | `api/clearing-resolution/confirm-credit` | public async Task<IActionResult> ConfirmCreditAndClose( |  |
| ClearingResolutionController.cs | 408 | GET | `api/clearing-resolution/report/{resolutionId}` | public async Task<IActionResult> GetResolutionReport( |  |
| ClearingResolutionController.cs | 464 | POST | `api/clearing-resolution/execute-auto` | public async Task<IActionResult> ExecuteAutoResolution( | anon |
| ClearingResolutionController.cs | 506 | POST | `api/clearing-resolution/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| ClearingResolutionController.cs | 533 | POST | `api/clearing-resolution/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| ClearingResolutionController.cs | 559 | POST | `api/clearing-resolution/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| ClearingResolutionController.cs | 571 | POST | `api/clearing-resolution/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| ClearingResolutionController.cs | 583 | POST | `api/clearing-resolution/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| ClientAppsController.cs | 164 | POST | `api/v1/client-apps/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| CoinbaseController.cs | 91 | POST | `api/v1/exchange/coinbase/accounts/{accountId}/send` | public async Task<IActionResult> SendMoney(string accou |  |
| ComplianceController.cs | 109 | POST | `api/[controller]/full-check` | public async Task<IActionResult> RunFullComplianceCheck |  |
| ComplianceController.cs | 132 | POST | `api/[controller]/kyc` | public async Task<IActionResult> RunKycVerification([Fr |  |
| ComplianceController.cs | 155 | POST | `api/[controller]/sanctions/ofac` | public async Task<IActionResult> RunOfacCheck([FromBody |  |
| ComplianceController.cs | 178 | POST | `api/[controller]/sanctions/un` | public async Task<IActionResult> RunUnSanctionsCheck([F |  |
| ComplianceController.cs | 201 | POST | `api/[controller]/sanctions/eu` | public async Task<IActionResult> RunEuSanctionsCheck([F |  |
| ComplianceController.cs | 224 | POST | `api/[controller]/pep` | public async Task<IActionResult> RunPepScreening([FromB |  |
| ComplianceController.cs | 247 | POST | `api/[controller]/sarb` | public async Task<IActionResult> RunSarbCompliance([Fro |  |
| ComplianceController.cs | 270 | POST | `api/[controller]/basel` | public async Task<IActionResult> RunBaselCheck([FromBod |  |
| ComplianceController.cs | 293 | POST | `api/[controller]/source-of-funds` | public async Task<IActionResult> RunSourceOfFundsCheck( |  |
| ComplianceDigestController.cs | 394 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ComprehensiveTraceController.cs | 177 | POST | `api/v1/trace/deep-ledger/{level}` | public IActionResult DeepLedgerTrace(int level, [FromBo |  |
| CoreLedgerAccountsController.BankingBff.cs | 118 | GET | `banking/accounts` | public Task<IActionResult> BankingAccountsQuery([FromQu | anon |
| CoreLedgerAccountsController.BankingBff.cs | 119 | GET | `api/banking/accounts` | public Task<IActionResult> BankingAccountsQuery([FromQu | anon |
| CoreLedgerAccountsController.BankingBff.cs | 120 | GET | `api/v1/banking/accounts` | public Task<IActionResult> BankingAccountsQuery([FromQu | anon |
| CoreLedgerAccountsController.BankingBff.cs | 125 | GET | `banking/accounts/{email}` | public async Task<IActionResult> BankingAccountsByEmail | anon |
| CoreLedgerAccountsController.BankingBff.cs | 126 | GET | `api/banking/accounts/{email}` | public async Task<IActionResult> BankingAccountsByEmail | anon |
| CoreLedgerAccountsController.BankingBff.cs | 127 | GET | `api/v1/banking/accounts/{email}` | public async Task<IActionResult> BankingAccountsByEmail | anon |
| CoreLedgerAccountsController.BankingBff.cs | 182 | GET | `banking/transactions` | public Task<IActionResult> BankingTransactionsQuery( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 183 | GET | `api/banking/transactions` | public Task<IActionResult> BankingTransactionsQuery( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 191 | GET | `banking/transactions/{email}` | public async Task<IActionResult> BankingTransactionsByE | anon |
| CoreLedgerAccountsController.BankingBff.cs | 192 | GET | `api/banking/transactions/{email}` | public async Task<IActionResult> BankingTransactionsByE | anon |
| CoreLedgerAccountsController.BankingBff.cs | 279 | GET | `banking/cards` | public Task<IActionResult> BankingCardsQuery([FromQuery | anon |
| CoreLedgerAccountsController.BankingBff.cs | 280 | GET | `api/banking/cards` | public Task<IActionResult> BankingCardsQuery([FromQuery | anon |
| CoreLedgerAccountsController.BankingBff.cs | 285 | GET | `banking/cards/{email}` | public async Task<IActionResult> BankingCardsByEmail(st | anon |
| CoreLedgerAccountsController.BankingBff.cs | 286 | GET | `api/banking/cards/{email}` | public async Task<IActionResult> BankingCardsByEmail(st | anon |
| CoreLedgerAccountsController.BankingBff.cs | 377 | GET | `banking/linked` | public async Task<IActionResult> BankingLinked([FromQue | anon |
| CoreLedgerAccountsController.BankingBff.cs | 378 | GET | `api/banking/linked` | public async Task<IActionResult> BankingLinked([FromQue | anon |
| CoreLedgerAccountsController.BankingBff.cs | 422 | GET | `banking/balances` | public async Task<IActionResult> BankingBalances([FromQ | anon |
| CoreLedgerAccountsController.BankingBff.cs | 423 | GET | `api/banking/balances` | public async Task<IActionResult> BankingBalances([FromQ | anon |
| CoreLedgerAccountsController.BankingBff.cs | 471 | GET | `banking/statements` | public async Task<IActionResult> BankingStatements( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 472 | GET | `api/banking/statements` | public async Task<IActionResult> BankingStatements( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 511 | GET | `api/banking/payment-rails` | public async Task<IActionResult> BankingPaymentRails( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 512 | GET | `api/korepayx/payment-rails` | public async Task<IActionResult> BankingPaymentRails( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 513 | GET | `api/payment-rails` | public async Task<IActionResult> BankingPaymentRails( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 572 | GET | `api/banking/currencies` | public async Task<IActionResult> BankingCurrencies(Canc | anon |
| CoreLedgerAccountsController.BankingBff.cs | 573 | GET | `api/v1/payments/forumpay/currencies` | public async Task<IActionResult> BankingCurrencies(Canc | anon |
| CoreLedgerAccountsController.BankingBff.cs | 574 | GET | `api/currencies` | public async Task<IActionResult> BankingCurrencies(Canc | anon |
| CoreLedgerAccountsController.BankingBff.cs | 616 | GET | `api/banking/fx/rates` | public async Task<IActionResult> BankingFxRates([FromQu | anon |
| CoreLedgerAccountsController.BankingBff.cs | 617 | GET | `api/v1/fx/rates` | public async Task<IActionResult> BankingFxRates([FromQu | anon |
| CoreLedgerAccountsController.BankingBff.cs | 680 | GET | `api/banking/fx/convert` | public async Task<IActionResult> BankingFxConvert( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 681 | GET | `api/v1/fx/convert` | public async Task<IActionResult> BankingFxConvert( | anon |
| CoreLedgerAccountsController.BankingBff.cs | 736 | GET | `api/banking/transfer-review/contract` | public async Task<IActionResult> BankingTransferReviewC | anon |
| CoreLedgerAccountsController.BankingBff.cs | 746 | POST | `api/banking/insurance/record-assessment` | public async Task<IActionResult> BankingInsuranceRecord | anon |
| CoreLedgerAccountsController.BankingBff.cs | 803 | POST | `api/banking/transfers` | public async Task<IActionResult> BankingTransfer( |  |
| CoreLedgerAccountsController.BankingBff.cs | 804 | POST | `banking/transfers` | public async Task<IActionResult> BankingTransfer( |  |
| CoreLedgerAccountsController.cs | 156 | GET | `api/v1/open-banking/accounts` | public async Task<IActionResult> GetOpenBankingAccounts | anon |
| CoreLedgerAccountsController.cs | 206 | GET | `api/coreledger/accounts/{accountNumber}` | public async Task<IActionResult> GetAccountByNumber(str | anon |
| CoreLedgerAccountsController.cs | 241 | GET | `api/coreledger/accounts/{accountNumber}/properties` | public async Task<IActionResult> ListAccountProperties( | anon |
| CoreLedgerController.cs | 107 | GET | `api/[controller]/progression` | public async Task<IActionResult> GetLedgerProgression() |  |
| CoreLedgerController.cs | 158 | GET | `api/[controller]/bonds-tracking` | public async Task<IActionResult> GetBondsTracking() |  |
| CoreLedgerDepositController.cs | 91 | POST | `api/v1/coreledger/deposit` | public async Task<IActionResult> CreateDeposit() |  |
| CoreLedgerDepositController.cs | 182 | GET | `api/v1/coreledger/deposit/{depositId}` | public IActionResult GetDeposit(string depositId) | anon |
| CoreLedgerDepositController.cs | 193 | GET | `api/v1/coreledger/deposits` | public IActionResult ListDeposits([FromQuery] string? b | anon |
| CoreLedgerDepositController.cs | 204 | POST | `api/v1/coreledger/deposits/bulk` | public IActionResult CreateBulkDeposits([FromBody] Bulk | anon |
| CoreLedgerDepositController.cs | 262 | POST | `api/v1/coreledger/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| CoreLedgerDepositController.cs | 289 | POST | `api/v1/coreledger/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| CoreLedgerDepositController.cs | 315 | POST | `api/v1/coreledger/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| CoreLedgerDepositController.cs | 327 | POST | `api/v1/coreledger/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| CoreLedgerDepositController.cs | 339 | POST | `api/v1/coreledger/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| CreditController.cs | 47 | POST | `api/v1/credit/issue` | public async Task<IActionResult> IssueCredit([FromBody] |  |
| CreditController.cs | 82 | POST | `api/v1/credit/allocate` | public async Task<IActionResult> AllocateCredit([FromBo | anon |
| CreditController.cs | 171 | GET | `api/v1/credit/allocation/{allocationId}` | public async Task<IActionResult> GetAllocation(string a |  |
| CreditController.cs | 205 | GET | `api/v1/credit/allocations/account/{accountNumber}` | public async Task<IActionResult> GetAllocationsByAccoun |  |
| CreditController.cs | 233 | DELETE | `api/v1/credit/allocation/{allocationId}` | public async Task<IActionResult> RevokeAllocation(strin |  |
| CreditController.cs | 268 | GET | `api/v1/credit/pools` | public async Task<IActionResult> GetLiquidityPools(Canc |  |
| CreditController.cs | 296 | GET | `api/v1/credit/pools/{poolId}` | public async Task<IActionResult> GetLiquidityPool(strin |  |
| CreditController.cs | 330 | GET | `api/v1/credit/pools/{poolId}/snapshot` | public async Task<IActionResult> GetPoolSnapshot(string |  |
| CreditController.cs | 364 | GET | `api/v1/credit/pools/{poolId}/allocations` | public async Task<IActionResult> GetPoolAllocations(str |  |
| CreditController.cs | 393 | POST | `api/v1/credit/pools` | public async Task<IActionResult> RegisterPool([FromBody |  |
| CreditController.cs | 470 | POST | `api/v1/credit/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| CreditController.cs | 497 | POST | `api/v1/credit/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| CreditController.cs | 523 | POST | `api/v1/credit/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| CreditController.cs | 535 | POST | `api/v1/credit/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| CreditController.cs | 547 | POST | `api/v1/credit/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| CreditFacilitiesController.cs | 75 | POST | `api/credit-facilities/register-and-fund` | public async Task<IActionResult> RegisterAndFundCreditF |  |
| CreditFacilitiesController.cs | 203 | POST | `api/credit-facilities/activate-existing` | public async Task<IActionResult> ActivateExistingAccoun |  |
| CreditFacilitiesController.cs | 347 | POST | `api/credit-facilities/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| CreditFacilitiesController.cs | 374 | POST | `api/credit-facilities/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| CreditFacilitiesController.cs | 400 | POST | `api/credit-facilities/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| CreditFacilitiesController.cs | 412 | POST | `api/credit-facilities/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| CreditFacilitiesController.cs | 424 | POST | `api/credit-facilities/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| CreditLineActivationController.cs | 83 | POST | `api/[controller]/activate` | public async Task<IActionResult> ActivateCreditLine([Fr |  |
| CreditLineActivationController.cs | 129 | POST | `api/[controller]/activate-bulk` | public async Task<IActionResult> ActivateMultipleCredit |  |
| CreditLineActivationController.cs | 229 | POST | `api/[controller]/activate-all` | public async Task<IActionResult> ActivateAllCreditLines |  |
| CreditLineActivationController.cs | 273 | POST | `api/[controller]/activate-all-internal` | public async Task<IActionResult> ActivateAllCreditLines | anon |
| CrossChainController.cs | 44 | POST | `api/[controller]/transfer` | public async Task<IActionResult> Transfer([FromBody] CC |  |
| CrossChainController.cs | 82 | GET | `api/[controller]/transfer/{transferId}` | public async Task<IActionResult> GetTransfer(string tra |  |
| CrossChainController.cs | 117 | POST | `api/[controller]/verify` | public async Task<IActionResult> VerifyTransfer([FromBo |  |
| CrossModuleIntegrationController.cs | 204 | POST | `api/v1/integration/cross-module/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| CryptoController.cs | 42 | POST | `api/[controller]/transfer` | public async Task<IActionResult> Transfer([FromBody] Cr |  |
| CryptoController.cs | 118 | POST | `api/[controller]/wallet/create` | public async Task<IActionResult> CreateWallet([FromBody |  |
| CryptoController.cs | 140 | POST | `api/[controller]/swap` | public async Task<IActionResult> Swap([FromBody] Crypto |  |
| CryptoWithdrawalController.cs | 47 | POST | `api/v1/crypto/withdraw` | public async Task<IActionResult> WithdrawCrypto([FromBo |  |
| CryptoWithdrawalController.cs | 48 | POST | `api/v1/vaults/withdraw/crypto` | public async Task<IActionResult> WithdrawCrypto([FromBo |  |
| CryptoWithdrawalController.cs | 49 | POST | `api/v1/transfer/crypto-withdraw` | public async Task<IActionResult> WithdrawCrypto([FromBo |  |
| CryptoWithdrawalController.cs | 50 | POST | `api/v1/blockchain/btc/withdraw` | public async Task<IActionResult> WithdrawCrypto([FromBo |  |
| CustomerLayerSettlementsController.cs | 44 | GET | `api/v1/settlements` | public async Task<IActionResult> GetCustomerLayerSettle |  |
| CustomerLayerSettlementsController.cs | 45 | GET | `settlements` | public async Task<IActionResult> GetCustomerLayerSettle |  |
| DashboardController.cs | 199 | GET | `api/[controller]/search-by-uetr/{uetr}` | public async Task<IActionResult> SearchByUetr(string ue |  |
| DashboardController.cs | 248 | GET | `api/[controller]/payment-trace` | public async Task<IActionResult> GetPaymentTraceReport( |  |
| DeploymentConfigController.cs | 218 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| DstarBankOfAmericaController.cs | 44 | POST | `api/bank-of-america/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| DstarBankOfAmericaController.cs | 74 | POST | `api/bank-of-america/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| DstarBankOfAmericaController.cs | 104 | POST | `api/bank-of-america/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| DstarBankOfAmericaController.cs | 134 | POST | `api/bank-of-america/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| DstarBankOfAmericaController.cs | 164 | POST | `api/bank-of-america/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| DstarBankOfAmericaController.cs | 208 | POST | `api/bank-of-america/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| DstarBankOfAmericaController.cs | 235 | POST | `api/bank-of-america/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| DstarBankOfAmericaController.cs | 261 | POST | `api/bank-of-america/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| DstarBankOfAmericaController.cs | 273 | POST | `api/bank-of-america/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| DstarBankOfAmericaController.cs | 285 | POST | `api/bank-of-america/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| DstarBankOfAmericaController.cs | 297 | POST | `api/bank-of-america/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| DstarBankOfAmericaController.cs | 333 | GET | `api/bank-of-america/banks` | public IActionResult ListSupportedBanks() | anon |
| ElectronicSovereignCloudsController.cs | 52 | POST | `api/[controller]/bilateral-settlement` | public async Task<IActionResult> EstablishBilateralSett |  |
| ElectronicSovereignCloudsController.cs | 67 | POST | `api/[controller]/jurisdictional-validation` | public async Task<IActionResult> ValidateJurisdictional |  |
| ElectronicSovereignCloudsController.cs | 147 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| EmergencyPayrollSovereignController.cs | 77 | GET | `api/v1/sovereign/emergency-payroll/{runbookId}/bank-channel-ack` | public IActionResult GetBankChannelAck(string runbookId |  |
| EmergencyPayrollSovereignController.cs | 197 | POST | `api/v1/sovereign/emergency-payroll/{runbookId}/bank-channel-ack` | public async Task<IActionResult> RecordBankChannelAck( |  |
| EmiratesIslamicBankController.cs | 44 | GET | `api/v1/banks/emirates-islamic/cif/{accountNumber}` | public async Task<IActionResult> GetCifInformation(stri |  |
| EmiratesIslamicBankController.cs | 90 | POST | `api/v1/banks/emirates-islamic/cif/{accountNumber}/validate` | public async Task<IActionResult> ValidateCifInformation |  |
| EmiratesIslamicBankController.cs | 145 | POST | `api/v1/banks/emirates-islamic/cif/refresh` | public async Task<IActionResult> RequestCifRefresh([Fro |  |
| EmiratesIslamicBankController.cs | 200 | POST | `api/v1/banks/emirates-islamic/cif/batch` | public async Task<IActionResult> GetCifInformationBatch |  |
| EmiratesIslamicBankController.cs | 287 | POST | `api/v1/banks/emirates-islamic/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| EmiratesIslamicBankController.cs | 314 | POST | `api/v1/banks/emirates-islamic/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| EmiratesIslamicBankController.cs | 340 | POST | `api/v1/banks/emirates-islamic/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| EmiratesIslamicBankController.cs | 352 | POST | `api/v1/banks/emirates-islamic/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| EmiratesIslamicBankController.cs | 364 | POST | `api/v1/banks/emirates-islamic/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| EmiratesIslamicBankController.cs | 409 | POST | `api/v1/banks/emirates-islamic/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc | anon |
| EmiratesIslamicBankController.cs | 445 | GET | `api/v1/banks/emirates-islamic/banks` | public IActionResult ListSupportedBanks() | anon |
| EnterpriseController.cs | 157 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| EnterpriseMasterController.cs | 357 | POST | `api/v1/enterprise/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| EntryToEntryController.cs | 52 | POST | `e2e/v1/seal` | public async Task<IActionResult> SealE2ETransaction([Fr |  |
| EntryToEntryController.cs | 97 | POST | `e2e/v1/ending-settlement` | public async Task<IActionResult> ProcessEndingSettlemen | anon |
| EntryToEntryController.cs | 163 | POST | `e2e/v1/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| EscrowController.cs | 56 | POST | `api/[controller]/create` | public Task<IActionResult> CreateEscrow([FromBody] Crea |  |
| EscrowController.cs | 77 | POST | `api/[controller]/{escrowId}/fund` | public Task<IActionResult> FundEscrow(string escrowId,  |  |
| EscrowController.cs | 95 | POST | `api/[controller]/{escrowId}/release` | public Task<IActionResult> ReleaseEscrow(string escrowI |  |
| EscrowController.cs | 111 | POST | `api/[controller]/conclude` | public Task<IActionResult> ConcludeEscrow([FromBody] Co |  |
| EscrowController.cs | 130 | GET | `api/[controller]/{escrowId}` | public async Task<IActionResult> GetEscrow(string escro |  |
| EscrowController.cs | 151 | POST | `api/[controller]/{escrowId}/verify-condition` | public Task<IActionResult> VerifyCondition(string escro |  |
| EscrowController.cs | 169 | POST | `api/[controller]/{escrowId}/dispute` | public Task<IActionResult> RaiseDispute(string escrowId |  |
| EscrowController.cs | 186 | POST | `api/[controller]/{escrowId}/rollback` | public Task<IActionResult> RollbackEscrow(string escrow |  |
| EscrowController.cs | 353 | POST | `api/[controller]/{escrowId}/lock` | public async Task<IActionResult> LockEscrow(string escr |  |
| EscrowController.cs | 365 | POST | `api/[controller]/{escrowId}/extend` | public async Task<IActionResult> ExtendEscrow(string es |  |
| EscrowController.cs | 376 | GET | `api/[controller]/{escrowId}/audit-trail` | public async Task<IActionResult> GetAuditTrail(string e |  |
| EscrowController.cs | 387 | GET | `api/[controller]/{escrowId}/settlement-preview` | public async Task<IActionResult> GetSettlementPreview(s |  |
| EscrowController.cs | 399 | POST | `api/[controller]/{escrowId}/multisig-approve` | public Task<IActionResult> MultisigApprove(string escro |  |
| EscrowSettlementController.cs | 35 | POST | `api/escrow/ops/settlement/initiate` | public async Task<IActionResult> InitiateEscrowSettleme | anon |
| EscrowSettlementController.cs | 82 | GET | `api/escrow/ops/settlement/monitor/{uetr}` | public async Task<IActionResult> MonitorBankCreditConfi | anon |
| EscrowSettlementController.cs | 113 | POST | `api/escrow/ops/settlement/release/{escrowId}` | public async Task<IActionResult> ExecuteMultisigRelease |  |
| EscrowSettlementController.cs | 144 | POST | `api/escrow/ops/settlement/portal/{escrowId}` | public async Task<IActionResult> UpdateClientPortal( |  |
| EscrowSettlementController.cs | 169 | POST | `api/escrow/ops/settlement/sign-off` | public async Task<IActionResult> ExecuteSignOff( | anon |
| EscrowSettlementController.cs | 212 | POST | `api/escrow/ops/settlement/rollback` | public async Task<IActionResult> ExecuteRollback( |  |
| EscrowSettlementController.cs | 240 | POST | `api/escrow/ops/postpaymentreport` | public async Task<IActionResult> GeneratePostPaymentRep |  |
| EscrowSettlementController.cs | 308 | POST | `api/escrow/ops/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| EscrowSettlementController.cs | 335 | POST | `api/escrow/ops/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| EscrowSettlementController.cs | 361 | POST | `api/escrow/ops/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| EscrowSettlementController.cs | 373 | POST | `api/escrow/ops/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| EscrowSettlementController.cs | 385 | POST | `api/escrow/ops/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| EvidencePackOpsController.cs | 52 | POST | `api/v1/ops/evidence/deal-finality-pack/generate` | public Task<IActionResult> GenerateDealFinalityPack( | anon |
| ExpertModeController.cs | 592 | POST | `api/expert/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| FinancialTruthController.cs | 58 | POST | `api/v1/financial-truth/apo/set-ledger-state` | public async Task<IActionResult> SetLedgerState([FromBo |  |
| FinancialTruthController.cs | 190 | GET | `api/v1/financial-truth/double-credit/check/{transactionId}` | public async Task<IActionResult> CheckDoubleCredit(stri |  |
| FinancialTruthController.cs | 206 | POST | `api/v1/financial-truth/settlement/verify` | public async Task<IActionResult> VerifySettlement([From |  |
| FinancialTruthController.cs | 222 | POST | `api/v1/financial-truth/settlement/verify-pasa` | public async Task<IActionResult> VerifyPASARail([FromBo |  |
| FinancialTruthController.cs | 237 | GET | `api/v1/financial-truth/settlement/truth-status` | public async Task<IActionResult> GetSettlementTruthStat |  |
| FinancialTruthController.cs | 268 | POST | `api/v1/financial-truth/enforce` | public async Task<IActionResult> EnforceFinancialTruth( |  |
| FinancialTruthController.cs | 284 | POST | `api/v1/financial-truth/validate-money` | public async Task<IActionResult> ValidateMoneyExists([F |  |
| FlashLoanController.cs | 103 | POST | `api/flashloan/{loanId}/settle` | public async Task<IActionResult> Settle(string loanId) |  |
| FlashLoanController.cs | 147 | GET | `api/flashloan/pools` | public async Task<IActionResult> GetPools() |  |
| FleetCorridorController.cs | 27 | POST | `api/v1/fleet/corridors/metrobank/handoff` | public async Task<IActionResult> MetrobankHandoff([From | anon |
| FleetGovernanceController.cs | 258 | POST | `api/v1/fleet/governance/training/attest` | public async Task<IActionResult> AttestTraining([FromBo |  |
| FnbEWalletController.cs | 57 | POST | `api/[controller]/send` | public async Task<ActionResult<FnbEWalletResult>> SendE |  |
| FnbEWalletController.cs | 135 | POST | `api/[controller]/cancel/{operationId}` | public async Task<ActionResult<FnbEWalletResult>> Cance |  |
| FnbEWalletController.cs | 319 | GET | `api/[controller]/banks` | public IActionResult ListSupportedBanks() | anon |
| FnbIso20022Controller.cs | 31 | POST | `api/v1/fnb/iso20022/initiate` | public async Task<IActionResult> Initiate([FromBody] Fn |  |
| FnbIso20022Controller.cs | 41 | POST | `api/v1/fnb/iso20022/4one7/dispatch` | public async Task<IActionResult> DispatchFourOne7([From |  |
| FnbIso20022Controller.cs | 62 | GET | `api/v1/fnb/iso20022/acks/{uetr}` | public IActionResult GetAcks(string uetr) | anon |
| FnbIso20022Controller.cs | 71 | POST | `api/v1/fnb/iso20022/inbound/pain002` | public async Task<IActionResult> InboundPain002([FromBo | anon |
| FnbIso20022Controller.cs | 87 | POST | `api/v1/fnb/iso20022/inbound/pacs002` | public async Task<IActionResult> InboundPacs002([FromBo | anon |
| FnbPaymentsController.cs | 33 | POST | `api/v1/fnb/payments/rtc` | public async Task<IActionResult> SubmitRtc([FromBody] F |  |
| FnbPaymentsController.cs | 40 | POST | `api/v1/fnb/payments/immediate` | public async Task<IActionResult> SubmitImmediate([FromB |  |
| FnbPaymentsController.cs | 47 | POST | `api/v1/fnb/eft/payments` | public async Task<IActionResult> SubmitEft([FromBody] F |  |
| FnbPaymentsController.cs | 72 | GET | `api/v1/fnb/payments/history` | public async Task<IActionResult> GetHistory( |  |
| FNBTreasuryController.cs | 37 | POST | `api/v1/fnb/treasury/execute-flow` | public async Task<IActionResult> ExecuteFlow( |  |
| FNBTreasuryController.cs | 69 | POST | `api/v1/fnb/treasury/execute-bound-flow` | public async Task<IActionResult> ExecuteBoundFlow( |  |
| ForcedCreditController.cs | 58 | POST | `api/v1/forced-credit/apply-all` | public async Task<IActionResult> ApplyForcedCreditAll([ |  |
| ForcedCreditController.cs | 164 | POST | `api/v1/forced-credit/emergency-override` | public async Task<IActionResult> EmergencyOverride([Fro |  |
| ForcedCreditController.cs | 194 | GET | `api/v1/forced-credit/list` | public async Task<IActionResult> ListForcedCredits( |  |
| ForcedCreditController.cs | 229 | GET | `api/v1/forced-credit/{id:guid}` | public async Task<IActionResult> GetForcedCreditById(Gu |  |
| ForcedCreditController.cs | 250 | GET | `api/v1/forced-credit/by-correlation/{correlationId}` | public async Task<IActionResult> GetForcedCreditByCorre |  |
| ForcedCreditController.cs | 288 | GET | `api/v1/forced-credit/by-classification/{classification}` | public async Task<IActionResult> GetForcedCreditsByClas |  |
| ForcedCreditController.cs | 305 | GET | `api/v1/forced-credit/summary` | public async Task<IActionResult> GetForcedCreditSummary |  |
| ForcedCreditController.cs | 322 | GET | `api/v1/forced-credit/{id:guid}/trace` | public async Task<IActionResult> TraceForcedCredit(Guid |  |
| ForcedCreditController.cs | 349 | POST | `api/v1/forced-credit/{id:guid}/fix` | public async Task<IActionResult> FixForcedCredit(Guid i |  |
| ForcedCreditController.cs | 378 | POST | `api/v1/forced-credit/{id:guid}/push-to-settlement` | public async Task<IActionResult> PushToUniversalSettlem |  |
| ForcedCreditController.cs | 405 | POST | `api/v1/forced-credit/{id:guid}/release-from-suspense` | public async Task<IActionResult> ReleaseFromSuspense(Gu |  |
| ForcedCreditController.cs | 432 | POST | `api/v1/forced-credit/{id:guid}/trigger-posting-authority` | public async Task<IActionResult> TriggerPostingAuthorit |  |
| ForcedCreditController.cs | 459 | POST | `api/v1/forced-credit/{id:guid}/sync-visibility` | public async Task<IActionResult> SyncVisibility(Guid id |  |
| ForcedCreditController.cs | 486 | POST | `api/v1/forced-credit/{id:guid}/apply-lick-signatures` | public async Task<IActionResult> ApplyLickSignatures(Gu |  |
| ForcedCreditController.cs | 568 | POST | `api/v1/forced-credit/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ForcedCreditController.cs | 580 | POST | `api/v1/forced-credit/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| ForcedCreditController.cs | 607 | POST | `api/v1/forced-credit/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| ForcedCreditController.cs | 633 | POST | `api/v1/forced-credit/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| ForcedCreditController.cs | 645 | POST | `api/v1/forced-credit/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| ForcedCreditController.cs | 657 | POST | `api/v1/forced-credit/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| ForumPayController.cs | 47 | GET | `api/v1/payments/forumpay/currencies` | public async Task<IActionResult> GetCurrencies(Cancella | anon |
| ForumPayController.cs | 59 | GET | `api/v1/payments/forumpay/rate` | public async Task<IActionResult> GetRate([FromQuery] st | anon |
| ForumPayController.cs | 74 | POST | `api/v1/payments/forumpay/payment/start` | public async Task<IActionResult> StartPayment([FromBody | anon |
| ForumPayController.cs | 87 | GET | `api/v1/payments/forumpay/payment/{paymentId}` | public async Task<IActionResult> CheckPayment(string pa |  |
| ForumPayController.cs | 98 | POST | `api/v1/payments/forumpay/payment/{paymentId}/cancel` | public async Task<IActionResult> CancelPayment(string p |  |
| ForumPayController.cs | 109 | POST | `api/v1/payments/forumpay/payment/{paymentId}/refund` | public async Task<IActionResult> RequestRefund(string p |  |
| ForumPayController.cs | 130 | POST | `api/v1/payments/forumpay/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| ForumPayController.cs | 133 | POST | `api/v1/payments/forumpay/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody | anon |
| ForumPayController.cs | 136 | POST | `api/v1/payments/forumpay/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  | anon |
| ForumPayController.cs | 139 | POST | `api/v1/payments/forumpay/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ | anon |
| ForumPayController.cs | 142 | POST | `api/v1/payments/forumpay/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| FrontlinersController.cs | 148 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| GbccAuthorityController.cs | 78 | GET | `api/v1/gbcc/bank-sla/{bankCode}` | public IActionResult GetBankSla(string bankCode) => Ok( |  |
| GbccAuthorityController.cs | 99 | POST | `api/v1/gbcc/enforce/spendability` | public async Task<IActionResult> EnforceSpendability([F |  |
| GbccAuthorityController.cs | 133 | POST | `api/v1/gbcc/enforce/destination-finality` | public async Task<IActionResult> EnforceDestinationFina |  |
| GbccAuthorityController.cs | 166 | POST | `api/v1/gbcc/force-withdrawal/{bankCode}` | public async Task<IActionResult> ForceWithdrawal(string |  |
| GbccAuthorityController.cs | 203 | POST | `api/v1/gbcc/route-downgrade/{bankCode}` | public async Task<IActionResult> RouteDowngrade(string  |  |
| GbccAuthorityController.cs | 237 | POST | `api/v1/gbcc/regulator-pack/{bankCode}` | public async Task<IActionResult> GenerateRegulatorPack( |  |
| GBCCComplianceEnforcementController.cs | 77 | POST | `api/v1/gbcc/compliance/sentinel/command` | public async Task<IActionResult> IssueSentinelCommand([ |  |
| GBCCComplianceEnforcementController.cs | 106 | GET | `api/v1/gbcc/compliance/accountability/{bankSwift}` | public async Task<IActionResult> GetBankAccountability( |  |
| GBCCComplianceEnforcementController.cs | 114 | POST | `api/v1/gbcc/compliance/accountability/event` | public async Task<IActionResult> RecordAccountabilityEv |  |
| GBCCComplianceEnforcementController.cs | 132 | GET | `api/v1/gbcc/compliance/accountability/{bankSwift}/behavior-index` | public async Task<IActionResult> GetBankBehaviorIndex(s |  |
| GBCCComplianceEnforcementController.cs | 139 | GET | `api/v1/gbcc/compliance/accountability/behavior-indices/all` | public async Task<IActionResult> GetAllBankBehaviorIndi |  |
| GBCCComplianceEnforcementController.cs | 150 | POST | `api/v1/gbcc/compliance/withdrawal/execute` | public async Task<IActionResult> ExecuteWithdrawal([Fro |  |
| GBCCComplianceEnforcementController.cs | 168 | GET | `api/v1/gbcc/compliance/withdrawal/template/{bankSwift}` | public async Task<IActionResult> GetWithdrawalTemplate( |  |
| GBCCComplianceEnforcementController.cs | 175 | GET | `api/v1/gbcc/compliance/withdrawal/templates` | public async Task<IActionResult> GetAllWithdrawalTempla |  |
| GBCCComplianceEnforcementController.cs | 204 | GET | `api/v1/gbcc/compliance/regulator/eligibility/{bankSwift}` | public async Task<IActionResult> CheckDispatchEligibili |  |
| GBCCComplianceEnforcementController.cs | 222 | POST | `api/v1/gbcc/compliance/corridor/{corridorId}/heal` | public async Task<IActionResult> HealCorridor(string co |  |
| GBCCController.cs | 262 | POST | `api/[controller]/ack/process` | public async Task<IActionResult> ProcessBankACK( |  |
| GBCCController.cs | 304 | GET | `api/[controller]/sla/check/{demandId}` | public async Task<IActionResult> CheckSLABreach(string  |  |
| GBCCController.cs | 425 | GET | `api/[controller]/system-control` | public async Task<IActionResult> GetSystemControlConfig |  |
| GBCCOperationalAuthorityController.cs | 162 | POST | `api/gbcc/authority/toeb/restart` | public async Task<IActionResult> RestartTreasuryEscalat | anon |
| GBCCOperationalAuthorityController.cs | 250 | POST | `api/gbcc/authority/fpa/manual-credit` | public async Task<IActionResult> IssueManualCreditConfi | anon |
| GBCCOperationalAuthorityController.cs | 300 | POST | `api/gbcc/authority/fpa/ledger-override` | public async Task<IActionResult> RequestLedgerOverride( |  |
| GBCCOperationalAuthorityController.cs | 396 | POST | `api/gbcc/authority/cbto/trace` | public async Task<IActionResult> TraceCorrespondentBank |  |
| GBCCOpsDashboardController.BankAcks.cs | 12 | GET | `bank-acks/pending` | public IActionResult GetPendingBankAcks() | anon |
| GBCCOpsDashboardController.cs | 150 | GET | `api/gbcc/ops/bank-onepager/{bankCode}` | public async Task<IActionResult> GetBankOnePager(string |  |
| GBCCPerBankAutomationController.cs | 27 | GET | `api/v1/gbcc/automation/profile/{bankCode}` | public async Task<IActionResult> GetBankProfile(string  |  |
| GBCCPerBankAutomationController.cs | 43 | GET | `api/v1/gbcc/automation/profiles/all` | public async Task<IActionResult> GetAllBankProfiles(Can |  |
| GBCCPerBankAutomationController.cs | 70 | POST | `api/v1/gbcc/automation/sla/evaluate` | public async Task<IActionResult> EvaluateSlaBreach([Fro |  |
| GBCCPerBankAutomationController.cs | 90 | GET | `api/v1/gbcc/automation/routing/{bankCode}` | public async Task<IActionResult> EvaluateRouting(string |  |
| GBCCPerBankAutomationController.cs | 98 | GET | `api/v1/gbcc/automation/routing/{bankCode}/auto-downgrade` | public async Task<IActionResult> ShouldAutoDowngrade(st |  |
| GBCCPerBankAutomationController.cs | 105 | GET | `api/v1/gbcc/automation/regulator/{bankCode}/auto-send` | public async Task<IActionResult> ShouldEnableAutoRegula |  |
| GenesisCelestialPortalController.cs | 181 | POST | `api/portal/correlation/propagate` | public async Task<IActionResult> PropagatePortalCorrela | anon |
| GenesisCelestialPortalController.cs | 555 | POST | `api/portal/cronjob/orchestrate` | public async Task<IActionResult> OrchestratePortalCronJ | anon |
| GenesisController.cs | 48 | POST | `api/[controller]/seal` | public async Task<IActionResult> Seal([FromBody] Create |  |
| GenesisController.cs | 242 | POST | `api/[controller]/verify` | public async Task<IActionResult> Verify([FromBody] Veri | anon |
| GfoController.cs | 440 | POST | `api/v1/gfo/execute/gfo-reconcile` | public async Task<IActionResult> GfoReconcile([FromBody |  |
| GfoController.cs | 776 | POST | `api/v1/gfo/execute/gfo-anchor` | public async Task<IActionResult> GfoAnchor([FromBody] o |  |
| GfoController.cs | 888 | POST | `api/v1/gfo/execute/forced-index-reset` | public async Task<IActionResult> ForcedIndexReset([From |  |
| GfoController.cs | 944 | POST | `api/v1/gfo/execute/forced-node-recalibrate` | public async Task<IActionResult> ForcedNodeRecalibrate( |  |
| GfoController.cs | 1000 | POST | `api/v1/gfo/execute/forced-finalize` | public async Task<IActionResult> ForcedFinalize([FromBo |  |
| GfoForcedOperationsController.cs | 141 | GET | `api/v1/gfo-ops//api/v1/payments/pending` | public async Task<IActionResult> GetPaymentsPending() |  |
| GfoForcedOperationsController.cs | 148 | GET | `api/v1/gfo-ops//api/v1/payments/incomplete` | public async Task<IActionResult> GetPaymentsIncomplete( |  |
| GfoForcedOperationsController.cs | 155 | GET | `api/v1/gfo-ops//api/v1/payments/blocked` | public async Task<IActionResult> GetPaymentsBlocked() |  |
| GfoForcedOperationsController.cs | 162 | GET | `api/v1/gfo-ops//api/v1/payments/failed` | public async Task<IActionResult> GetPaymentsFailed() |  |
| GfoForcedOperationsController.cs | 169 | GET | `api/v1/gfo-ops//api/v1/payments/processing` | public async Task<IActionResult> GetPaymentsProcessing( |  |
| GfoForcedOperationsController.cs | 176 | GET | `api/v1/gfo-ops//api/v1/payments/settled` | public async Task<IActionResult> GetPaymentsSettled() |  |
| GfoForcedOperationsController.cs | 203 | GET | `api/v1/gfo-ops//api/v1/vault/transfers/pending` | public async Task<IActionResult> GetVaultTransfersPendi |  |
| GfoForcedOperationsController.cs | 223 | GET | `api/v1/gfo-ops//api/v1/escrow/active` | public async Task<IActionResult> GetEscrowActive() |  |
| GfoForcedOperationsController.cs | 243 | POST | `api/v1/gfo-ops//api/v1/payments/promote-to-live` | public async Task<IActionResult> PromoteToLive([FromBod | anon |
| GfoForcedOperationsController.cs | 302 | POST | `api/v1/gfo-ops//api/v1/ledger/force-post` | public async Task<IActionResult> ForcedPost([FromBody]  |  |
| GfoForcedOperationsController.cs | 321 | POST | `api/v1/gfo-ops//api/v1/visibility/force-visible` | public IActionResult ForcedVisible([FromBody] JsonEleme |  |
| GfoForcedOperationsController.cs | 339 | POST | `api/v1/gfo-ops//api/v1/reconciliation/force-reconcile` | public IActionResult ForcedReconcile([FromBody] JsonEle |  |
| GfoForcedOperationsController.cs | 357 | POST | `api/v1/gfo-ops//api/v1/acknowledgment/force-ack` | public IActionResult ForcedAcknowledge([FromBody] JsonE |  |
| GfoForcedOperationsController.cs | 374 | POST | `api/v1/gfo-ops//api/v1/confirmation/force-confirm` | public IActionResult ForcedConfirm([FromBody] JsonEleme |  |
| GfoForcedOperationsController.cs | 391 | POST | `api/v1/gfo-ops//api/v1/broadcast/force-broadcast` | public IActionResult ForcedBroadcast([FromBody] JsonEle |  |
| GfoForcedOperationsController.cs | 417 | POST | `api/v1/gfo-ops//api/v1/visibility/lift-blanket` | public IActionResult ForcedVisibilityLiftBlanket([FromB |  |
| GfoForcedOperationsController.cs | 435 | POST | `api/v1/gfo-ops//api/v1/ledger/force-merge` | public IActionResult ForcedLedgerMerge([FromBody] JsonE |  |
| GfoForcedOperationsController.cs | 453 | POST | `api/v1/gfo-ops//api/v1/settlement/force-settle` | public async Task<IActionResult> ForcedSettle([FromBody |  |
| GfoForcedOperationsController.cs | 738 | POST | `api/v1/gfo-ops//api/v1/vault/force-release` | public IActionResult ForcedRelease([FromBody] JsonEleme |  |
| GfoForcedOperationsController.cs | 756 | POST | `api/v1/gfo-ops//api/v1/credit/force-credit` | public IActionResult ForcedCredit([FromBody] JsonElemen |  |
| GfoForcedOperationsController.cs | 774 | POST | `api/v1/gfo-ops//api/v1/compliance/force-validate` | public IActionResult ForcedValidate([FromBody] JsonElem |  |
| GfoForcedOperationsController.cs | 793 | POST | `api/v1/gfo-ops//api/v1/integration/force-integrate` | public IActionResult ForcedIntegrate([FromBody] JsonEle |  |
| GfoForcedOperationsController.cs | 813 | POST | `api/v1/gfo-ops//api/v1/index/force-reset` | public IActionResult ForcedIndexReset([FromBody] JsonEl |  |
| GfoForcedOperationsController.cs | 832 | POST | `api/v1/gfo-ops//api/v1/node/force-recalibrate` | public IActionResult ForcedNodeRecalibrate([FromBody] J |  |
| GfoForcedOperationsController.cs | 852 | POST | `api/v1/gfo-ops//api/v1/finalize/force-commit` | public IActionResult ForcedFinalize([FromBody] JsonElem |  |
| GfoForcedOperationsController.cs | 877 | POST | `api/v1/gfo-ops//api/v1/sync/force-sync` | public IActionResult ForcedSync([FromBody] JsonElement  |  |
| GfoForcedOperationsController.cs | 896 | POST | `api/v1/gfo-ops//api/v1/resync/force-resync` | public async Task<IActionResult> ForcedKipResync([FromB |  |
| GfoForcedOperationsController.cs | 1045 | POST | `api/v1/gfo-ops//api/v1/escrow/force-release` | public IActionResult ForcedEscrowRelease([FromBody] Jso |  |
| GlobalBankLedgerSyncController.cs | 53 | POST | `api/global-bank-ledger-sync/sync-all` | public async Task<ActionResult<GlobalBankSyncResult>> S |  |
| GlobalBankLedgerSyncController.cs | 92 | POST | `api/global-bank-ledger-sync/sync-all-auto` | public async Task<IActionResult> SyncWithAllBanksAuto(C |  |
| GlobalBankLedgerSyncController.cs | 129 | POST | `api/global-bank-ledger-sync/sync/{bankCode}` | public async Task<ActionResult<GlobalBankSyncResult>> S |  |
| GlobalBankLedgerSyncController.cs | 168 | GET | `api/global-bank-ledger-sync/verify-connectivity` | public async Task<ActionResult<GlobalBankConnectivityRe | anon |
| GlobalBankLedgerSyncController.cs | 208 | POST | `api/global-bank-ledger-sync/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| GlobalBankLedgerSyncController.cs | 235 | POST | `api/global-bank-ledger-sync/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| GlobalBankLedgerSyncController.cs | 261 | POST | `api/global-bank-ledger-sync/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| GlobalBankLedgerSyncController.cs | 273 | POST | `api/global-bank-ledger-sync/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| GlobalBankLedgerSyncController.cs | 285 | POST | `api/global-bank-ledger-sync/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| GlobalBankLedgerSyncController.cs | 296 | GET | `api/global-bank-ledger-sync/bank-status` | public async Task<IActionResult> GetBankSyncStatus() => |  |
| GlobalBankLedgerSyncController.cs | 307 | POST | `api/global-bank-ledger-sync/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| GlobalBankLedgerSyncController.cs | 343 | GET | `api/global-bank-ledger-sync/banks` | public IActionResult ListSupportedBanks() | anon |
| GlobalClearingResolutionController.cs | 45 | POST | `api/global-clearing-resolution/execute` | public async Task<IActionResult> ExecuteGlobalClearingR |  |
| GlobalClearingResolutionController.cs | 107 | GET | `api/global-clearing-resolution/visibility-report` | public async Task<IActionResult> GetGlobalVisibilityRep |  |
| GlobalClearingResolutionController.cs | 142 | POST | `api/global-clearing-resolution/sync-ledgers/{resolutionId}` | public async Task<IActionResult> SyncAllLedgers( |  |
| GlobalClearingResolutionController.cs | 201 | POST | `api/global-clearing-resolution/broadcast-ull/{resolutionId}` | public async Task<IActionResult> BroadcastToAllULLTarge |  |
| GlobalClearingResolutionController.cs | 266 | POST | `api/global-clearing-resolution/execute-gfo/{resolutionId}` | public async Task<IActionResult> ExecuteGFOProtocol( |  |
| GlobalClearingResolutionController.cs | 357 | POST | `api/global-clearing-resolution/execute-auto` | public async Task<IActionResult> ExecuteAutoGlobalResol | anon |
| GlobalClearingResolutionController.cs | 401 | POST | `api/global-clearing-resolution/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| GlobalClearingResolutionController.cs | 428 | POST | `api/global-clearing-resolution/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| GlobalClearingResolutionController.cs | 454 | POST | `api/global-clearing-resolution/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| GlobalClearingResolutionController.cs | 466 | POST | `api/global-clearing-resolution/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| GlobalClearingResolutionController.cs | 478 | POST | `api/global-clearing-resolution/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| GlobalCompletePostTransferController.cs | 55 | POST | `api/[controller]/execute` | public async Task<IActionResult> ExecutePostTransferWor |  |
| GlobalCompletePostTransferController.cs | 105 | POST | `api/[controller]/execute-batch` | public async Task<IActionResult> ExecutePostTransferWor |  |
| GlobalCompletePostTransferController.cs | 149 | POST | `api/[controller]/generate-vault-pdf` | public async Task<IActionResult> GenerateIndividualVaul |  |
| GlobalCompletePostTransferController.cs | 194 | GET | `api/[controller]/verify-pasa-rail` | public async Task<IActionResult> VerifyPasaRailCrossing |  |
| GlobalCompletePostTransferController.cs | 239 | POST | `api/[controller]/postpaymentreport` | public async Task<IActionResult> GeneratePostPaymentRep |  |
| GlobalForceReleaseController.cs | 53 | POST | `api/v1/global-force-release/execute` | public async Task<ActionResult<GlobalForceReleaseOperat |  |
| GlobalForceReleaseController.cs | 194 | POST | `api/v1/global-force-release/execute-single` | public async Task<ActionResult<VaultReleaseResult>> Exe |  |
| GlobalForceReleaseController.cs | 352 | POST | `api/v1/global-force-release/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| GlobalForceReleaseController.cs | 379 | POST | `api/v1/global-force-release/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| GlobalForceReleaseController.cs | 405 | POST | `api/v1/global-force-release/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| GlobalForceReleaseController.cs | 417 | POST | `api/v1/global-force-release/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| GlobalForceReleaseController.cs | 429 | POST | `api/v1/global-force-release/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| GlobalKIPResetEscrowOmnifinalController.cs | 97 | POST | `api/[controller]/escrow-settlement-omnifinal` | public async Task<IActionResult> ExecuteEscrowSettlemen |  |
| GlobalKIPResetEscrowOmnifinalController.cs | 157 | POST | `api/[controller]/post-transfer-t0` | public async Task<IActionResult> ExecuteCompletePostTra |  |
| GlobalLastMileClosingController.cs | 43 | POST | `api/global-last-mile-closing/execute` | public async Task<IActionResult> ExecuteGlobalClosing( |  |
| GlobalLastMileClosingController.cs | 75 | POST | `api/global-last-mile-closing/execute-auto` | public async Task<IActionResult> ExecuteGlobalClosingAu | anon |
| GlobalLastMileClosingController.cs | 114 | GET | `api/global-last-mile-closing/visibility-report` | public async Task<IActionResult> GetGlobalClosingVisibi |  |
| GlobalLastMileClosingController.cs | 135 | POST | `api/global-last-mile-closing/sync-ledgers/{globalClosingId}` | public async Task<IActionResult> SyncAllLedgersGlobally |  |
| GlobalLastMileClosingController.cs | 167 | POST | `api/global-last-mile-closing/execute-gfo/{globalClosingId}` | public async Task<IActionResult> ExecuteGlobalGFOClosin |  |
| GlobalLastMileClosingController.cs | 199 | POST | `api/global-last-mile-closing/conclude-escrows/{globalClosingId}` | public async Task<IActionResult> ConcludeEscrowContract |  |
| GlobalLastMileClosingController.cs | 231 | POST | `api/global-last-mile-closing/vault-documentation/{globalClosingId}/{vaultId}` | public async Task<IActionResult> GenerateVaultReleaseDo |  |
| GlobalLastMileClosingController.cs | 264 | POST | `api/global-last-mile-closing/report-pack/{globalClosingId}` | public async Task<IActionResult> GenerateGlobalClosingR |  |
| GlobalLastMileClosingController.cs | 296 | POST | `api/global-last-mile-closing/broadcast-ull/{globalClosingId}` | public async Task<IActionResult> BroadcastGlobalClosing |  |
| GlobalLastMileClosingController.cs | 351 | POST | `api/global-last-mile-closing/release-workflow/{globalClosingId}` | public async Task<IActionResult> ExecuteGlobalReleaseWo |  |
| GlobalLastMileClosingController.cs | 384 | POST | `api/global-last-mile-closing/notarization/{globalClosingId}` | public async Task<IActionResult> GenerateFourSignatoryN |  |
| GlobalLastMileClosingController.cs | 417 | GET | `api/global-last-mile-closing/ssi` | public async Task<IActionResult> GetGlobalStandardSettl |  |
| GlobalLastMileClosingController.cs | 445 | POST | `api/global-last-mile-closing/trace-documentation/{globalClosingId}/{transactionId}` | public async Task<IActionResult> GenerateComprehensiveT |  |
| GlobalLastMileClosingController.cs | 478 | POST | `api/global-last-mile-closing/kip-report-pack/{globalClosingId}` | public async Task<IActionResult> GenerateKIPReportPack( |  |
| GlobalPaymentEscrowController.cs | 44 | POST | `api/global-payment-escrow/process` | public async Task<ActionResult<GlobalPaymentEscrowResul |  |
| GlobalPaymentEscrowController.cs | 87 | POST | `api/global-payment-escrow/process-auto` | public IActionResult ProcessPaymentWithEscrowAuto(Cance |  |
| GlobalPaymentEscrowController.cs | 108 | POST | `api/global-payment-escrow/broadcast-ull` | public async Task<ActionResult<ULLBroadcastResult>> Bro |  |
| GlobalPaymentEscrowOpsController.cs | 43 | GET | `api/global-payment-escrow/verify/{escrowId}` | public ActionResult<EscrowVerificationResult> VerifyPay | anon |
| GlobalPaymentEscrowOpsController.cs | 89 | POST | `api/global-payment-escrow/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| GlobalPaymentEscrowOpsController.cs | 113 | POST | `api/global-payment-escrow/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| GlobalPaymentEscrowOpsController.cs | 136 | POST | `api/global-payment-escrow/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| GlobalPaymentEscrowOpsController.cs | 145 | POST | `api/global-payment-escrow/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| GlobalPaymentEscrowOpsController.cs | 154 | POST | `api/global-payment-escrow/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| GlobalReleaseController.cs | 134 | POST | `api/global-release/force-release` | public async Task<ActionResult<GlobalForceReleaseResult | anon |
| GlobalReleaseController.cs | 171 | POST | `api/global-release/ledger-sync-merge` | public async Task<ActionResult<LedgerSyncMergeResult>>  | anon |
| GlobalRestrictionRemovalController.cs | 461 | GET | `api/v1/global-restriction-removal/gbcc-authority/{bankCode}/{restrictionType}` | public async Task<ActionResult<GbccRestrictionAuthority | anon |
| GodmodeOrchestratorController.cs | 185 | POST | `api/v1/ledger/sync` | public async Task<IActionResult> SyncLedger([FromBody]  |  |
| GodmodeOrchestratorController.cs | 258 | POST | `api/v1/banking/slips/request` | public async Task<IActionResult> RequestBankSlips([From |  |
| GodmodeOrchestratorController.cs | 350 | POST | `api/v1/nostro/hydrate` | public async Task<IActionResult> HydrateNostro([FromBod |  |
| GodmodeOrchestratorController.cs | 389 | POST | `api/v1/swift/iso20022/generate/pacs008` | public async Task<IActionResult> SwiftGeneratePacs008([ |  |
| GodmodeOrchestratorController.cs | 456 | POST | `api/v1/ull/broadcast/settlement` | public async Task<IActionResult> UllBroadcastSettlement |  |
| GodmodeOrchestratorController.cs | 486 | POST | `api/v1/monitoring/post-settlement` | public async Task<IActionResult> PostSettlementMonitori |  |
| GodmodeOrchestratorController.cs | 529 | POST | `api/v1/transfers/complete` | public async Task<IActionResult> TransfersComplete([Fro |  |
| GraphController.cs | 93 | POST | `api/v1/graph/adaptive-cards` | public async Task<IActionResult> PostAdaptiveCard([From |  |
| GraphController.cs | 156 | GET | `api/v1/graph/channel-context` | public async Task<IActionResult> GetChannelContext( |  |
| HistoricalOpsController.cs | 141 | GET | `api/[controller]/payments` | public async Task<IActionResult> GetHistoricalPayments( | anon |
| HistoricalOpsController.cs | 154 | GET | `api/[controller]/transfers` | public async Task<IActionResult> GetHistoricalTransfers | anon |
| HistoricalOpsController.cs | 167 | GET | `api/[controller]/treasury-instructions` | public async Task<IActionResult> GetTreasuryInstruction | anon |
| HistoricalOpsController.cs | 179 | GET | `api/[controller]/ledger-entries` | public async Task<IActionResult> GetLedgerEntries( | anon |
| HistoricalOpsController.cs | 191 | GET | `api/[controller]/reconciliation-events` | public async Task<IActionResult> GetReconciliationEvent | anon |
| HSBCIntegrationController.cs | 32 | POST | `api/hsbc/enable-ebanking` | public async Task<IActionResult> EnableElectronicBankin | anon |
| HSBCIntegrationController.cs | 320 | GET | `api/hsbc/banks` | public IActionResult ListSupportedBanks() | anon |
| InstitutionalVaultController.cs | 50 | POST | `api/[controller]/dubai/payment` | public async Task<IActionResult> ProcessDubaiVaultPayme |  |
| InstitutionalVaultController.cs | 105 | POST | `api/[controller]/ithala/create-vault` | public async Task<IActionResult> CreateIthalaVault([Fro |  |
| InstitutionalVaultController.cs | 161 | POST | `api/[controller]/philippines-central-bank/create-vault` | public async Task<IActionResult> CreatePhilippinesCentr |  |
| InstitutionalVaultController.cs | 218 | POST | `api/[controller]/sohar-bank/create-vault` | public async Task<IActionResult> CreateSoharBankVault([ |  |
| InstitutionalVaultController.cs | 276 | POST | `api/[controller]/absa/create-sovereign-vault` | public async Task<IActionResult> CreateABSASovereignVau |  |
| InstitutionalVaultController.cs | 341 | POST | `api/[controller]/ecobank-ghana/create-vault` | public async Task<IActionResult> CreateEcobankGhanaVaul |  |
| InstitutionalVaultController.cs | 388 | POST | `api/[controller]/fnb/bank-transfer` | public async Task<IActionResult> ExecuteFNBBankTransfer |  |
| InstitutionalVaultController.cs | 440 | POST | `api/[controller]/fnb/create-institutional-vault` | public async Task<IActionResult> CreateFNBInstitutional |  |
| InstitutionalVaultController.cs | 509 | POST | `api/[controller]/nedbank/create-institutional-vault` | public async Task<IActionResult> CreateNedbankInstituti |  |
| InstitutionalVaultController.cs | 574 | POST | `api/[controller]/citibank/create-institutional-vault` | public async Task<IActionResult> CreateCitibankInstitut |  |
| InstitutionalVaultController.cs | 639 | POST | `api/[controller]/equity-uganda/create-institutional-vault` | public async Task<IActionResult> CreateEquityUgandaInst |  |
| InstitutionalVaultController.cs | 718 | POST | `api/[controller]/jpmorgan-cologne/create-institutional-vault` | public async Task<IActionResult> CreateJPMorganCologneI |  |
| InstitutionMeshController.cs | 122 | POST | `api/v1/institution-mesh/bpm/transition` | public async Task<IActionResult> BpmTransition([FromBod |  |
| InstitutionMeshController.cs | 138 | POST | `api/v1/institution-mesh/wire/all` | public async Task<IActionResult> WireAll(CancellationTo |  |
| InsuranceWrapController.cs | 305 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| InternationalRailsController.cs | 71 | POST | `api/v1/wise/transfer/submit` | public Task<IActionResult> WiseTransferSubmit([FromBody |  |
| InternationalRailsController.cs | 84 | POST | `api/v1/wise/quote` | public Task<IActionResult> WiseQuote([FromBody] IntlRai |  |
| InternationalRailsController.cs | 93 | POST | `api/v1/wise/transfer/status` | public Task<IActionResult> WiseTransferStatus([FromBody |  |
| InternationalRailsController.cs | 107 | POST | `api/v1/revolut/payment/submit` | public Task<IActionResult> RevolutPaymentSubmit([FromBo |  |
| InternationalRailsController.cs | 116 | POST | `api/v1/revolut/payment/status` | public Task<IActionResult> RevolutPaymentStatus([FromBo |  |
| InternationalRailsController.cs | 270 | POST | `api/v1/abnamro/payment/submit` | public Task<IActionResult> AbnAmroPaymentSubmit([FromBo |  |
| InternationalRailsController.cs | 274 | POST | `api/v1/abnamro/sepa/initiate` | public Task<IActionResult> AbnAmroSepaInitiate([FromBod |  |
| InternationalRailsController.cs | 278 | POST | `api/v1/abnamro/payment/status` | public async Task<IActionResult> AbnAmroPaymentStatus([ |  |
| InvestecEnhancedController.cs | 81 | POST | `api/v1/kcsa/investec-nostro-operations/statement` | public async Task<IActionResult> GetNostroStatement([Fr |  |
| InvestecEnhancedController.cs | 235 | POST | `api/v1/kcsa/investec-nostro-operations/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| InvestecEnhancedController.cs | 257 | POST | `api/v1/kcsa/investec-nostro-operations/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| InvestecEnhancedController.cs | 311 | POST | `api/v1/kcsa/investec-nostro-operations/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| InvestecEnhancedController.cs | 363 | POST | `api/v1/kcsa/investec-nostro-operations/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| InvestecEnhancedController.cs | 386 | POST | `api/v1/kcsa/investec-nostro-operations/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| InvestecEnhancedController.cs | 409 | POST | `api/v1/kcsa/investec-nostro-operations/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| InvestecEnhancedController.cs | 432 | POST | `api/v1/kcsa/investec-nostro-operations/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| InvestecEnhancedController.cs | 504 | GET | `api/v1/kcsa/investec-nostro-operations/banks` | public IActionResult ListSupportedBanks() | anon |
| InvestecFundRecallController.cs | 45 | POST | `api/investec-fund-recall/execute` | public async Task<IActionResult> RecallAllFundsToMaster |  |
| InvestecFundRecallController.cs | 82 | POST | `api/investec-fund-recall/execute-auto` | public async Task<IActionResult> RecallAllFundsAuto(Can | anon |
| InvestecFundRecallController.cs | 125 | POST | `api/investec-fund-recall/dissolve-escrows/{recallSessionId}` | public async Task<IActionResult> DissolveAllEscrows( |  |
| InvestecFundRecallController.cs | 164 | POST | `api/investec-fund-recall/execute-gfo/{recallSessionId}` | public async Task<IActionResult> ExecuteGFOProtocol( |  |
| InvestecFundRecallController.cs | 203 | POST | `api/investec-fund-recall/cancel-credit-lines/{recallSessionId}` | public async Task<IActionResult> CancelAllCreditLines( |  |
| InvestecFundRecallController.cs | 242 | POST | `api/investec-fund-recall/cancel-liquidity-pools/{recallSessionId}` | public async Task<IActionResult> CancelAllLiquidityPool |  |
| InvestecFundRecallController.cs | 281 | POST | `api/investec-fund-recall/cancel-cards/{recallSessionId}` | public async Task<IActionResult> CancelAllCards( |  |
| InvestecFundRecallController.cs | 320 | POST | `api/investec-fund-recall/close-accounts/{recallSessionId}` | public async Task<IActionResult> CloseAllAccounts( |  |
| InvestecFundRecallController.cs | 373 | POST | `api/investec-fund-recall/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| InvestecFundRecallController.cs | 400 | POST | `api/investec-fund-recall/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| InvestecFundRecallController.cs | 426 | POST | `api/investec-fund-recall/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| InvestecFundRecallController.cs | 438 | POST | `api/investec-fund-recall/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| InvestecFundRecallController.cs | 450 | POST | `api/investec-fund-recall/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| InvestecFundRecallController.cs | 462 | POST | `api/investec-fund-recall/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| InvestecFundRecallController.cs | 498 | GET | `api/investec-fund-recall/banks` | public IActionResult ListSupportedBanks() | anon |
| InvestecOnboardingController.cs | 148 | POST | `api/investec/[controller]/issue-card` | public async Task<IActionResult> IssueCard([FromBody] C |  |
| InvestecOnboardingController.cs | 197 | POST | `api/investec/[controller]/generate-welcome-pack` | public async Task<IActionResult> GenerateWelcomePack([F |  |
| InvestecOnboardingController.cs | 385 | GET | `api/investec/[controller]/banks` | public IActionResult ListSupportedBanks() | anon |
| InvestecOpenBankingController.cs | 46 | POST | `api/investec/openbanking/auth` | public async Task<IActionResult> Authenticate([FromBody |  |
| InvestecOpenBankingController.cs | 80 | GET | `api/investec/openbanking/accounts` | public async Task<IActionResult> GetAccounts([FromHeade |  |
| InvestecOpenBankingController.cs | 112 | GET | `api/investec/openbanking/accounts/{accountId}/balance` | public async Task<IActionResult> GetAccountBalance( |  |
| InvestecOpenBankingController.cs | 146 | GET | `api/investec/openbanking/accounts/{accountId}/transactions` | public async Task<IActionResult> GetTransactions( |  |
| InvestecOpenBankingController.cs | 185 | POST | `api/investec/openbanking/payments` | public async Task<IActionResult> InitiatePayment([FromB |  |
| InvestecOpenBankingController.cs | 270 | POST | `api/investec/openbanking/onboarding/start` | public async Task<IActionResult> StartOnboarding([FromB |  |
| InvestecOpenBankingController.cs | 309 | POST | `api/investec/openbanking/onboarding/{onboardingId}/documents` | public async Task<IActionResult> SubmitDocuments( |  |
| InvestecOpenBankingController.cs | 372 | POST | `api/investec/openbanking/onboarding/{onboardingId}/activate` | public async Task<IActionResult> ActivateAccount(string |  |
| InvestecOpenBankingController.cs | 408 | POST | `api/investec/openbanking/lick/validate` | public async Task<IActionResult> ValidateLickSignature( | anon |
| InvestecOpenBankingController.cs | 438 | GET | `api/investec/openbanking/uv/{accountId}` | public async Task<IActionResult> GetUniversalVisibility | anon |
| InvestecOpenBankingController.cs | 468 | POST | `api/investec/openbanking/uv/broadcast` | public async Task<IActionResult> BroadcastToUV([FromBod | anon |
| InvestecOpenBankingController.cs | 504 | GET | `api/investec/openbanking/omnivision/{accountId}` | public async Task<IActionResult> GetOmniVisionReport(st | anon |
| InvestecOpenBankingController.cs | 534 | GET | `api/investec/openbanking/omnivision/trace/{transactionId}` | public async Task<IActionResult> TraceTransactionOmniVi | anon |
| InvestecOpenBankingController.cs | 568 | POST | `api/investec/openbanking/celestial/audit` | public async Task<IActionResult> ExecuteCelestialAudit( | anon |
| InvestecOpenBankingController.cs | 598 | POST | `api/investec/openbanking/quantum/audit/{accountId}` | public async Task<IActionResult> ExecuteQuantumAudit(st | anon |
| InvestecOpenBankingController.cs | 628 | POST | `api/investec/openbanking/sovereign/audit/{accountId}` | public async Task<IActionResult> ExecuteSovereignAudit( | anon |
| InvestecOpenBankingController.cs | 695 | POST | `api/investec/openbanking/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| InvestecOpenBankingController.cs | 722 | POST | `api/investec/openbanking/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| InvestecOpenBankingController.cs | 748 | POST | `api/investec/openbanking/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| InvestecOpenBankingController.cs | 760 | POST | `api/investec/openbanking/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| InvestecOpenBankingController.cs | 772 | POST | `api/investec/openbanking/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| InvestecOpenBankingController.cs | 801 | POST | `api/investec/openbanking/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| InvestecOpenBankingController.cs | 837 | GET | `api/investec/openbanking/banks` | public IActionResult ListSupportedBanks() | anon |
| Iso20022Controller.cs | 83 | POST | `api/[controller]/pacs008/initiate` | public async Task<IActionResult> InitiatePacs008([FromB |  |
| Iso20022Controller.cs | 113 | POST | `api/[controller]/pacs002/status` | public async Task<IActionResult> Pacs002Status([FromBod |  |
| Iso20022Controller.cs | 203 | POST | `api/[controller]/camt053/statement` | public async Task<IActionResult> Camt053Statement([From |  |
| Iso20022Controller.cs | 233 | POST | `api/[controller]/camt054/notification` | public async Task<IActionResult> Camt054Notification([F |  |
| JpmBankController.cs | 44 | POST | `api/bank/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| JpmBankController.cs | 74 | POST | `api/bank/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| JpmBankController.cs | 104 | POST | `api/bank/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| JpmBankController.cs | 134 | POST | `api/bank/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| JpmBankController.cs | 164 | POST | `api/bank/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| JpmBankController.cs | 208 | POST | `api/bank/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| JpmBankController.cs | 235 | POST | `api/bank/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| JpmBankController.cs | 261 | POST | `api/bank/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| JpmBankController.cs | 273 | POST | `api/bank/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| JpmBankController.cs | 285 | POST | `api/bank/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| JpmBankController.cs | 297 | POST | `api/bank/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| JpmBankController.cs | 333 | GET | `api/bank/banks` | public IActionResult ListSupportedBanks() | anon |
| JpmorganTreasuryController.cs | 40 | POST | `api/jpmorgan-treasury/payment-orders` | public async Task<IActionResult> SubmitPaymentOrder( |  |
| KipLiveSequenceController.cs | 57 | POST | `api/v1/kip/diff-calculation` | public Task<IActionResult> DiffCalculation([FromBody] K |  |
| KipPaymentController.cs | 52 | POST | `api/kip/execute-payment` | public async Task<IActionResult> ExecutePayment([FromBo |  |
| KipPaymentController.cs | 178 | GET | `api/kip/payments` | public async Task<IActionResult> GetAllPayments() |  |
| KipPaymentController.cs | 278 | POST | `api/kip/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta |  |
| KipSovereignWorkflowController.cs | 35 | POST | `api/v1/kip/ledger-snapshot` | public Task<IActionResult> LedgerSnapshot([FromBody] Ki |  |
| KipSovereignWorkflowController.cs | 47 | POST | `api/v1/kip/escrow-reconcile` | public Task<IActionResult> EscrowReconcile([FromBody] K |  |
| KipSovereignWorkflowController.cs | 50 | POST | `api/v1/kip/vault-pairing-verify` | public Task<IActionResult> VaultPairingVerify([FromBody |  |
| KipSovereignWorkflowController.cs | 56 | POST | `api/v1/kip/resync-anchor` | public Task<IActionResult> ResyncAnchor([FromBody] KipW |  |
| KmaController.cs | 98 | POST | `api/[controller]/{kmaId}/deposit` | public async Task<IActionResult> Deposit(string kmaId,  |  |
| KmaController.cs | 123 | POST | `api/[controller]/{kmaId}/withdraw` | public async Task<IActionResult> Withdraw(string kmaId, |  |
| KmaController.cs | 170 | POST | `api/[controller]/{kmaId}/transfer` | public async Task<IActionResult> Transfer(string kmaId, |  |
| KoreBridgeController.cs | 44 | POST | `api/[controller]/connect` | public async Task<IActionResult> Connect([FromBody] Bri |  |
| KoreBridgeController.cs | 61 | POST | `api/[controller]/transfer` | public async Task<IActionResult> BridgeTransfer([FromBo |  |
| KoreBridgeController.cs | 105 | GET | `api/[controller]/bridges` | public IActionResult ListBridges() |  |
| KoreBridgeController.cs | 137 | POST | `api/[controller]/liquidity` | public IActionResult AddLiquidity([FromBody] BridgeLiqu |  |
| KoreBridgeRelayController.cs | 143 | POST | `api/[controller]/submit` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| KoreBridgeRelayController.cs | 369 | GET | `api/[controller]/bridges` | public async Task<IActionResult> GetBridges() |  |
| KoreBridgeRelayerEventsController.cs | 49 | POST | `api/v1/korebridge/relayer-events` | public async Task<IActionResult> RelayerEvents([FromBod |  |
| KoreChainAnchorController.cs | 19 | POST | `api/korechain/v1/anchor` | public IActionResult AnchorTamperLock([FromBody] JsonEl | anon |
| KoreChainController.cs | 54 | POST | `api/v1/korechain/anchor` | public async Task<IActionResult> AnchorTransaction( |  |
| KoreChainController.cs | 134 | POST | `api/v1/korechain/verify` | public async Task<IActionResult> VerifyAnchor([FromBody | anon |
| KoreChainController.cs | 391 | POST | `api/v1/korechain/settlement/initiate` | public async Task<IActionResult> SettlementInitiate([Fr |  |
| KoreChainController.cs | 443 | POST | `api/v1/korechain/settlement/finalize` | public async Task<IActionResult> SettlementFinalize([Fr |  |
| KoreChainController.cs | 503 | POST | `api/v1/korechain/atomicswap/initiate` | public async Task<IActionResult> AtomicSwapInitiate([Fr |  |
| KoreChainController.cs | 567 | POST | `api/v1/korechain/atomicswap/complete` | public async Task<IActionResult> AtomicSwapComplete([Fr |  |
| KoreChainController.cs | 619 | POST | `api/v1/korechain/atomicswap/refund` | public async Task<IActionResult> AtomicSwapRefund([From |  |
| KoreGuardController.cs | 202 | GET | `api/[controller]/audit-trail` | public async Task<IActionResult> GetAuditTrail([FromQue |  |
| KoreIdController.cs | 137 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| KoreLedgerController.cs | 44 | POST | `api/[controller]/entry` | public async Task<IActionResult> CreateEntry([FromBody] |  |
| KoreLedgerController.cs | 159 | POST | `api/[controller]/reconcile` | public async Task<IActionResult> Reconcile([FromBody] L |  |
| KoreLedgerController.cs | 196 | POST | `api/[controller]/anchor` | public async Task<IActionResult> AnchorEntry([FromBody] |  |
| KoreLedgerController.cs | 242 | POST | `api/[controller]/verify` | public async Task<IActionResult> VerifyEntry([FromBody] |  |
| KoreLedgerController.cs | 428 | GET | `api/[controller]/sync-status` | public async Task<IActionResult> GetSyncStatus([FromQue |  |
| KoreLedgerController.cs | 458 | POST | `api/[controller]/bulk-anchor` | public async Task<IActionResult> BulkAnchor([FromBody]  |  |
| KoreNationController.cs | 102 | GET | `api/[controller]/treasury` | public async Task<IActionResult> GetTreasury() => Ok(ne | anon |
| KoreNationGovernanceController.cs | 69 | GET | `api/[controller]/audit-trail/{entityId}` | public async Task<IActionResult> GetAuditTrail(string e |  |
| KoreNationGovernanceController.cs | 86 | POST | `api/[controller]/final-settlement` | public async Task<IActionResult> ProcessFinalSettlement | anon |
| KoreNationGovernanceController.cs | 152 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| KoreNationMasterPromptController.cs | 186 | POST | `api/[controller]/phase2/ledger-convergence` | public async Task<IActionResult> ExecuteLedgerConvergen | anon |
| KoreNationMasterPromptController.cs | 326 | POST | `api/[controller]/phase4/sentinel-enforcement` | public async Task<IActionResult> ExecuteSentinelEnforce | anon |
| KoreNationMasterPromptController.cs | 351 | GET | `api/[controller]/phase4/check-triggers` | public async Task<IActionResult> CheckEnforcementTrigge |  |
| KoreNetToolsController.cs | 44 | GET | `api/v1/korenet/settlement/totals` | public async Task<IActionResult> GetSettlementTotals( |  |
| KoreNetToolsController.cs | 68 | GET | `api/v1/korenet/settlement/pending` | public async Task<IActionResult> GetPendingSettlements( |  |
| KoreNetToolsController.cs | 89 | GET | `api/v1/korenet/settlement/reconciliation` | public async Task<IActionResult> GetReconciliationSumma |  |
| KoreNetToolsController.cs | 110 | GET | `api/v1/korenet/settlement/exceptions` | public async Task<IActionResult> GetExceptionSummary([F |  |
| KoreNetToolsController.cs | 131 | GET | `api/v1/korenet/settlement/sla` | public async Task<IActionResult> GetSlaStatus([FromQuer |  |
| KoreNetToolsController.cs | 156 | GET | `api/v1/korenet/banking` | public async Task<IActionResult> GetBankingDashboard( |  |
| KoreNetToolsController.cs | 193 | GET | `api/v1/korenet/banking/accounts` | public async Task<IActionResult> GetBankAccounts(Cancel |  |
| KoreNetToolsController.cs | 229 | GET | `api/v1/korenet/cards` | public async Task<IActionResult> GetCardsDashboard(Canc |  |
| KoreNowController.cs | 43 | GET | `api/[controller]/bank-of-commonwealth/config` | public async Task<ActionResult<BankOfCommonwealthConfig |  |
| KoreNowController.cs | 164 | GET | `api/[controller]/ledger-mapping` | public async Task<ActionResult<string>> GetLedgerMappin |  |
| KoreNowController.cs | 255 | POST | `api/[controller]/process-payment` | public async Task<ActionResult> ProcessKoreNowPayment([ |  |
| KoreNowController.cs | 302 | GET | `api/[controller]/payment-systems` | public async Task<ActionResult> GetPaymentSystems() |  |
| KoreNowController.cs | 427 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| KorePayController.cs | 39 | POST | `api/[controller]/initiate` | public async Task<IActionResult> InitiatePayment([FromB |  |
| KorePayController.cs | 53 | GET | `api/[controller]/{paymentId}` | public async Task<IActionResult> GetPayment(string paym |  |
| KorePayController.cs | 64 | POST | `api/[controller]/{paymentId}/confirm` | public async Task<IActionResult> ConfirmPayment(string  |  |
| KorePayController.cs | 75 | POST | `api/[controller]/{paymentId}/cancel` | public async Task<IActionResult> CancelPayment(string p |  |
| KorePayController.cs | 96 | POST | `api/[controller]/batch` | public async Task<IActionResult> BatchPayment([FromBody | anon |
| KorePayXController.cs | 38 | POST | `api/korepayx-service/cross-border-payment` | public async Task<IActionResult> ProcessCrossBorderPaym |  |
| KorePayXController.cs | 69 | GET | `api/korepayx-service/payment-rails` | public async Task<IActionResult> GetAvailablePaymentRai |  |
| KorePayXController.cs | 84 | POST | `api/korepayx-service/optimize-route` | public async Task<IActionResult> OptimizePaymentRoute([ | anon |
| KorePayXController.cs | 150 | POST | `api/korepayx-service/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| KoreRouterController.cs | 43 | POST | `api/korerouter/route` | public async Task<IActionResult> RoutePayment([FromBody |  |
| KoreSettlementController.cs | 45 | POST | `api/kore-settlement/initiate` | public async Task<IActionResult> Initiate([FromBody] KS |  |
| KoreSettlementController.cs | 81 | GET | `api/kore-settlement/{settlementId}` | public async Task<IActionResult> GetSettlement(string s |  |
| KoreSettlementController.cs | 96 | POST | `api/kore-settlement/{settlementId}/finalize` | public async Task<IActionResult> Finalize(string settle |  |
| KoreSettlementController.cs | 120 | POST | `api/kore-settlement/real-time` | public async Task<IActionResult> RealTimeSettle([FromBo |  |
| KoreSettlementController.cs | 161 | POST | `api/kore-settlement/multi-party` | public IActionResult MultiPartySettle([FromBody] KSMult |  |
| KoreSettlementController.cs | 179 | GET | `api/kore-settlement/pending` | public async Task<IActionResult> ListPending([FromQuery |  |
| KoreSettlementController.cs | 191 | POST | `api/kore-settlement/reconcile` | public async Task<IActionResult> Reconcile([FromBody] K | anon |
| KoreSettlementController.cs | 236 | POST | `api/kore-settlement/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| KoreSettlementController.cs | 263 | POST | `api/kore-settlement/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| KoreSettlementController.cs | 288 | POST | `api/kore-settlement/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| KoreSettlementController.cs | 300 | POST | `api/kore-settlement/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| KoreSettlementController.cs | 312 | POST | `api/kore-settlement/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| KoreSovereignCrmController.cs | 899 | POST | `api/v1/crm/passport/generate` | public async Task<IActionResult> GenerateEnterprisePass |  |
| KoreTradexQFSController.cs | 74 | POST | `api/[controller]/cbdc-bridge` | public async Task<IActionResult> ProcessCBDCBridge([Fro |  |
| KoreTradexQFSController.cs | 104 | POST | `api/[controller]/quantum-finality` | public async Task<IActionResult> CalculateQuantumFinali |  |
| KoreTradexQFSController.cs | 260 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| KoreTransferController.cs | 129 | POST | `api/v1/transfer/kore/execute` | public async Task<IActionResult> ExecuteKoreTransfer( |  |
| KoreTransferController.cs | 657 | GET | `api/v1/transfer/{transferId}` | public async Task<IActionResult> GetTransferStatus( |  |
| KoreTransferController.cs | 783 | POST | `api/v1/transfer/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| KoreTransferController.cs | 837 | POST | `api/v1/transfer/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| KoreTransferController.cs | 889 | POST | `api/v1/transfer/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| KoreTransferController.cs | 912 | POST | `api/v1/transfer/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| KoreTransferController.cs | 935 | POST | `api/v1/transfer/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| KoreTunnelController.cs | 47 | POST | `api/[controller]/perpetual-settlement` | public async Task<IActionResult> ProcessPerpetualSettle |  |
| KoreTunnelController.cs | 115 | POST | `api/[controller]/swift-to-erc7689` | public async Task<IActionResult> ProcessSwiftToErc7689( |  |
| KoreTunnelController.cs | 227 | POST | `api/[controller]/quantum-atomic-swap` | public async Task<IActionResult> ProcessQuantumAtomicSw |  |
| KoreTunnelController.cs | 266 | POST | `api/[controller]/web3-vault-network` | public async Task<IActionResult> InitializeWeb3VaultNet |  |
| KoreTunnelController.cs | 337 | POST | `api/[controller]/distributed-ledger-sync` | public async Task<IActionResult> SynchronizeLedger([Fro |  |
| KoreTunnelController.cs | 405 | POST | `api/[controller]/dynamic-liquidity-pool` | public async Task<IActionResult> CalculateDynamicPool([ |  |
| KoreTunnelController.cs | 589 | POST | `api/[controller]/multi-jurisdictional-compliance` | public async Task<IActionResult> ProcessMultiJurisdicti |  |
| KoreTunnelController.cs | 628 | POST | `api/[controller]/cbdc-bridge-compliance` | public async Task<IActionResult> ValidateCBDCBridgeComp |  |
| KoreTunnelController.cs | 665 | GET | `api/[controller]/payment-channel-status` | public async Task<IActionResult> GetPaymentChannelStatu |  |
| KoreTunnelController.cs | 956 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| KoreVaultDAOController.cs | 39 | POST | `api/[controller]/vault/create` | public async Task<IActionResult> CreateDAOVault([FromBo |  |
| KoreVaultDAOController.cs | 50 | GET | `api/[controller]/vault/{vaultId}` | public async Task<IActionResult> GetVault(string vaultI |  |
| KoreVaultDAOController.cs | 62 | POST | `api/[controller]/vault/{vaultId}/propose-withdrawal` | public async Task<IActionResult> ProposeWithdrawal(stri |  |
| KoreVaultDAOController.cs | 74 | POST | `api/[controller]/proposal/{proposalId}/approve` | public async Task<IActionResult> ApproveWithdrawal(stri |  |
| KoreVaultDAOController.cs | 85 | POST | `api/[controller]/proposal/{proposalId}/execute` | public async Task<IActionResult> ExecuteWithdrawal(stri |  |
| KoreVaultDAOController.cs | 95 | GET | `api/[controller]/vaults` | public async Task<IActionResult> ListVaults([FromQuery] | anon |
| KrakenController.cs | 105 | POST | `api/v1/exchange/kraken/withdraw` | public async Task<IActionResult> Withdraw([FromBody] Kr |  |
| KrptUetrController.cs | 17 | POST | `api/krpt/uetr/matched` | public Task<ActionResult<KrptDispatchResult>> Match([Fr | authz:(Policy = "ZeroTrust")] |
| KrptUetrController.cs | 22 | POST | `api/krpt/uetr/matched//api/krpt/uetr/unmatched` | public Task<ActionResult<KrptDispatchResult>> Unmatched | authz:(Policy = "ZeroTrust")] |
| KrptUetrController.cs | 27 | POST | `api/krpt/uetr/matched//api/krpt/uetr/missing` | public Task<ActionResult<KrptDispatchResult>> Missing([ |  |
| KrptUetrController.cs | 32 | POST | `api/krpt/uetr/matched//api/krpt/uetr/invalid` | public Task<ActionResult<KrptDispatchResult>> Invalid([ |  |
| KrptValidationController.cs | 32 | POST | `api/krpt/validate/catalog` | public Task<ActionResult<KrptDispatchResult>> Catalog([ |  |
| KrptValidationController.cs | 129 | POST | `api/krpt/validate/slo-breach` | public Task<ActionResult<KrptDispatchResult>> SloBreach |  |
| KrptValidationController.cs | 135 | POST | `api/krpt/validate/latency-breach` | public Task<ActionResult<KrptDispatchResult>> LatencyBr |  |
| KrptValidationController.cs | 171 | POST | `api/krpt/validate/recovery-reconcile` | public Task<ActionResult<KrptDispatchResult>> RecoveryR |  |
| LastMileClosingController.cs | 172 | POST | `api/last-mile-closing/reconcile-ledgers/{closingId}` | public async Task<IActionResult> ReconcileLedgers( |  |
| LastMileClosingController.cs | 217 | POST | `api/last-mile-closing/reconcile-nostro-vostro/{closingId}` | public async Task<IActionResult> ReconcileNostroVostro( |  |
| LastMileClosingController.cs | 262 | POST | `api/last-mile-closing/close-escrows/{closingId}` | public async Task<IActionResult> CloseEscrows( |  |
| LedgerController.cs | 128 | POST | `api/v1/[controller]/generate-anchor` | public async Task<IActionResult> GenerateAnchorHash([Fr |  |
| LedgerController.cs | 160 | POST | `api/v1/[controller]/persist-anchor` | public async Task<IActionResult> PersistAnchorHash([Fro |  |
| LedgerController.cs | 263 | POST | `api/v1/[controller]/legacy-sync` | public async Task<IActionResult> SyncLedger([FromBody]  |  |
| LedgerController.cs | 454 | POST | `api/v1/[controller]/post` | public IActionResult PostToLedger([FromBody] System.Tex | anon |
| LedgerController.cs | 477 | POST | `api/v1/[controller]/sync-all` | public async Task<IActionResult> SyncAllLedgers([FromBo | anon |
| LedgerFinalityController.cs | 312 | POST | `api/v1/[controller]/attestations/request` | public async Task<IActionResult> RequestAttestation([Fr |  |
| LedgerFinalityController.cs | 342 | POST | `api/v1/[controller]/attestations/{attestationId:guid}/respond` | public async Task<IActionResult> RecordAttestationRespo |  |
| LedgerFinalityController.cs | 378 | GET | `api/v1/[controller]/attestations/pending` | public async Task<IActionResult> GetPendingAttestations |  |
| LedgerFinalityController.cs | 402 | GET | `api/v1/[controller]/attestations/overdue` | public async Task<IActionResult> GetOverdueAttestations |  |
| LedgerFinalityController.cs | 485 | GET | `api/v1/[controller]/sla/breached` | public async Task<IActionResult> GetBreachedSlaEntries( |  |
| LedgerFinalityController.cs | 509 | POST | `api/v1/[controller]/sla/process-breached` | public async Task<IActionResult> ProcessBreachedSlaEntr |  |
| LedgerFinalityController.cs | 748 | GET | `api/v1/[controller]/patterns/bank/{bankCode}` | public async Task<IActionResult> GetPatternsForBank(str |  |
| LedgerFinalityController.cs | 809 | POST | `api/v1/[controller]/transactions/{transactionId:guid}/replay` | public async Task<IActionResult> InitiateReplaySettleme |  |
| LedgerSyncOrchestratorController.cs | 38 | POST | `api/v1/ledger-sync/sync` | public async Task<IActionResult> ExecuteComprehensiveSy |  |
| LedgerSyncOrchestratorController.cs | 86 | POST | `api/v1/ledger-sync/merge` | public async Task<IActionResult> MergeAllLedgers( |  |
| LedgerSyncOrchestratorController.cs | 135 | POST | `api/v1/ledger-sync/broadcast` | public async Task<IActionResult> BroadcastToAllChannels |  |
| LedgerSyncOrchestratorController.cs | 182 | POST | `api/v1/ledger-sync/omnivision/activate` | public async Task<IActionResult> ActivateOmniVisionGodM |  |
| LedgerSyncOrchestratorController.cs | 230 | POST | `api/v1/ledger-sync/gbcc/launch` | public async Task<IActionResult> LaunchGBCC( |  |
| LedgerSyncOrchestratorController.cs | 278 | POST | `api/v1/ledger-sync/sovereignty/assert` | public async Task<IActionResult> AssertGlobalSovereignt |  |
| LedgerSyncOrchestratorController.cs | 327 | POST | `api/v1/ledger-sync/full-orchestration` | public async Task<IActionResult> ExecuteFullOrchestrati |  |
| LedgerSyncOrchestratorController.cs | 527 | POST | `api/v1/ledger-sync/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| LedgerSyncOrchestratorController.cs | 554 | POST | `api/v1/ledger-sync/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| LedgerSyncOrchestratorController.cs | 580 | POST | `api/v1/ledger-sync/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| LedgerSyncOrchestratorController.cs | 592 | POST | `api/v1/ledger-sync/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| LedgerSyncOrchestratorController.cs | 604 | POST | `api/v1/ledger-sync/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| LickDissolutionController.cs | 259 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| LickOrchestrationController.cs | 282 | POST | `api/v1/lick/orchestration/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| LickUniversalOrchestratorController.cs | 214 | POST | `api/lick/universal/escrow/execute` | public async Task<IActionResult> ExecuteEscrowContract( | authz:(Policy = "TransfersWrite")] |
| LiquidityCardController.cs | 39 | POST | `api/[controller]/issue` | public async Task<IActionResult> IssueCard([FromBody] L |  |
| LiquidityCardController.cs | 50 | GET | `api/[controller]/card/{cardId}` | public async Task<IActionResult> GetCard(string cardId) |  |
| LiquidityCardController.cs | 62 | POST | `api/[controller]/card/{cardId}/fund` | public async Task<IActionResult> FundCard(string cardId |  |
| LiquidityCardController.cs | 73 | POST | `api/[controller]/card/{cardId}/freeze` | public async Task<IActionResult> FreezeCard(string card |  |
| LiquidityCardController.cs | 84 | POST | `api/[controller]/card/{cardId}/unfreeze` | public async Task<IActionResult> UnfreezeCard(string ca |  |
| LiquidityCardController.cs | 94 | GET | `api/[controller]/cards` | public async Task<IActionResult> ListCards([FromQuery]  |  |
| LiquidityCardController.cs | 105 | GET | `api/[controller]/card/{cardId}/transactions` | public async Task<IActionResult> GetTransactions(string | anon |
| MigrationDeploymentController.cs | 193 | POST | `api/v1/migration/deployment/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| MigrationMonitoringController.cs | 226 | POST | `api/v1/migration/monitoring/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| MigrationOrchestrationController.cs | 239 | POST | `api/v1/migration/orchestration/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| MigrationValidationController.cs | 200 | POST | `api/v1/migration/validation/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| MilitarySovereignController.cs | 53 | GET | `api/military/bridges` | public ActionResult<BlockchainBridgeListResponse> GetBl | anon |
| MilitarySovereignController.cs | 142 | POST | `api/military/bridges/orchestrate` | public async Task<ActionResult<BlockchainBridgeResult>> |  |
| MilitarySovereignController.cs | 193 | GET | `api/military/bridges/type/{chainType}` | public ActionResult<BlockchainBridgeListResponse> GetBr | anon |
| MilitarySovereignController.cs | 260 | GET | `api/military/bridges/{bridgeId}` | public ActionResult<BlockchainBridgeInfo> GetBridgeById | anon |
| MobileOrchestrationController.cs | 40 | POST | `api/mobile/orchestration/payment/e2e` | public async Task<IActionResult> ExecuteE2EPayment( |  |
| MobileOrchestrationController.cs | 59 | POST | `api/mobile/orchestration/escrow/lock` | public async Task<IActionResult> LockEscrow( |  |
| MobileOrchestrationController.cs | 78 | POST | `api/mobile/orchestration/escrow/release` | public async Task<IActionResult> ReleaseEscrow( |  |
| MobileOrchestrationController.cs | 114 | POST | `api/mobile/orchestration/blockchain/transfer` | public async Task<IActionResult> ExecuteBlockchainTrans |  |
| MorrisonController.cs | 45 | POST | `api/[controller]/{vaultId}/issue-kore-black` | public async Task<IActionResult> IssueKoreBlackCard(Gui |  |
| MorrisonController.cs | 76 | POST | `api/[controller]/{vaultId}/issue-ambient-black` | public async Task<IActionResult> IssueAmbientBlackCard( |  |
| MorrisonController.cs | 106 | GET | `api/[controller]/{vaultId}/cards` | public async Task<IActionResult> GetIssuedCards(Guid va |  |
| MorrisonController.cs | 128 | GET | `api/[controller]/cards/{cardId}` | public async Task<IActionResult> GetCardDetails(string  |  |
| MorrisonController.cs | 151 | POST | `api/[controller]/{vaultId}/validate-issuance` | public async Task<IActionResult> ValidateCardIssuance(G |  |
| MorrisonController.cs | 174 | POST | `api/[controller]/{vaultId}/pair-tyme-card` | public async Task<IActionResult> PairTymeCard(Guid vaul |  |
| MorrisonController.cs | 219 | POST | `api/[controller]/{vaultId}/pair-capitec-card` | public async Task<IActionResult> PairCapitecCard(string |  |
| MorrisonController.cs | 266 | POST | `api/[controller]/cards/update-3ds-phone` | public async Task<IActionResult> UpdateTymeCard3DSPhone |  |
| MorrisonController.cs | 308 | POST | `api/[controller]/cards/{cardId}/resync` | public async Task<IActionResult> ResyncTymeCard(string  |  |
| MorrisonController.cs | 343 | POST | `api/[controller]/cards/{cardId}/load` | public async Task<IActionResult> LoadTymeCard(string ca |  |
| MorrisonController.cs | 384 | GET | `api/[controller]/cards/{cardId}/3ds-phone` | public async Task<IActionResult> GetCard3DSPhone(string |  |
| MorrisonController.cs | 420 | GET | `api/[controller]/test` | public IActionResult TestMorrisonModule() | anon |
| MT199NudgeController.cs | 31 | POST | `api/v1/payment/mt199-nudge` | public async Task<IActionResult> SendMT199Nudge( | anon |
| MT199NudgeController.cs | 96 | POST | `api/v1/payment/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| MT199NudgeController.cs | 123 | POST | `api/v1/payment/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| MT199NudgeController.cs | 149 | POST | `api/v1/payment/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| MT199NudgeController.cs | 161 | POST | `api/v1/payment/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| MT199NudgeController.cs | 173 | POST | `api/v1/payment/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| MuntahaDepositController.cs | 59 | POST | `api/muntaha/deposit/full-lifecycle` | public async Task<IActionResult> ExecuteFullDepositLife |  |
| MuntahaDepositController.cs | 153 | POST | `api/muntaha/deposit/record` | public async Task<IActionResult> RecordReceipt([FromBod |  |
| MuntahaDepositController.cs | 207 | POST | `api/muntaha/deposit/verify` | public async Task<IActionResult> VerifyReceipt([FromBod |  |
| MuntahaDepositController.cs | 215 | POST | `api/muntaha/deposit/post` | public async Task<IActionResult> PostReceipt([FromBody] |  |
| MuntahaDepositController.cs | 223 | POST | `api/muntaha/deposit/complete` | public async Task<IActionResult> CompleteReceipt([FromB |  |
| MuntahaDepositController.cs | 298 | POST | `api/muntaha/deposit/vale-bridge` | public async Task<IActionResult> DepositViaValeBridge( |  |
| NostroAccountController.cs | 44 | POST | `api/institutional/vaults/{vaultId}/nostro/validate` | public async Task<IActionResult> ValidateNostroAccount( |  |
| NostroAccountController.cs | 87 | POST | `api/institutional/vaults/{vaultId}/nostro/assign` | public async Task<IActionResult> AssignNostroAccount(st |  |
| NostroAccountController.cs | 215 | POST | `api/institutional/vaults/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| NostroAccountController.cs | 242 | POST | `api/institutional/vaults/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| NostroAccountController.cs | 268 | POST | `api/institutional/vaults/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| NostroAccountController.cs | 280 | POST | `api/institutional/vaults/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| NostroAccountController.cs | 292 | POST | `api/institutional/vaults/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | authz:(Policy = KoreNet.API.Authorization.NostroAuthorization.Acce |
| NostroAccountController.cs | 320 | POST | `api/rails/nostro/funding/deposits` | public async Task<IActionResult> ExecuteNostroFundingDe |  |
| NostroAccountController.cs | 387 | POST | `api/institutional/vaults/{vaultId}/authorizations/payment/activate` | public async Task<IActionResult> ActivatePaymentAuthori |  |
| NostroBodyVaultIdController.cs | 29 | POST | `api/institutional/vaults/nostro/validate` | public async Task<IActionResult> ValidateNostroAccount( |  |
| NostroBodyVaultIdController.cs | 54 | POST | `api/institutional/vaults/nostro/assign` | public async Task<IActionResult> AssignNostroAccount([F |  |
| NostroBodyVaultIdController.cs | 84 | POST | `api/institutional/vaults/nostro/status` | public async Task<IActionResult> GetNostroAccountStatus |  |
| NostroBodyVaultIdController.cs | 100 | POST | `api/institutional/vaults/nostro/funding/deposits` | public async Task<IActionResult> ExecuteNostroFundingDe |  |
| NostroBodyVaultIdController.cs | 118 | POST | `api/institutional/vaults/nostro/funding/recover-partial-credit` | public async Task<IActionResult> RecoverPartialFundingC |  |
| NostroController.cs | 41 | POST | `api/[controller]/register` | public async Task<IActionResult> RegisterNostroAccount( |  |
| NostroController.cs | 65 | GET | `api/[controller]/{nostroId}/balance` | public async Task<IActionResult> GetBalance(string nost |  |
| NostroController.cs | 90 | POST | `api/[controller]/{nostroId}/reconcile` | public async Task<IActionResult> Reconcile(string nostr |  |
| NostroController.cs | 113 | POST | `api/[controller]/{nostroId}/transfer` | public async Task<IActionResult> Transfer(string nostro |  |
| NostroController.cs | 159 | GET | `api/[controller]/{nostroId}/statement` | public async Task<IActionResult> GetStatement(string no |  |
| NostroController.cs | 323 | POST | `api/[controller]//api/v1/nostro/reconcile-global` | public IActionResult ReconcileGlobal([FromBody] NostroG |  |
| NvcTrustBankController.cs | 44 | POST | `api/bank/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| NvcTrustBankController.cs | 74 | POST | `api/bank/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| NvcTrustBankController.cs | 104 | POST | `api/bank/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| NvcTrustBankController.cs | 134 | POST | `api/bank/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| NvcTrustBankController.cs | 164 | POST | `api/bank/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| NvcTrustBankController.cs | 208 | POST | `api/bank/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| NvcTrustBankController.cs | 235 | POST | `api/bank/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| NvcTrustBankController.cs | 261 | POST | `api/bank/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| NvcTrustBankController.cs | 273 | POST | `api/bank/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| NvcTrustBankController.cs | 285 | POST | `api/bank/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| NvcTrustBankController.cs | 297 | POST | `api/bank/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| NvcTrustBankController.cs | 333 | GET | `api/bank/banks` | public IActionResult ListSupportedBanks() | anon |
| OkxController.cs | 105 | POST | `api/v1/exchange/okx/withdraw` | public async Task<IActionResult> Withdraw([FromBody] Ok |  |
| OmegaCelestialController.cs | 107 | POST | `api/[controller]/settlement-rails/orchestrate` | public async Task<ActionResult<SettlementRailResult>> O |  |
| OmegaCelestialController.cs | 147 | GET | `api/[controller]/settlement-rails/region/{region}` | public async Task<ActionResult<IEnumerable<SettlementRa |  |
| OmegaCelestialController.cs | 170 | GET | `api/[controller]/settlement-rails/real-time` | public async Task<ActionResult<IEnumerable<SettlementRa |  |
| OmegaCelestialController.cs | 195 | POST | `api/[controller]/korebridge/orchestrate` | public async Task<ActionResult<KoreBridgeResult>> Orche |  |
| OmegaCelestialController.cs | 235 | GET | `api/[controller]/korebridge/networks/protocol/{protocol}` | public async Task<ActionResult<IEnumerable<KoreBridgeNe |  |
| OmegaCelestialController.cs | 258 | GET | `api/[controller]/korebridge/networks/fast` | public async Task<ActionResult<IEnumerable<KoreBridgeNe |  |
| OmegaEscrowController.cs | 46 | POST | `api/omega-escrow/execute` | public async Task<IActionResult> ExecuteOmegaEscrow( | anon |
| OmegaEscrowController.cs | 136 | POST | `api/omega-escrow/release/{escrowId}` | public async Task<IActionResult> ReleaseEscrow( |  |
| OmegaEscrowController.cs | 176 | POST | `api/omega-escrow/rollback/{escrowId}` | public async Task<IActionResult> RollbackEscrow( |  |
| OmegaEscrowController.cs | 212 | GET | `api/omega-escrow/monitor/{uetr}` | public async Task<IActionResult> MonitorBankConfirmatio | anon |
| OmegaEscrowController.cs | 264 | POST | `api/omega-escrow/quest/begin-2pc` | public async Task<IActionResult> BeginQuestTwoPhaseComm | anon |
| OmegaEscrowController.cs | 299 | POST | `api/omega-escrow/quest/commit/{questTransactionId}` | public async Task<IActionResult> CommitQuestTransaction |  |
| OmegaEscrowController.cs | 333 | POST | `api/omega-escrow/quest/abort/{questTransactionId}` | public async Task<IActionResult> AbortQuestTransaction( |  |
| OmegaEscrowController.cs | 364 | POST | `api/omega-escrow/quest/quantum-proof/{questTransactionId}` | public async Task<IActionResult> ReportQuantumLedgerPro |  |
| OmegaEscrowController.cs | 468 | POST | `api/omega-escrow/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| OmegaEscrowController.cs | 495 | POST | `api/omega-escrow/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| OmegaEscrowController.cs | 521 | POST | `api/omega-escrow/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| OmegaEscrowController.cs | 533 | POST | `api/omega-escrow/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| OmegaEscrowController.cs | 545 | POST | `api/omega-escrow/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| OmegaUltraController.cs | 495 | GET | `api/omega-ultra/banks` | public async Task<IActionResult> GetBanks(CancellationT | anon |
| OmegaUltraController.cs | 539 | GET | `api/omega-ultra/banks/{bankId}` | public async Task<IActionResult> GetBank(string bankId, | anon |
| OmegaUltraController.cs | 599 | POST | `api/omega-ultra/banks/{bankId}/letter` | public async Task<IActionResult> GenerateBankLetter( | anon |
| OmegaUltraController.cs | 713 | GET | `api/omega-ultra/banks/{bankId}/letter/download` | public async Task<IActionResult> DownloadBankLetter(str | anon |
| OmegaUltraController.cs | 823 | POST | `api/omega-ultra/banks/letters/generate-all` | public async Task<IActionResult> GenerateAllBankLetters | anon |
| OmegaUltraController.cs | 1215 | GET | `api/omega-ultra/templates/letter` | public async Task<IActionResult> GetLetterTemplate(Canc | anon |
| OmniversalSettlementController.cs | 55 | GET | `api/settlement/layers` | public ActionResult<SettlementLayerListResponse> GetSet | anon |
| OmniversalSettlementController.cs | 80 | GET | `api/settlement/escrows` | public ActionResult<EscrowContractListResponse> GetEscr | anon |
| OmniversalSettlementController.cs | 106 | GET | `api/settlement/lick/variants` | public ActionResult<LickVariantListResponse> GetLickVar | anon |
| OmniversalSettlementController.cs | 132 | GET | `api/settlement/types` | public ActionResult<SettlementTypeListResponse> GetSett | anon |
| OmniversalSettlementController.cs | 156 | POST | `api/settlement/health/aggregate` | public async Task<ActionResult<SettlementLayerHealthRes |  |
| OmniversalSettlementController.cs | 167 | POST | `api/settlement/escrows/orchestrate` | public async Task<ActionResult<EscrowOrchestrationResul |  |
| OmniversalSettlementController.cs | 178 | POST | `api/settlement/lick/orchestrate` | public async Task<ActionResult<LickAuthenticationResult |  |
| OmniversalSettlementController.cs | 189 | POST | `api/settlement/execute` | public async Task<ActionResult<SettlementExecutionResul |  |
| OmniversalSettlementController.cs | 237 | POST | `api/settlement/genesis/phase6/execute` | public async Task<ActionResult<GenesisPhase6Result>> Ex | anon |
| OmniversalSettlementController.cs | 248 | GET | `api/settlement/layers/{layerNumber}` | public ActionResult<SettlementLayerInfo> GetLayerByNumb | anon |
| OmniversalSettlementController.cs | 271 | GET | `api/settlement/escrows/type/{escrowType}` | public ActionResult<EscrowContractListResponse> GetEscr | anon |
| OmniversalSettlementController.cs | 304 | GET | `api/settlement/lick/level/{lickLevel}` | public ActionResult<LickVariantListResponse> GetLickVar | anon |
| OmniversalSettlementController.cs | 337 | GET | `api/settlement/escrows/{contractId}` | public ActionResult<EscrowContractInfo> GetEscrowContra | anon |
| OmniversalSettlementController.cs | 361 | GET | `api/settlement/lick/variants/{variantId}` | public ActionResult<LickVariantInfo> GetLickVariantById | anon |
| OmniversalSettlementController.cs | 391 | POST | `api/settlement/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| OmniversalSettlementController.cs | 418 | POST | `api/settlement/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| OmniversalSettlementController.cs | 444 | POST | `api/settlement/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| OmniversalSettlementController.cs | 456 | POST | `api/settlement/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| OmniversalSettlementController.cs | 468 | POST | `api/settlement/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| OmniViewApiController.cs | 43 | GET | `api/omniview/trace` | public IActionResult GetTrace([FromQuery] string uetr = |  |
| OmniViewApiController.cs | 44 | GET | `api/v1/omniview/trace` | public IActionResult GetTrace([FromQuery] string uetr = |  |
| OmniViewApiController.cs | 91 | GET | `api/omniview/beneficiary` | public IActionResult GetBeneficiary([FromQuery] string  |  |
| OmniViewApiController.cs | 92 | GET | `api/v1/omniview/beneficiary` | public IActionResult GetBeneficiary([FromQuery] string  |  |
| OmniviewController.cs | 109 | GET | `api/[controller]/apo/{vaultId}` | public async Task<IActionResult> GetApoVisibility( |  |
| OnboardingController.cs | 475 | POST | `api/[controller]/create-callable-vault` | public async Task<IActionResult> CreateCallableVaultWit |  |
| OnboardingController.cs | 572 | POST | `api/[controller]/bank-account-owner` | public async Task<IActionResult> CreateBankAccountOwner |  |
| OnboardingController.cs | 752 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| OnOffRampController.cs | 39 | POST | `api/[controller]/on-ramp` | public async Task<IActionResult> OnRamp([FromBody] Ramp |  |
| OnOffRampController.cs | 50 | POST | `api/[controller]/off-ramp` | public async Task<IActionResult> OffRamp([FromBody] Ram |  |
| OpenBankingAccountDocController.cs | 33 | POST | `api/v1/openbanking/accounts/{accountNumber}/statements` | public async Task<IActionResult> GetAccountStatement(st |  |
| OpenBankingAccountDocController.cs | 143 | POST | `api/v1/openbanking/accounts/{accountNumber}/unified-view` | public async Task<IActionResult> GetAccountUnifiedView( |  |
| OpenBankingController.cs | 52 | POST | `api/open-banking/account-information/accounts` | public async Task<IActionResult> GetAccountInformation( |  |
| OpenBankingController.cs | 93 | POST | `api/open-banking/payment-initiation/payments` | public async Task<IActionResult> InitiatePayment([FromB |  |
| OpenBankingController.cs | 177 | POST | `api/open-banking/webhooks/settlement` | public async Task<IActionResult> ReceiveSettlementWebho | anon |
| OpenBankingController.cs | 209 | GET | `api/open-banking/regions/{region}/compliance` | public async Task<IActionResult> GetRegionalCompliance( |  |
| OpenBankingController.cs | 238 | POST | `api/open-banking/consent/authorize` | public async Task<IActionResult> AuthorizeConsent([From |  |
| OpenBankingController.cs | 276 | GET | `api/open-banking/consent/callback` | public async Task<IActionResult> ConsentCallback([FromQ | anon |
| OpenBankingController.cs | 317 | GET | `api/open-banking/consents` | public async Task<IActionResult> GetUserConsents([FromQ |  |
| OpenBankingController.cs | 357 | DELETE | `api/open-banking/consents/{consentId}` | public async Task<IActionResult> RevokeConsent(string c |  |
| OpenBankingController.cs | 381 | POST | `api/open-banking/sync/accounts` | public async Task<IActionResult> SyncAccountsWithLick([ | anon |
| OpenBankingController.cs | 443 | GET | `api/open-banking/nostro/accounts` | public IActionResult GetAllNostroAccounts() |  |
| OpenBankingController.cs | 543 | POST | `api/open-banking/webhooks/absa` | public async Task<IActionResult> ReceiveAbsaWebhook([Fr | anon |
| OpenBankingController.cs | 642 | POST | `api/open-banking/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| OpenBankingController.cs | 669 | POST | `api/open-banking/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| OpenBankingController.cs | 695 | POST | `api/open-banking/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| OpenBankingController.cs | 707 | POST | `api/open-banking/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| OpenBankingController.cs | 719 | POST | `api/open-banking/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| OpenBankingController.cs | 731 | POST | `api/open-banking/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| OpenBankingController.cs | 767 | GET | `api/open-banking/banks` | public IActionResult ListSupportedBanks() | anon |
| OpenBankingTransferController.cs | 28 | POST | `api/v1/openbanking/transfer` | public async Task<IActionResult> Transfer([FromBody] Js |  |
| OpenBankingTransferController.cs | 86 | GET | `api/v1/openbanking/accounts` | public async Task<IActionResult> GetAccounts([FromQuery |  |
| OpenBankingTransferController.cs | 123 | POST | `api/v1/openbanking/payment` | public async Task<IActionResult> Payment([FromBody] Jso |  |
| OrchestrationController.cs | 64 | POST | `api/orchestration/ecosystem/settlement-slice` | public async Task<IActionResult> ExecuteEcosystemSettle |  |
| OrchestratorGfo777Controller.cs | 31 | POST | `api/v1/orchestrator/gfo777/force` | public async Task<IActionResult> ForceOperation([FromBo |  |
| PacsController.cs | 55 | POST | `api/pacs/008.001.08` | public async Task<IActionResult> ProcessPacs008Message( |  |
| PacsController.cs | 137 | POST | `api/pacs/cancel-payment` | public async Task<IActionResult> CancelPayment([FromBod |  |
| PacsController.cs | 177 | POST | `api/pacs/webhook` | public async Task<IActionResult> ReceivePacsWebhook([Fr | anon |
| PacsController.cs | 262 | POST | `api/pacs/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| PacsController.cs | 274 | POST | `api/pacs/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| PacsController.cs | 301 | POST | `api/pacs/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| PacsController.cs | 327 | POST | `api/pacs/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| PacsController.cs | 339 | POST | `api/pacs/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| PacsController.cs | 351 | POST | `api/pacs/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| Parallel10ExecutionController.cs | 83 | POST | `api/parallel10/treasury-link-batch` | public async Task<IActionResult> BatchTreasuryLink([Fro | anon |
| Parallel10ExecutionController.cs | 231 | POST | `api/parallel10/vault-pair-batch` | public async Task<IActionResult> BatchVaultPair([FromBo | anon |
| Parallel10ExecutionController.cs | 379 | POST | `api/parallel10/transfer-batch` | public async Task<IActionResult> BatchTransfer([FromBod | anon |
| Parallel30ExecutionController.cs | 83 | POST | `api/parallel/treasury-link-batch` | public async Task<IActionResult> BatchTreasuryLink([Fro | anon |
| Parallel30ExecutionController.cs | 231 | POST | `api/parallel/vault-pair-batch` | public async Task<IActionResult> BatchVaultPair([FromBo | anon |
| Parallel30ExecutionController.cs | 379 | POST | `api/parallel/transfer-batch` | public async Task<IActionResult> BatchTransfer([FromBod | anon |
| Parallel40ExecutionController.cs | 57 | POST | `api/parallel40/treasury-link-batch` | public async Task<IActionResult> BatchTreasuryLink( |  |
| Parallel40ExecutionController.cs | 148 | POST | `api/parallel40/vault-pair-batch` | public async Task<IActionResult> BatchVaultPair( |  |
| PartnerAdminController.cs | 1068 | GET | `api/partner-admin/monitoring/pipeline` | public async Task<IActionResult> GetMonitoringPipeline( |  |
| PartnerPortalController.cs | 227 | POST | `api/partner-portal/{partnerId}/integrations/{integrationId}/reconcile` | public async Task<IActionResult> Reconcile(string partn |  |
| PasaBridgeController.cs | 44 | POST | `api/[controller]/submit` | public async Task<IActionResult> Submit([FromBody] Pasa |  |
| PasaBridgeController.cs | 64 | POST | `api/[controller]/submit/{rail}` | public async Task<IActionResult> SubmitToRail( |  |
| PasaInfrastructureController.cs | 88 | POST | `api/v1/pasa/nodedesk/submit` | public Task<IActionResult> NodeDeskSubmit([FromBody] Pa |  |
| PasaInfrastructureController.cs | 127 | POST | `api/v1/pasa/acknowledgment/verify` | public Task<IActionResult> AcknowledgmentVerify([FromBo |  |
| PasaInfrastructureController.cs | 165 | POST | `api/v1/pasa/clearing/execute` | public Task<IActionResult> ClearingExecute([FromBody] P |  |
| PasaInfrastructureController.cs | 207 | POST | `api/v1/pasa/nodedesk/crossing/confirm` | public Task<IActionResult> NodeDeskCrossingConfirm([Fro |  |
| PayBlockXController.cs | 39 | POST | `api/[controller]/payment` | public async Task<IActionResult> CreatePayment([FromBod |  |
| PayBlockXController.cs | 50 | GET | `api/[controller]/payment/{paymentId}` | public async Task<IActionResult> GetPayment(string paym |  |
| PayBlockXController.cs | 61 | POST | `api/[controller]/payment/{paymentId}/finalize` | public async Task<IActionResult> FinalizePayment(string |  |
| PayBlockXController.cs | 71 | GET | `api/[controller]/payments` | public async Task<IActionResult> ListPayments([FromQuer |  |
| PayBlockXController.cs | 82 | POST | `api/[controller]/batch` | public async Task<IActionResult> BatchPayments([FromBod | anon |
| PayLockXController.cs | 39 | POST | `api/[controller]/lock` | public async Task<IActionResult> LockPayment([FromBody] |  |
| PayLockXController.cs | 94 | POST | `api/[controller]/escrow` | public async Task<IActionResult> CreateEscrowLock([From | anon |
| PaymentController.cs | 42 | GET | `api/[controller]/cards` | public async Task<IActionResult> GetAllCards() |  |
| PaymentController.cs | 84 | POST | `api/[controller]/cards/{cardId}/test` | public async Task<IActionResult> TestCard(string cardId |  |
| PaymentController.cs | 117 | POST | `api/[controller]/cards/{cardId}/status` | public async Task<IActionResult> UpdateCardStatus(strin |  |
| PaymentController.cs | 146 | GET | `api/[controller]/page` | public async Task<IActionResult> PaymentPage() |  |
| PaymentController.cs | 407 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| PaymentDocumentationController.cs | 35 | POST | `api/payments/v1/{uetr}/proof-of-payment` | public async Task<IActionResult> GetProofOfPayment(stri | anon |
| PaymentDocumentationController.cs | 126 | POST | `api/payments/v1/{uetr}/deposit-slip` | public async Task<IActionResult> GetDepositSlip(string  | anon |
| PaymentDocumentationController.cs | 200 | POST | `api/payments/v1/{uetr}/wire-confirmation` | public async Task<IActionResult> GetWireConfirmation(st | anon |
| PaymentExecutionController.cs | 67 | POST | `api/v1/payment/execute` | public async Task<IActionResult> ExecutePayment([FromBo | authz:(Policy = "TransfersWrite")] |
| PaymentExecutionController.cs | 117 | POST | `api/v1/payment/refund` | public async Task<IActionResult> RefundPayment([FromBod | authz:(Policy = "TransfersWrite")] |
| PaymentExecutionController.cs | 176 | POST | `api/v1/payment/settlement` | public async Task<IActionResult> SettlePayment([FromBod |  |
| PaymentExecutionController.cs | 201 | POST | `api/v1/payment/reconciliation` | public async Task<IActionResult> ReconcilePayment([From | authz:(Policy = "TransfersWrite")] |
| PaymentExecutionController.cs | 260 | POST | `api/v1/payment/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| PaymentExecutionController.cs | 287 | POST | `api/v1/payment/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| PaymentExecutionController.cs | 313 | POST | `api/v1/payment/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| PaymentExecutionController.cs | 327 | POST | `api/v1/payment/cross-integration/sync` | public IActionResult CrossIntegrationSync([FromBody] ob |  |
| PaymentExecutionController.cs | 338 | POST | `api/v1/payment/orchestrator/execute` | public IActionResult OrchestratorExecute([FromBody] obj | anon |
| PaymentGatewayController.cs | 91 | POST | `api/gateway/process-payment` | public async Task<IActionResult> ProcessPayment( |  |
| PaymentOpsController.cs | 34 | POST | `api/universal-settlement/initiate` | public async Task<IActionResult> InitiateUniversalSettl |  |
| PaymentRecoveryController.cs | 57 | GET | `api/v1/payment-recovery/stuck-payments` | public async Task<IActionResult> GetStuckPayments( |  |
| PaymentRecoveryController.cs | 114 | POST | `api/v1/payment-recovery/retry-swift-dispatch` | public async Task<IActionResult> RetrySwiftDispatch( |  |
| PaymentRecoveryController.cs | 291 | GET | `api/v1/payment-recovery/db-status-audit` | public async Task<IActionResult> DbStatusAudit(Cancella |  |
| PaymentRecoveryController.cs | 327 | GET | `api/v1/payment-recovery/top-payments-raw` | public async Task<IActionResult> TopPaymentsRaw( |  |
| PaymentsController.cs | 41 | POST | `api/[controller]` | public async Task<IActionResult> Create([FromBody] Paym |  |
| PaymentsController.cs | 57 | POST | `api/[controller]/postpaymentreport` | public async Task<IActionResult> PostPaymentReport([Fro | anon |
| PaymentsController.cs | 158 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| PayShapController.cs | 52 | POST | `api/v1/payments/payshap/payment` | public async Task<IActionResult> SendInstantPayment([Fr |  |
| PayShapController.cs | 104 | POST | `api/v1/payments/payshap/rtp` | public async Task<IActionResult> CreateRequestToPay([Fr |  |
| PayShapController.cs | 121 | GET | `api/v1/payments/payshap/proxy/resolve` | public async Task<IActionResult> ResolveProxy([FromQuer |  |
| PayShapController.cs | 133 | GET | `api/v1/payments/payshap/transaction/{txnId}` | public async Task<IActionResult> GetTransactionStatus(s |  |
| PayShapController.cs | 144 | POST | `api/v1/payments/payshap/qr/generate` | public async Task<IActionResult> GenerateQrCode([FromBo | anon |
| PayShapController.cs | 156 | GET | `api/v1/payments/payshap/banks` | public IActionResult GetParticipatingBanks() | anon |
| PayShapController.cs | 174 | POST | `api/v1/payments/payshap/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| PayShapController.cs | 177 | POST | `api/v1/payments/payshap/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody | anon |
| PayShapController.cs | 180 | POST | `api/v1/payments/payshap/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  | anon |
| PayShapController.cs | 183 | POST | `api/v1/payments/payshap/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ | anon |
| PayShapController.cs | 186 | POST | `api/v1/payments/payshap/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| PayShapSubmissionController.cs | 104 | POST | `api/v1/payments/initiate` | public Task<IActionResult> InitiatePayment([FromBody] P |  |
| PayShapSubmissionController.cs | 105 | POST | `v1/payments/initiate` | public Task<IActionResult> InitiatePayment([FromBody] P |  |
| PayShapSubmissionController.cs | 156 | POST | `api/v1/payshap/submit` | public Task<IActionResult> SubmitPayShap([FromBody] Rai |  |
| PayShapSubmissionController.cs | 207 | POST | `api/v1/rtc/submit` | public async Task<IActionResult> SubmitRtc([FromBody] R |  |
| PaystackController.cs | 50 | POST | `api/v1/payments/paystack/transaction/initialize` | public async Task<IActionResult> InitializeTransaction( |  |
| PaystackController.cs | 63 | GET | `api/v1/payments/paystack/transaction/verify/{reference}` | public async Task<IActionResult> VerifyTransaction(stri |  |
| PaystackController.cs | 74 | POST | `api/v1/payments/paystack/transfer/recipient` | public async Task<IActionResult> CreateTransferRecipien |  |
| PaystackController.cs | 85 | POST | `api/v1/payments/paystack/transfer/initiate` | public async Task<IActionResult> InitiateTransfer([From |  |
| PaystackController.cs | 98 | GET | `api/v1/payments/paystack/transfer/verify/{reference}` | public async Task<IActionResult> VerifyTransfer(string  |  |
| PaystackController.cs | 109 | GET | `api/v1/payments/paystack/bank/resolve` | public async Task<IActionResult> ResolveAccount([FromQu |  |
| PaystackController.cs | 120 | GET | `api/v1/payments/paystack/balance` | public async Task<IActionResult> GetBalances(Cancellati | anon |
| PaystackController.cs | 131 | GET | `api/v1/payments/paystack/banks` | public async Task<IActionResult> ListBanks([FromQuery]  | anon |
| PaystackController.cs | 153 | POST | `api/v1/payments/paystack/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| PaystackController.cs | 156 | POST | `api/v1/payments/paystack/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody | anon |
| PaystackController.cs | 159 | POST | `api/v1/payments/paystack/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  | anon |
| PaystackController.cs | 162 | POST | `api/v1/payments/paystack/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ | anon |
| PaystackController.cs | 165 | POST | `api/v1/payments/paystack/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| PostCertificateExecutionController.cs | 183 | POST | `api/pcel/execution/acknowledge` | public async Task<IActionResult> AcknowledgePosting( |  |
| PostCertificateExecutionController.cs | 230 | POST | `api/pcel/execution/confirm` | public async Task<IActionResult> ConfirmPosting( |  |
| PostCertificateExecutionController.cs | 282 | POST | `api/pcel/execution/fail` | public async Task<IActionResult> MarkPostingFailed( |  |
| PostCertificateExecutionController.cs | 333 | POST | `api/pcel/sentinel/execute` | public async Task<IActionResult> SentinelExecuteLocalPo |  |
| PostingController.cs | 43 | POST | `api/[controller]/apply` | public async Task<IActionResult> ApplyPosting([FromBody |  |
| PostingController.cs | 135 | GET | `api/[controller]/history/{vaultId}` | public async Task<IActionResult> GetPostingHistory(stri |  |
| PostingController.cs | 152 | GET | `api/[controller]/entry/{ledgerEntryId}` | public async Task<IActionResult> GetLedgerEntry(string  |  |
| PostPaymentReportController.cs | 56 | POST | `api/postpaymentreport` | public async Task<IActionResult> Generate([FromBody] Po |  |
| PostPaymentReportController.cs | 57 | POST | `api/postpaymentreport//api/v1/postpaymentreport` | public async Task<IActionResult> Generate([FromBody] Po |  |
| PostPaymentReportController.cs | 142 | POST | `api/postpaymentreport/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| PostPaymentReportController.cs | 169 | POST | `api/postpaymentreport/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| PostPaymentReportController.cs | 195 | POST | `api/postpaymentreport/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| PostPaymentReportController.cs | 207 | POST | `api/postpaymentreport/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| PostPaymentReportController.cs | 219 | POST | `api/postpaymentreport/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| PostSettlementController.cs | 60 | POST | `api/payments/ingest/bank-ack` | public async Task<IActionResult> IngestBankAck([FromBod | anon |
| PostSettlementController.cs | 112 | POST | `api/payments/ingest/settlement-confirmation` | public async Task<IActionResult> IngestSettlementConfir | anon |
| PostSettlementController.cs | 165 | POST | `api/payments/ingest/posting-visibility` | public async Task<IActionResult> IngestPostingVisibilit | anon |
| PostSettlementController.cs | 270 | GET | `api/payments/queue/post-credit-pending` | public async Task<IActionResult> GetPostCreditPendingQu | anon |
| PostSettlementController.cs | 308 | POST | `api/payments/{koreId}/rerun-request` | public async Task<IActionResult> RequestRerun(string ko | anon |
| PostSettlementController.cs | 408 | POST | `api/payments/~/api/sentinel/triggers/{triggerId}/resolve` | public async Task<IActionResult> ResolveTrigger(string  | anon |
| PostSettlementController.cs | 466 | GET | `api/payments/search/uetr/{uetr}` | public async Task<IActionResult> SearchPaymentByUetr(st | anon |
| PostSettlementController.cs | 538 | GET | `api/payments/{koreId}/history` | public async Task<IActionResult> GetPaymentHistory(stri | anon |
| PostSettlementController.cs | 575 | GET | `api/payments/{koreId}/evidences` | public async Task<IActionResult> GetPaymentEvidences(st | anon |
| PostSettlementController.cs | 613 | GET | `api/payments/~/api/sentinel/escalations/active` | public async Task<IActionResult> GetActiveEscalations( | anon |
| PostSettlementController.cs | 650 | POST | `api/payments/~/api/sentinel/escalations/{escalationId}/acknowledge` | public async Task<IActionResult> AcknowledgeEscalation( | anon |
| PostSettlementController.cs | 784 | POST | `api/payments/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| PostSettlementController.cs | 811 | POST | `api/payments/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| PostSettlementController.cs | 837 | POST | `api/payments/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| PostSettlementController.cs | 849 | POST | `api/payments/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| PostSettlementController.cs | 861 | POST | `api/payments/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| ProductionCryptoController.cs | 41 | POST | `api/production/crypto-withdraw` | public async Task<IActionResult> WithdrawCrypto([FromBo |  |
| PrologisBankOfAmericaController.cs | 44 | POST | `api/bank-of-america/create-vault` | public async Task<IActionResult> CreateVault([FromBody] |  |
| PrologisBankOfAmericaController.cs | 74 | POST | `api/bank-of-america/pull-liquidity` | public async Task<IActionResult> PullLiquidity([FromBod |  |
| PrologisBankOfAmericaController.cs | 104 | POST | `api/bank-of-america/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| PrologisBankOfAmericaController.cs | 134 | POST | `api/bank-of-america/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| PrologisBankOfAmericaController.cs | 164 | POST | `api/bank-of-america/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| PrologisBankOfAmericaController.cs | 208 | POST | `api/bank-of-america/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| PrologisBankOfAmericaController.cs | 235 | POST | `api/bank-of-america/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| PrologisBankOfAmericaController.cs | 261 | POST | `api/bank-of-america/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| PrologisBankOfAmericaController.cs | 273 | POST | `api/bank-of-america/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| PrologisBankOfAmericaController.cs | 285 | POST | `api/bank-of-america/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| PrologisBankOfAmericaController.cs | 297 | POST | `api/bank-of-america/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| PrologisBankOfAmericaController.cs | 333 | GET | `api/bank-of-america/banks` | public IActionResult ListSupportedBanks() | anon |
| PrologisBofAController.cs | 44 | POST | `api/prologis-bofa/create-vault` | public async Task<IActionResult> CreateVault([FromBody] | anon |
| PrologisBofAController.cs | 135 | POST | `api/prologis-bofa/generate-pacs008` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| PrologisBofAController.cs | 178 | POST | `api/prologis-bofa/broadcast-wallet` | public async Task<IActionResult> BroadcastWallet([FromB |  |
| PrologisBofAController.cs | 221 | POST | `api/prologis-bofa/submit-payment` | public async Task<IActionResult> SubmitPayment([FromBod |  |
| QuantumDNSController.cs | 132 | POST | `api/quantum-dns/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| QuantumInfiniteController.cs | 180 | GET | `api/quantum/swaps/types` | public IActionResult ListAtomicSwapTypes() | anon |
| QuantumInfiniteController.cs | 214 | POST | `api/quantum/swaps/orchestrate` | public async Task<IActionResult> OrchestrateAtomicSwaps | anon |
| QuantumPostmanController.cs | 43 | POST | `qpm/v3/escrow` | public async Task<IActionResult> ProcessEscrowSettlemen | anon |
| QuantumPostmanController.cs | 184 | POST | `qpm/v3/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| RailMaturityController.cs | 43 | POST | `api/rail-maturity/score` | public async Task<IActionResult> ScoreRail([FromBody] R |  |
| RailMaturityController.cs | 80 | GET | `api/rail-maturity/score/{scoreId}` | public async Task<IActionResult> GetScore(string scoreI |  |
| RailMaturityController.cs | 97 | GET | `api/rail-maturity/history/{tenantId}/{railId}` | public async Task<IActionResult> GetScoreHistory(string |  |
| RailMaturityController.cs | 131 | GET | `api/rail-maturity/latest/{tenantId}/{railId}` | public async Task<IActionResult> GetLatestScore(string  |  |
| RailMaturityController.cs | 215 | POST | `api/rail-maturity/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| RailMaturityController.cs | 242 | POST | `api/rail-maturity/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| RailMaturityController.cs | 268 | POST | `api/rail-maturity/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| RailMaturityController.cs | 280 | POST | `api/rail-maturity/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| RailMaturityController.cs | 292 | POST | `api/rail-maturity/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| RailsController.cs | 43 | POST | `api/rails/provision` | public async Task<IActionResult> ProvisionRail([FromBod |  |
| RailsController.cs | 74 | GET | `api/rails/{railId}` | public async Task<IActionResult> GetRail(string railId) |  |
| RailsController.cs | 103 | GET | `api/rails/tenant/{tenantId}` | public async Task<IActionResult> ListRails(string tenan |  |
| RailsController.cs | 133 | POST | `api/rails/{railId}/activate` | public async Task<IActionResult> ActivateRail(string ra |  |
| RailsController.cs | 148 | POST | `api/rails/{railId}/deactivate` | public async Task<IActionResult> DeactivateRail(string  |  |
| RailsController.cs | 163 | POST | `api/rails/sync` | public async Task<IActionResult> SyncRail([FromBody] Ra |  |
| RailsController.cs | 188 | POST | `api/rails/{railId}/reconcile` | public async Task<IActionResult> ReconcileRail(string r |  |
| RailsController.cs | 203 | POST | `api/rails/{railId}/drift-detect` | public async Task<IActionResult> DetectDrift(string rai |  |
| RailsController.cs | 248 | POST | `api/rails/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| RailsController.cs | 275 | POST | `api/rails/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| RailsController.cs | 301 | POST | `api/rails/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| RailsController.cs | 313 | POST | `api/rails/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| RailsController.cs | 325 | POST | `api/rails/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| RailsyncCanonicalPaymentController.cs | 100 | GET | `api/v1/railsync/canonical-payments/{uetr}` | public async Task<IActionResult> GetPayment(string uetr |  |
| RailsyncCanonicalPaymentController.cs | 163 | POST | `api/v1/railsync/canonical-payments/{uetr}/evidence` | public async Task<IActionResult> RecordEvidence( |  |
| RailsyncCanonicalPaymentController.cs | 173 | POST | `api/v1/railsync/canonical-payments//api/v1/investec/iso20022/inbound/pacs002` | public async Task<IActionResult> InboundInvestecPacs002 |  |
| RecognitionController.cs | 135 | GET | `api/[controller]/packs/{bankProfile}` | public async Task<IActionResult> ListPacks(string bankP |  |
| ReconcileController.cs | 78 | POST | `api/reconcile/transactions` | public async Task<IActionResult> CreateTransaction([Fro |  |
| ReconcileController.cs | 275 | GET | `api/reconcile/transactions/{id}` | public async Task<IActionResult> GetTransaction(long id |  |
| ReconcileController.cs | 301 | GET | `api/reconcile/transactions/by-uetr/{uetr}` | public async Task<IActionResult> GetTransactionByUetr(s |  |
| ReconcileController.cs | 329 | POST | `api/reconcile/transactions/{id}/poll` | public async Task<IActionResult> ForcePoll(long id) |  |
| ReconcileController.cs | 369 | GET | `api/reconcile/incidents` | public async Task<IActionResult> GetIncidents( |  |
| ReconcileController.cs | 440 | POST | `api/reconcile/incidents/{id}/ack` | public async Task<IActionResult> AcknowledgeIncident(lo |  |
| ReconcileController.cs | 483 | GET | `api/reconcile/incidents/{id}/instruction-payload` | public async Task<IActionResult> GetInstructionPayload( |  |
| ReconcileController.cs | 540 | POST | `api/reconcile/incidents/{id}/resume-automation` | public async Task<IActionResult> ResumeAutomation(long  |  |
| ReconcileController.cs | 588 | POST | `api/reconcile/incidents/{id}/close` | public async Task<IActionResult> CloseIncident(long id, |  |
| ReconcileController.cs | 632 | GET | `api/reconcile/transactions/{id}/evidence` | public async Task<IActionResult> GetTransactionEvidence |  |
| ReconcileController.cs | 678 | GET | `api/reconcile/corridors` | public async Task<IActionResult> GetCorridorConfigurati |  |
| ReconcileController.cs | 717 | GET | `api/reconcile/stats` | public async Task<IActionResult> GetStats() |  |
| ReconcileController.cs | 931 | POST | `api/reconcile/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| ReconcileController.cs | 958 | POST | `api/reconcile/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| ReconcileController.cs | 984 | POST | `api/reconcile/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| ReconcileController.cs | 996 | POST | `api/reconcile/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| ReconcileController.cs | 1008 | POST | `api/reconcile/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| RemyAlchemyController.cs | 50 | POST | `api/bridge/remy-alchemy/erc20-transfer` | public async Task<IActionResult> ExecuteErc20Transfer([ |  |
| RemyAlchemyController.cs | 121 | POST | `api/bridge/remy-alchemy/eth-transfer` | public async Task<IActionResult> ExecuteEthTransfer([Fr |  |
| RemyAlchemyController.cs | 190 | POST | `api/bridge/remy-alchemy/vale-bridge` | public async Task<IActionResult> ExecuteValeBridgeTrans |  |
| RemyAlchemyController.cs | 270 | GET | `api/bridge/remy-alchemy/balance/erc20/{address}` | public async Task<IActionResult> GetErc20Balance(string |  |
| RemyAlchemyController.cs | 322 | GET | `api/bridge/remy-alchemy/balance/eth/{address}` | public async Task<IActionResult> GetEthBalance(string a |  |
| RemyAlchemyController.cs | 360 | GET | `api/bridge/remy-alchemy/gas-price` | public async Task<IActionResult> GetGasPrice() |  |
| RemyAlchemyController.cs | 397 | GET | `api/bridge/remy-alchemy/transaction/{txHash}` | public async Task<IActionResult> GetTransactionStatus(s |  |
| RemyAlchemyController.cs | 471 | GET | `api/bridge/remy-alchemy/config` | public IActionResult GetConfiguration() | anon |
| RevolutController.cs | 53 | POST | `api/v1/revolut/transfer` | public async Task<IActionResult> Transfer([FromBody] Re |  |
| RevolutController.cs | 73 | POST | `api/v1/revolut/payment` | public async Task<IActionResult> Payment([FromBody] Rev |  |
| RevolutController.cs | 111 | POST | `api/v1/revolut/transfer/high-value` | public async Task<IActionResult> HighValueTransfer([Fro |  |
| SaharaSandsController.cs | 203 | POST | `api/v1/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| SAPaymentsReconciliationController.cs | 50 | POST | `api/sa-reconciliation/directive/execute` | public async Task<IActionResult> ExecuteFullDirective( |  |
| SAPaymentsReconciliationController.cs | 132 | POST | `api/sa-reconciliation/phase1/extract` | public async Task<IActionResult> ExtractPortfolio( |  |
| SAPaymentsReconciliationController.cs | 179 | POST | `api/sa-reconciliation/phase2/reconcile` | public async Task<IActionResult> RunReconciliationLayer |  |
| SAPaymentsReconciliationController.cs | 227 | POST | `api/sa-reconciliation/phase3/enforce-visibility` | public async Task<IActionResult> EnforceVisibility( |  |
| SAPaymentsReconciliationController.cs | 273 | POST | `api/sa-reconciliation/phase4/clarify-compliance` | public async Task<IActionResult> ClarifyCompliance( |  |
| SAPaymentsReconciliationController.cs | 315 | POST | `api/sa-reconciliation/phase5/evidence-pack` | public async Task<IActionResult> GenerateEvidencePack( |  |
| SAPaymentsReconciliationController.cs | 431 | POST | `api/sa-reconciliation/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| SAPaymentsReconciliationController.cs | 458 | POST | `api/sa-reconciliation/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SAPaymentsReconciliationController.cs | 484 | POST | `api/sa-reconciliation/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SAPaymentsReconciliationController.cs | 496 | POST | `api/sa-reconciliation/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SAPaymentsReconciliationController.cs | 508 | POST | `api/sa-reconciliation/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| SecurityEnforcementController.cs | 41 | POST | `api/security-enforcement/policies` | public async Task<IActionResult> CreatePolicy([FromBody |  |
| SecurityEnforcementController.cs | 57 | GET | `api/security-enforcement/policies/{policyId}` | public async Task<IActionResult> GetPolicy(string polic |  |
| SecurityEnforcementController.cs | 74 | GET | `api/security-enforcement/policies` | public async Task<IActionResult> ListPolicies([FromQuer |  |
| SecurityEnforcementController.cs | 90 | PUT | `api/security-enforcement/policies/{policyId}` | public async Task<IActionResult> UpdatePolicy(string po |  |
| SecurityEnforcementController.cs | 105 | POST | `api/security-enforcement/events` | public async Task<IActionResult> RecordEvent([FromBody] |  |
| SecurityEnforcementController.cs | 122 | GET | `api/security-enforcement/events` | public async Task<IActionResult> GetEvents([FromQuery]  |  |
| SecurityEnforcementController.cs | 137 | GET | `api/security-enforcement/dashboard` | public async Task<IActionResult> GetDashboard([FromQuer | anon |
| SecurityEnforcementController.cs | 185 | POST | `api/security-enforcement/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| SecurityEnforcementController.cs | 212 | POST | `api/security-enforcement/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SecurityEnforcementController.cs | 238 | POST | `api/security-enforcement/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SecurityEnforcementController.cs | 250 | POST | `api/security-enforcement/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SecurityEnforcementController.cs | 262 | POST | `api/security-enforcement/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| SentinelApiController.cs | 256 | POST | `api/Sentinel/report-condition` | public IActionResult ReportCondition([FromBody] Sentine |  |
| SentinelApiController.cs | 257 | POST | `api/v1/Sentinel/report-condition` | public IActionResult ReportCondition([FromBody] Sentine |  |
| SentinelBehavioralAnalyticsController.cs | 135 | GET | `api/v1/sentinel/ai/behavior/peer-comparison/{entityId}` | public IActionResult PeerComparison(string entityId, [F |  |
| SentinelChatController.cs | 43 | POST | `api/sentinel-chat/conversations` | public async Task<IActionResult> StartConversation([Fro |  |
| SentinelChatController.cs | 72 | POST | `api/sentinel-chat/messages` | public async Task<IActionResult> SendMessage([FromBody] |  |
| SentinelController.cs | 511 | POST | `api/[controller]/enforcement/spendability` | public async Task<IActionResult> SpendabilityEnforcemen |  |
| SentinelController.cs | 548 | POST | `api/[controller]/enforcement/destination-finality` | public async Task<IActionResult> DestinationFinalityEnf |  |
| SentinelForceLocalPostingController.cs | 63 | POST | `api/sentinel/force-local-posting/execute` | public async Task<IActionResult> ExecuteForceLocalPosti |  |
| SentinelForceLocalPostingController.cs | 122 | GET | `api/sentinel/force-local-posting/validate/{certificateId}` | public async Task<IActionResult> ValidatePreChecks( |  |
| SentinelForceLocalPostingController.cs | 166 | GET | `api/sentinel/force-local-posting/audit/{executionId}` | public async Task<IActionResult> GetAuditRecord( |  |
| SentinelForceLocalPostingController.cs | 211 | POST | `api/sentinel/force-local-posting/ack` | public async Task<IActionResult> RegisterAcknowledgment |  |
| SentinelForceLocalPostingController.cs | 277 | POST | `api/sentinel/force-local-posting/internal/force-ack-all` | public async Task<IActionResult> ForceAckAll( | anon |
| SentinelForceLocalPostingController.cs | 385 | POST | `api/sentinel/force-local-posting/internal/execute` | public async Task<IActionResult> ExecuteForceLocalPosti | anon |
| SentinelForceLocalPostingController.cs | 498 | POST | `api/sentinel/force-local-posting/internal/global-release-and-post-all` | public async Task<IActionResult> GlobalReleaseAndPostAl | anon |
| SentinelForceLocalPostingController.cs | 726 | GET | `api/sentinel/force-local-posting/internal/async-result/{executionId}` | public async Task<IActionResult> GetAsyncResult(string  | anon |
| SentinelForceLocalPostingController.cs | 939 | POST | `api/sentinel/force-local-posting/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| SentinelForceLocalPostingController.cs | 966 | POST | `api/sentinel/force-local-posting/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SentinelForceLocalPostingController.cs | 992 | POST | `api/sentinel/force-local-posting/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SentinelForceLocalPostingController.cs | 1004 | POST | `api/sentinel/force-local-posting/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SentinelForceLocalPostingController.cs | 1016 | POST | `api/sentinel/force-local-posting/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| SettlementAuthorityController.cs | 72 | POST | `api/settlement-authority/dpe/process-bank-ack` | public async Task<IActionResult> ProcessBankAck( |  |
| SettlementAuthorityController.cs | 116 | POST | `api/settlement-authority/dpe/process-mt103` | public async Task<IActionResult> ProcessMT103( |  |
| SettlementAuthorityController.cs | 170 | POST | `api/settlement-authority/dpe/process-fedwire` | public async Task<IActionResult> ProcessFedwire( |  |
| SettlementAuthorityController.cs | 224 | POST | `api/settlement-authority/dpe/process-sepa` | public async Task<IActionResult> ProcessSEPA( |  |
| SettlementAuthorityController.cs | 278 | POST | `api/settlement-authority/dpe/process-target2` | public async Task<IActionResult> ProcessTARGET2( |  |
| SettlementAuthorityController.cs | 332 | POST | `api/settlement-authority/dpe/generate-posting-demand/{eventId}` | public async Task<IActionResult> GeneratePostingDemand( |  |
| SettlementAuthorityController.cs | 374 | POST | `api/settlement-authority/dpe/generate-synthetic-mt910/{eventId}` | public async Task<IActionResult> GenerateSyntheticMT910 |  |
| SettlementAuthorityController.cs | 416 | GET | `api/settlement-authority/dpe/pending-postings` | public async Task<IActionResult> GetPendingPostings(Can | anon |
| SettlementAuthorityController.cs | 447 | POST | `api/settlement-authority/blem/map-exposure` | public async Task<IActionResult> MapLedgerExposure( |  |
| SettlementAuthorityController.cs | 503 | POST | `api/settlement-authority/blem/infer-trap-state/{eventId}` | public async Task<IActionResult> InferTrapState( |  |
| SettlementAuthorityController.cs | 545 | GET | `api/settlement-authority/blem/exposure-report/{bankName}` | public async Task<IActionResult> GenerateExposureReport | anon |
| SettlementAuthorityController.cs | 574 | POST | `api/settlement-authority/blem/analyze-contradiction/{eventId}` | public async Task<IActionResult> AnalyzeNarrativeContra |  |
| SettlementAuthorityController.cs | 602 | GET | `api/settlement-authority/blem/active-exposures` | public async Task<IActionResult> GetActiveExposures( | anon |
| SettlementAuthorityController.cs | 637 | POST | `api/settlement-authority/repg/generate-pack` | public async Task<IActionResult> GenerateEvidencePack( |  |
| SettlementAuthorityController.cs | 690 | POST | `api/settlement-authority/repg/generate-for-regulator/{eventId}/{regulator}` | public async Task<IActionResult> GeneratePackForRegulat |  |
| SettlementAuthorityController.cs | 735 | POST | `api/settlement-authority/repg/generate-bulk` | public async Task<IActionResult> GenerateBulkEvidencePa |  |
| SettlementAuthorityController.cs | 772 | GET | `api/settlement-authority/repg/packs` | public async Task<IActionResult> GetEvidencePacks( | anon |
| SettlementAuthorityController.cs | 810 | POST | `api/settlement-authority/escalation/trigger` | public async Task<IActionResult> TriggerEscalation( |  |
| SettlementAuthorityController.cs | 854 | POST | `api/settlement-authority/escalation/process/{eventId}` | public async Task<IActionResult> ProcessEventForEscalat |  |
| SettlementAuthorityController.cs | 896 | POST | `api/settlement-authority/escalation/advance/{escalationId}` | public async Task<IActionResult> AdvanceEscalationTier( |  |
| SettlementAuthorityController.cs | 938 | POST | `api/settlement-authority/escalation/acknowledge-human-gate` | public async Task<IActionResult> AcknowledgeHumanGate( |  |
| SettlementAuthorityController.cs | 982 | GET | `api/settlement-authority/escalation/active` | public async Task<IActionResult> GetActiveEscalations( | anon |
| SettlementAuthorityController.cs | 1012 | GET | `api/settlement-authority/escalation/summary` | public async Task<IActionResult> GetEscalationSummary(C | anon |
| SettlementAuthorityController.cs | 1037 | POST | `api/settlement-authority/escalation/process-pending` | public async Task<IActionResult> ProcessPendingEscalati |  |
| SettlementAuthorityController.cs | 1066 | POST | `api/settlement-authority/usa/generate-assertion` | public async Task<IActionResult> GenerateSettlementAsse |  |
| SettlementAuthorityController.cs | 1110 | POST | `api/settlement-authority/usa/withdrawal-ready/{eventId}` | public async Task<IActionResult> GenerateWithdrawalRead |  |
| SettlementAuthorityController.cs | 1152 | POST | `api/settlement-authority/usa/treasury-booking/{eventId}` | public async Task<IActionResult> GenerateTreasuryBookin |  |
| SettlementAuthorityController.cs | 1194 | POST | `api/settlement-authority/usa/assert-finality/{eventId}` | public async Task<IActionResult> AssertSettlementFinali |  |
| SettlementAuthorityController.cs | 1236 | GET | `api/settlement-authority/usa/assertions` | public async Task<IActionResult> GetAssertions( | anon |
| SettlementAuthorityController.cs | 1264 | GET | `api/settlement-authority/usa/summary` | public async Task<IActionResult> GetAssertionSummary(Ca | anon |
| SettlementAuthorityController.cs | 1294 | POST | `api/settlement-authority/frn/generate-notice` | public async Task<IActionResult> GenerateForceReleaseNo |  |
| SettlementAuthorityController.cs | 1338 | POST | `api/settlement-authority/frn/generate-for-bank/{eventId}/{bankName}` | public async Task<IActionResult> GenerateNoticeForBank( |  |
| SettlementAuthorityController.cs | 1383 | POST | `api/settlement-authority/frn/generate-bulk` | public async Task<IActionResult> GenerateBulkNotices( |  |
| SettlementAuthorityController.cs | 1414 | GET | `api/settlement-authority/frn/notices` | public async Task<IActionResult> GetNotices( | anon |
| SettlementAuthorityController.cs | 1442 | GET | `api/settlement-authority/frn/summary` | public async Task<IActionResult> GetNoticeSummary(Cance | anon |
| SettlementAuthorityController.cs | 1472 | POST | `api/settlement-authority/ras/submit` | public async Task<IActionResult> SubmitToRegulator( |  |
| SettlementAuthorityController.cs | 1521 | POST | `api/settlement-authority/ras/process-auto/{eventId}` | public async Task<IActionResult> ProcessAutoSubmission( |  |
| SettlementAuthorityController.cs | 1563 | POST | `api/settlement-authority/ras/approve` | public async Task<IActionResult> ApproveManualSubmissio |  |
| SettlementAuthorityController.cs | 1608 | GET | `api/settlement-authority/ras/pending` | public async Task<IActionResult> GetPendingSubmissions( | anon |
| SettlementAuthorityController.cs | 1634 | GET | `api/settlement-authority/ras/submitted` | public async Task<IActionResult> GetSubmittedCases( | anon |
| SettlementAuthorityController.cs | 1664 | GET | `api/settlement-authority/ras/policy-summary` | public async Task<IActionResult> GetSubmissionPolicySum | anon |
| SettlementAuthorityController.cs | 1689 | POST | `api/settlement-authority/ras/process-queue` | public async Task<IActionResult> ProcessAutoSubmissionQ |  |
| SettlementAuthorityController.cs | 1718 | GET | `api/settlement-authority/dashboard` | public async Task<IActionResult> GetDashboard(Cancellat | anon |
| SettlementAuthorityController.cs | 1743 | GET | `api/settlement-authority/dashboard/heatmap` | public async Task<IActionResult> GetSettlementHeatmap(C | anon |
| SettlementAuthorityController.cs | 1768 | GET | `api/settlement-authority/dashboard/ack-gaps` | public async Task<IActionResult> GetAckPostingGaps(Canc | anon |
| SettlementAuthorityController.cs | 1793 | GET | `api/settlement-authority/dashboard/escalations` | public async Task<IActionResult> GetActiveEscalationsVi | anon |
| SettlementAuthorityController.cs | 1818 | GET | `api/settlement-authority/dashboard/evidence-packs` | public async Task<IActionResult> GetEvidencePackRegistr | anon |
| SettlementAuthorityController.cs | 1843 | GET | `api/settlement-authority/dashboard/exposure-map` | public async Task<IActionResult> GetLedgerExposureMap(C | anon |
| SettlementAuthorityController.cs | 1868 | GET | `api/settlement-authority/dashboard/withdrawal-status` | public async Task<IActionResult> GetWithdrawalChoreogra | anon |
| SettlementAuthorityController.cs | 1894 | POST | `api/settlement-authority/dashboard/control` | public async Task<IActionResult> ExecuteControlAction( |  |
| SettlementAuthorityController.cs | 1942 | POST | `api/settlement-authority/wce/create-plan` | public async Task<IActionResult> CreateWithdrawalPlan( |  |
| SettlementAuthorityController.cs | 1986 | POST | `api/settlement-authority/wce/execute/{planId}` | public async Task<IActionResult> ExecuteWithdrawalPlan( |  |
| SettlementAuthorityController.cs | 2028 | POST | `api/settlement-authority/wce/execute-step/{stepId}` | public async Task<IActionResult> ExecuteWithdrawalStep( |  |
| SettlementAuthorityController.cs | 2070 | POST | `api/settlement-authority/wce/adapt/{planId}` | public async Task<IActionResult> AdaptToBlock( |  |
| SettlementAuthorityController.cs | 2115 | GET | `api/settlement-authority/wce/plans` | public async Task<IActionResult> GetWithdrawalPlans( | anon |
| SettlementAuthorityController.cs | 2143 | GET | `api/settlement-authority/wce/playbook/{planId}` | public async Task<IActionResult> GeneratePlaybook( | anon |
| SettlementAuthorityController.cs | 2172 | GET | `api/settlement-authority/wce/summary` | public async Task<IActionResult> GetChoreographySummary | anon |
| SettlementAuthorityController.cs | 2205 | POST | `api/settlement-authority/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| SettlementAuthorityController.cs | 2232 | POST | `api/settlement-authority/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SettlementAuthorityController.cs | 2258 | POST | `api/settlement-authority/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SettlementAuthorityController.cs | 2270 | POST | `api/settlement-authority/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SettlementAuthorityController.cs | 2282 | POST | `api/settlement-authority/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| SettlementCallbacksController.cs | 72 | POST | `api/settlement/callback/logicapps` | public async Task<IActionResult> LogicAppsCallback([Fro |  |
| SettlementCallbacksController.cs | 152 | POST | `api/settlement/callback/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| SettlementCallbacksController.cs | 179 | POST | `api/settlement/callback/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SettlementCallbacksController.cs | 205 | POST | `api/settlement/callback/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SettlementCallbacksController.cs | 217 | POST | `api/settlement/callback/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SettlementCallbacksController.cs | 229 | POST | `api/settlement/callback/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| SettlementConfigController.cs | 34 | POST | `api/settlement/config/configure` | public async Task<IActionResult> ConfigureSettlement([F |  |
| SettlementConfigController.cs | 67 | GET | `api/settlement/config/{configId}` | public async Task<IActionResult> GetConfiguration(strin |  |
| SettlementConfigController.cs | 83 | GET | `api/settlement/config/tenant/{tenantId}` | public async Task<IActionResult> ListConfigurations(str |  |
| SettlementConfigController.cs | 99 | PUT | `api/settlement/config/{configId}` | public async Task<IActionResult> UpdateConfiguration(st |  |
| SettlementConfigController.cs | 129 | POST | `api/settlement/config//api/settlement/routing/deploy` | public IActionResult DeployRoutingTable([FromBody] Rout |  |
| SettlementController.cs | 71 | POST | `api/settlement/complete` | public async Task<IActionResult> Complete([FromBody] Se |  |
| SettlementController.cs | 85 | GET | `v1/settlement/pending_for_post` | public async Task<IActionResult> GetPendingForPost([Fro |  |
| SettlementController.cs | 216 | POST | `api/ledger/reconcile` | public async Task<IActionResult> ReconcileLedger([FromB |  |
| SettlementController.cs | 269 | POST | `api/vault/rebind` | public async Task<IActionResult> RebindVault([FromBody] |  |
| SettlementController.cs | 317 | POST | `api/settlement/initiate` | public async Task<IActionResult> InitiateSettlement([Fr |  |
| SettlementController.cs | 415 | POST | `api/v1/settlement/create` | public async Task<IActionResult> CreateSettlementV1([Fr |  |
| SettlementController.cs | 440 | POST | `api/settlement/create` | public async Task<IActionResult> CreateSettlement([From |  |
| SettlementController.cs | 497 | POST | `api/treasury/booking/post-query` | public async Task<IActionResult> TriggerTreasuryBooking |  |
| SettlementController.cs | 566 | POST | `api/treasury/booking/post-query/batch` | public async Task<IActionResult> TriggerBatchTreasuryBo |  |
| SettlementController.cs | 627 | GET | `api/treasury/booking/released-to-beneficiary` | public async Task<IActionResult> GetReleasedToBeneficia |  |
| SettlementController.cs | 708 | POST | `payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| SettlementMxUllOmniFinalController.cs | 116 | POST | `api/v1/settlement/execute` | public async Task<IActionResult> SettlementExecute([Fro |  |
| SettlementMxUllOmniFinalController.cs | 250 | POST | `api/v1/settlement/{settlementId}/cancel` | public async Task<IActionResult> CancelSettlement( |  |
| SettlementMxUllOmniFinalController.cs | 380 | POST | `api/v1/mx/pacs008/generate` | public async Task<IActionResult> GeneratePacs008([FromB |  |
| SettlementMxUllOmniFinalController.cs | 870 | POST | `api/v1/omnifinal/cross-integrate` | public Task<IActionResult> OmniFinalCrossIntegrate([Fro | anon |
| SettlementReportingController.cs | 47 | GET | `api/settlement/totals` | public Task<IActionResult> Totals([FromQuery] string? w |  |
| SettlementReportingController.cs | 48 | GET | `api/v1/settlement/totals` | public Task<IActionResult> Totals([FromQuery] string? w |  |
| SettlementReportingController.cs | 53 | GET | `api/settlement/pending` | public Task<IActionResult> Pending([FromQuery] string?  |  |
| SettlementReportingController.cs | 54 | GET | `api/v1/settlement/pending` | public Task<IActionResult> Pending([FromQuery] string?  |  |
| SettlementReportingController.cs | 59 | GET | `api/settlement/exceptions` | public Task<IActionResult> Exceptions([FromQuery] strin |  |
| SettlementReportingController.cs | 60 | GET | `api/v1/settlement/exceptions` | public Task<IActionResult> Exceptions([FromQuery] strin |  |
| SettlementReportingController.cs | 65 | GET | `api/settlement/reconciliation` | public Task<IActionResult> Reconciliation([FromQuery] s |  |
| SettlementReportingController.cs | 66 | GET | `api/v1/settlement/reconciliation` | public Task<IActionResult> Reconciliation([FromQuery] s |  |
| SettlementReportingController.cs | 71 | GET | `api/settlement/sla` | public Task<IActionResult> Sla([FromQuery] string? wind |  |
| SettlementReportingController.cs | 73 | GET | `api/v1/settlement/sla` | public Task<IActionResult> Sla([FromQuery] string? wind |  |
| SovereignBankBridgeOmegaUltraController.cs | 28 | POST | `api/v1/sovereign/bankbridge/omega-ultra/ecosystem` | public async Task<IActionResult> OrchestrateEcosystem( |  |
| SovereignBankBridgeOmegaUltraController.cs | 53 | POST | `api/v1/sovereign/bankbridge/omega-ultra/omnifinal/{phase}` | public async Task<IActionResult> OmniFinalPhase(string  | anon |
| SovereignGatewayControllers.cs | 319 | GET | `api/v1/fabric/query` | public IActionResult Query([FromQuery] string? uetr, [F |  |
| SovereignGlobalStackOperations.cs | 122 | POST | `bic-routing/global` | public async Task<IActionResult> BicRoutingGlobal([From |  |
| SovereignGlobalStackOperations.cs | 175 | POST | `attestations/global` | public async Task<IActionResult> AttestationsGlobal([Fr |  |
| SovereignGlobalStackOperations.cs | 235 | POST | `reconcile/global` | public async Task<IActionResult> ReconcileGlobal([FromB |  |
| SovereignGlobalStackOperations.cs | 638 | POST | `bank-registration/register` | public IActionResult SovereignBankRegistrationRegister( |  |
| SovereignGlobalStackOperations.cs | 667 | POST | `bank-registration/pair` | public IActionResult SovereignBankRegistrationPair([Fro |  |
| SovereignIntegrationCertificateController.cs | 48 | GET | `api/v1/sovereign/integration/{swift}/certificate` | public async Task<IActionResult> GetCertificate(string  |  |
| SovereignIntegrationCertificateController.cs | 71 | POST | `api/v1/sovereign/integration/{swift}/certificate/issue` | public async Task<IActionResult> IssueCertificate( |  |
| SovereignOmniFinalController.cs | 31 | POST | `api/transfer/nostro-reconcile` | public Task<IActionResult> NostroReconcile([FromBody] D |  |
| SovereignStackV1Controller.cs | 122 | POST | `anchor` | public async Task<IActionResult> KoreChainBroadcast([Fr | anon |
| SovereignStackV1Controller.cs | 272 | POST | `api/v1/lloyds/internal-book-transfer/journal-entry` | public async Task<IActionResult> LloydsJournalEntry([Fr |  |
| SovereignStackV1Controller.cs | 336 | POST | `api/v1/lloyds/internal-book-transfer/confirmation` | public async Task<IActionResult> LloydsConfirmation([Fr |  |
| SovereignStackV1Controller.cs | 380 | POST | `api/v1/swift/release/initiate` | public async Task<IActionResult> SwiftReleaseInitiate([ |  |
| SovereignStackV1Controller.cs | 414 | POST | `api/v1/settlement/confirm` | public async Task<IActionResult> SettlementConfirm([Fro |  |
| SovereignStackV1Controller.cs | 448 | POST | `api/v1/credit/confirm` | public async Task<IActionResult> CreditConfirm([FromBod |  |
| SovereignStackV1Controller.cs | 543 | POST | `api/v1/trace/deep-ledger` | public Task<IActionResult> TraceDeepLedger([FromBody] J |  |
| SovereigntyFleetGenesisController.cs | 219 | POST | `api/v1/node/authority` | public Task<IActionResult> NodeAuthorityEnforce([FromBo |  |
| SovereigntyFleetGenesisController.cs | 220 | POST | `api/v1/node/authority/enforce` | public Task<IActionResult> NodeAuthorityEnforce([FromBo |  |
| SovereigntyFleetGenesisController.cs | 429 | POST | `api/v1/uetr/repair` | public Task<IActionResult> UetrRepair([FromBody] UetrRe |  |
| SovereigntyFleetGenesisController.cs | 461 | POST | `api/v1/rails/sync` | public Task<IActionResult> RailsSync([FromBody] RailsSy |  |
| SovereigntyFleetGenesisController.cs | 494 | POST | `api/v1/vault/sync` | public Task<IActionResult> VaultSync([FromBody] VaultSy |  |
| SovereigntyFleetGenesisController.cs | 526 | POST | `api/v1/koreisonsupapak/activate` | public Task<IActionResult> KoreISONSupaPakActivate([Fro | anon |
| SpectraCoinController.cs | 94 | POST | `api/v1/exchange/spectracoin/withdraw` | public async Task<IActionResult> Withdraw([FromBody] Sp |  |
| StablecoinApiController.cs | 93 | POST | `api/stablecoin/transfer` | public async Task<IActionResult> Transfer([FromBody] St |  |
| StandardBankH2HController.cs | 28 | GET | `api/v1/standardbank/h2h/integration` | public IActionResult GetIntegrationPack() => Ok(new | anon |
| StandardBankH2HController.cs | 69 | POST | `api/v1/standardbank/h2h/credentials` | public async Task<IActionResult> StoreCredentials( |  |
| StandardBankH2HController.cs | 101 | POST | `api/v1/standardbank/h2h/omega-ultra/ecosystem` | public async Task<IActionResult> OrchestrateEcosystem( |  |
| StandardBankIso20022Controller.cs | 36 | POST | `api/v1/standardbank/iso20022/initiate` | public async Task<IActionResult> Initiate([FromBody] St |  |
| StandardBankIso20022Controller.cs | 47 | POST | `api/v1/standardbank/iso20022/4one7/dispatch` | public async Task<IActionResult> DispatchFourOne7([From |  |
| StandardBankIso20022Controller.cs | 69 | POST | `api/v1/standardbank/iso20022/h2h/liquidity-batch` | public async Task<IActionResult> DispatchLiquidityBatch |  |
| StandardBankIso20022Controller.cs | 93 | GET | `api/v1/standardbank/iso20022/acks/{uetr}` | public async Task<IActionResult> GetAcks(string uetr, C |  |
| StandardBankIso20022Controller.cs | 111 | GET | `api/v1/standardbank/iso20022/acks/by-koreid/{koreId}` | public async Task<IActionResult> GetAcksByKoreId(string | anon |
| StandardBankIso20022Controller.cs | 122 | POST | `api/v1/standardbank/iso20022/inbound/pain002` | public async Task<IActionResult> InboundPain002( | anon |
| StandardBankIso20022Controller.cs | 143 | POST | `api/v1/standardbank/iso20022/inbound/pacs002` | public async Task<IActionResult> InboundPacs002( | anon |
| StandardBankRailsController.cs | 21 | GET | `api/v1/standardbank/rails` | public async Task<IActionResult> GetRails(CancellationT |  |
| StandardBankRailsController.cs | 37 | POST | `api/v1/standardbank/rails/{rail}/arm` | public async Task<IActionResult> Arm(string rail, [From |  |
| StandardBankRailsController.cs | 51 | POST | `api/v1/standardbank/rails/{rail}/disarm` | public async Task<IActionResult> Disarm(string rail, [F |  |
| StripeWebhookController.cs | 52 | POST | `api/v1/webhooks/stripe-payment-webhook` | public async Task<IActionResult> HandleStripeWebhook() |  |
| StripeWebhookController.cs | 198 | POST | `api/v1/webhooks/benjii-ledger` | public async Task<IActionResult> HandleBenjiiLedgerWebh |  |
| StripeWebhookController.cs | 234 | POST | `api/v1/webhooks/benjii-bank` | public async Task<IActionResult> HandleBenjiiBankWebhoo |  |
| StripeWebhookController.cs | 343 | POST | `api/v1/webhooks/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| SwiftComplianceController.cs | 41 | POST | `api/v1/swift/compliance/validate` | public async Task<IActionResult> ValidateCompliance([Fr |  |
| SwiftComplianceController.cs | 70 | GET | `api/v1/swift/compliance/csp-attestation/{institutionId}` | public async Task<IActionResult> GetCspAttestation(stri |  |
| SwiftComplianceController.cs | 99 | GET | `api/v1/swift/compliance/api-compliance/{apiVersion}` | public async Task<IActionResult> GetApiCompliance(strin |  |
| SwiftComplianceController.cs | 128 | GET | `api/v1/swift/compliance/gpi-compliance/{transactionId}` | public async Task<IActionResult> GetGpiCompliance(strin |  |
| SwiftComplianceController.cs | 261 | POST | `api/v1/swift/compliance/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| SwiftComplianceController.cs | 288 | POST | `api/v1/swift/compliance/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SwiftComplianceController.cs | 314 | POST | `api/v1/swift/compliance/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SwiftComplianceController.cs | 326 | POST | `api/v1/swift/compliance/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SwiftComplianceController.cs | 338 | POST | `api/v1/swift/compliance/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| SwiftController.cs | 136 | POST | `api/v1/swift/mt199` | public async Task<IActionResult> ProcessMT199([FromBody | anon |
| SwiftController.cs | 163 | POST | `api/v1/swift/mt199-nudge` | public async Task<IActionResult> ProcessMT199Nudge([Fro | anon |
| SwiftController.cs | 199 | POST | `api/v1/swift/internal/mt199` | public async Task<IActionResult> ProcessMT199Internal([ | anon |
| SwiftController.cs | 236 | POST | `api/v1/swift/iso20022/payment` | public async Task<IActionResult> ProcessISO20022Payment | authz:(Policy = "TransfersWrite")] |
| SwiftController.cs | 268 | GET | `api/v1/swift/iso20022/track/{uetr}` | public async Task<IActionResult> TrackPayment(string ue | authz:(Policy = "TransfersRead")] |
| SwiftController.cs | 300 | GET | `api/v1/swift/error-map/{errorCode}` | public IActionResult GetErrorMapping(string errorCode) | anon |
| SwiftController.cs | 329 | GET | `api/v1/swift/error-map` | public IActionResult GetAllErrorMappings() | anon |
| SwiftController.cs | 353 | POST | `api/v1/swift/iso20022/generate/pain001` | public async Task<IActionResult> GeneratePain001([FromB | authz:(Policy = "TransfersWrite")] |
| SwiftController.cs | 377 | POST | `api/v1/swift/iso20022/generate/pacs008` | public async Task<IActionResult> GeneratePacs008([FromB | anon |
| SwiftController.cs | 401 | POST | `api/v1/swift/regenerate-messages` | public async Task<IActionResult> RegenerateMessages([Fr |  |
| SwiftController.cs | 465 | POST | `api/v1/swift/transmit` | public async Task<IActionResult> TransmitMessages([From |  |
| SwiftController.cs | 509 | POST | `api/v1/swift/live-dispatch` | public async Task<IActionResult> LiveDispatch([FromBody |  |
| SwiftController.cs | 742 | POST | `api/v1/swift/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| SwiftController.cs | 754 | POST | `api/v1/swift/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| SwiftController.cs | 781 | POST | `api/v1/swift/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SwiftController.cs | 807 | POST | `api/v1/swift/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SwiftController.cs | 819 | POST | `api/v1/swift/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SwiftController.cs | 831 | POST | `api/v1/swift/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| SwiftDocumentationController.cs | 46 | POST | `api/swift/v1/messages/{uetr}/mt103-confirmation` | public async Task<IActionResult> GetMt103Confirmation(s | anon |
| SwiftDocumentationController.cs | 167 | POST | `api/swift/v1/messages/{uetr}/mt910` | public async Task<IActionResult> GetMt910CreditNotifica | anon |
| SwiftGpiTrackerController.cs | 33 | GET | `api/v1/swift/trackers` | public async Task<IActionResult> ListTrackers(Cancellat |  |
| SwiftGpiTrackerController.cs | 56 | GET | `api/v1/swift/trackers/{uetr}` | public async Task<IActionResult> GetTracker(string uetr |  |
| SwiftPacsRealtimeController.cs | 83 | POST | `api/v1/swift-pacs/mt103/generate` | public IActionResult GenerateMt103([FromBody] object re |  |
| SwiftPacsRealtimeController.cs | 121 | POST | `api/v1/swift-pacs/pacs008/generate` | public IActionResult GeneratePacs008([FromBody] object  |  |
| SwiftPacsRealtimeController.cs | 157 | POST | `api/v1/swift-pacs/pacs002/generate` | public IActionResult GeneratePacs002([FromBody] object  |  |
| SwiftPacsRealtimeController.cs | 193 | POST | `api/v1/swift-pacs/mt910/generate` | public IActionResult GenerateMt910([FromBody] object re |  |
| SwiftPacsRealtimeController.cs | 229 | POST | `api/v1/swift-pacs/mt199/generate` | public IActionResult GenerateMt199([FromBody] object re |  |
| SwiftPacsRealtimeController.cs | 265 | POST | `api/v1/swift-pacs/block3-uetr-patch` | public IActionResult Block3UetrPatch([FromBody] object  |  |
| SwiftPacsRealtimeController.cs | 303 | POST | `api/v1/swift-pacs/webhook` | public IActionResult PacsWebhook([FromBody] object requ |  |
| SwiftPacsRealtimeController.cs | 335 | POST | `api/v1/swift-pacs/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| SwiftPacsRealtimeController.cs | 389 | POST | `api/v1/swift-pacs/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| SwiftPacsRealtimeController.cs | 441 | POST | `api/v1/swift-pacs/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| SwiftPacsRealtimeController.cs | 464 | POST | `api/v1/swift-pacs/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| SwiftPacsRealtimeController.cs | 545 | POST | `api/v1/swift-pacs/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TeamsApprovalBridgeController.cs | 48 | POST | `api/teams/approval-bridge/invoke` | public async Task<IActionResult> InvokeAsync([FromBody] |  |
| TokenController.cs | 117 | POST | `api/[controller]/{tokenId}/transfer` | public async Task<IActionResult> TransferTokens(string  |  |
| TransactionDisplayController.cs | 63 | GET | `api/[controller]/{transactionId}/swift-view` | public async Task<ActionResult<SwiftCompatibleTransacti | anon |
| TransactionDisplayController.cs | 110 | POST | `api/[controller]/{transactionId}/apply-swift-transparency` | public async Task<ActionResult<TransactionDisplayRespon | anon |
| TransactionDisplayController.cs | 160 | POST | `api/[controller]/batch-apply-swift-transparency` | public async Task<ActionResult<object>> BatchApplySwift | anon |
| TransactionDisplayController.cs | 249 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| TransactionLookupController.cs | 42 | GET | `api/v1/transactions/by-uetr/{uetr}` | public async Task<IActionResult> GetByUetr(string uetr, |  |
| TransactionProcessorController.cs | 125 | GET | `api/[controller]/settlement-report/{processingId}` | public async Task<IActionResult> GetSettlementReport([F | authz:(Policy = "TransfersRead")] |
| TransactionProcessorController.cs | 231 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| TranscendentUniversalController.cs | 103 | GET | `api/transcendent/treasury/sovereigns` | public ActionResult<IEnumerable<SovereignTreasury>> Get |  |
| TranscendentUniversalController.cs | 112 | GET | `api/transcendent/treasury/sovereigns/{id}` | public ActionResult<SovereignTreasury> GetSovereignTrea |  |
| TranscendentUniversalController.cs | 126 | GET | `api/transcendent/treasury/sovereigns/country/{country}` | public ActionResult<IEnumerable<SovereignTreasury>> Get |  |
| TranscendentUniversalController.cs | 137 | GET | `api/transcendent/treasury/sovereigns/currency/{currency}` | public ActionResult<IEnumerable<SovereignTreasury>> Get |  |
| TranscendentUniversalController.cs | 148 | POST | `api/transcendent/treasury/integrate` | public async Task<ActionResult<SovereignTreasuryResult> |  |
| TranscendentUniversalController.cs | 213 | GET | `api/transcendent/bridges/protocols` | public ActionResult<IEnumerable<UniversalBridgeProtocol |  |
| TranscendentUniversalController.cs | 222 | GET | `api/transcendent/bridges/protocols/{id}` | public ActionResult<UniversalBridgeProtocol> GetUnivers |  |
| TranscendentUniversalController.cs | 236 | GET | `api/transcendent/bridges/protocols/type/{type}` | public ActionResult<IEnumerable<UniversalBridgeProtocol |  |
| TranscendentUniversalController.cs | 247 | POST | `api/transcendent/bridges/orchestrate` | public async Task<ActionResult<UniversalBridgeResult>>  |  |
| TransferController.cs | 60 | POST | `api/[controller]/vault-to-vault` | public async Task<IActionResult> VaultToVaultTransfer([ |  |
| TransferController.cs | 92 | POST | `api/[controller]/wire` | public IActionResult WireTransfer([FromBody] WireTransf |  |
| TransferController.cs | 112 | POST | `api/[controller]/vault-to-account` | public IActionResult VaultToAccountTransfer([FromBody]  |  |
| TransferController.cs | 183 | POST | `api/[controller]/crypto-transfer` | public async Task<IActionResult> ProcessCryptoTransfer( |  |
| TransferController.cs | 222 | POST | `api/[controller]/crypto-transfer-legacy` | public async Task<IActionResult> LegacyCryptoTransfer([ |  |
| TransferController.cs | 286 | POST | `api/[controller]/liquidity-bridge-crypto-transfer` | public async Task<IActionResult> LiquidityBridgeCryptoT |  |
| TransferController.cs | 422 | POST | `api/[controller]/fund-treasury-from-vault` | public async Task<IActionResult> FundTreasuryFromVault( |  |
| TransferController.cs | 511 | GET | `api/[controller]/nostro/{transferId}/mt103-pdf` | public async Task<IActionResult> DownloadMt103Pdf([From | authz:(Policy = "PdfView")] |
| TransferController.cs | 543 | POST | `api/[controller]/nostro/{transferId}/mt103-pdf` | public async Task<IActionResult> RegenerateMt103Pdf([Fr | authz:(Policy = "TransfersWrite")] |
| TransferController.cs | 610 | POST | `api/[controller]/wise-euro-account` | public async Task<IActionResult> WiseEuroAccountTransfe |  |
| TransferController.cs | 646 | POST | `api/[controller]/wise-gbp` | public async Task<IActionResult> WiseGbpTransfer([FromB |  |
| TransferController.cs | 704 | POST | `api/[controller]/create-callable-bond-with-absa-drawdown` | public async Task<IActionResult> CreateCallableBondWith |  |
| TransferController.cs | 842 | POST | `api/[controller]/create-sovereign-surety-bond-star-fresh-exports` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 1014 | POST | `api/[controller]/nostro-transfer` | public async Task<IActionResult> ProcessNostroTransfer( |  |
| TransferController.cs | 1092 | POST | `api/[controller]/create-sovereign-surety-bond-awan-property` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 1248 | POST | `api/[controller]/create-sovereign-surety-bond-muzisat` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 1400 | POST | `api/[controller]/create-sovereign-surety-bond-tocapitec` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 1555 | POST | `api/[controller]/create-sovereign-surety-bond-dixon-bloemendal` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 1738 | POST | `api/[controller]/test-vault-transfer` | public async Task<IActionResult> TestVaultTransfer([Fro |  |
| TransferController.cs | 1783 | POST | `api/[controller]/reinitialize-absa-vault` | public async Task<IActionResult> ReinitializeAbsaVault( |  |
| TransferController.cs | 1848 | POST | `api/[controller]/test-hamilton-reserve` | public async Task<IActionResult> TestHamiltonReserveTra |  |
| TransferController.cs | 1917 | POST | `api/[controller]/initiate-with-approval` | public async Task<IActionResult> InitiateTransferWithAp |  |
| TransferController.cs | 1960 | POST | `api/[controller]/domestic-eft` | public IActionResult DomesticEftTransfer([FromBody] Dom |  |
| TransferController.cs | 1980 | POST | `api/[controller]/vault-to-bank` | public async Task<IActionResult> VaultToBankTransfer([F |  |
| TransferController.cs | 2020 | POST | `api/[controller]/hamilton-reserve` | public async Task<IActionResult> HamiltonReserveTransfe |  |
| TransferController.cs | 2074 | POST | `api/[controller]/absa-settlement` | public async Task<IActionResult> ABSASettlement([FromBo |  |
| TransferController.cs | 2120 | POST | `api/[controller]/capitec-transfer` | public async Task<IActionResult> CapitecTransfer([FromB |  |
| TransferController.cs | 2172 | POST | `api/[controller]/test-capitec-transfer` | public async Task<IActionResult> TestCapitecTransfer([F |  |
| TransferController.cs | 2227 | POST | `api/[controller]/bitcoin-transfer` | public async Task<IActionResult> BitcoinTransfer([FromB |  |
| TransferController.cs | 2266 | GET | `api/[controller]/bank-accounts/{vaultId}` | public async Task<IActionResult> GetPairedBankAccounts( |  |
| TransferController.cs | 2288 | POST | `api/[controller]/pair-bank-account` | public async Task<IActionResult> PairBankAccount([FromB |  |
| TransferController.cs | 2321 | POST | `api/[controller]/hsbc-vault-dissolution` | public async Task<IActionResult> HSBCVaultDissolution([ |  |
| TransferController.cs | 2362 | POST | `api/[controller]/sasfin-treasury-dissolution` | public async Task<IActionResult> SasfinTreasuryDissolut |  |
| TransferController.cs | 2411 | POST | `api/[controller]/straight-bank-transfer` | public async Task<IActionResult> StraightBankTransfer([ |  |
| TransferController.cs | 2473 | POST | `api/[controller]/absa-from-vault` | public async Task<IActionResult> AbsaFromVaultTransfer( |  |
| TransferController.cs | 2511 | POST | `api/[controller]/nedbank-from-vault` | public async Task<IActionResult> NedbankFromVaultTransf |  |
| TransferController.cs | 2549 | POST | `api/[controller]/tymebank-from-vault` | public async Task<IActionResult> TymebankFromVaultTrans |  |
| TransferController.cs | 2587 | POST | `api/[controller]/africanbank-from-vault` | public async Task<IActionResult> AfricanBankFromVaultTr |  |
| TransferController.cs | 2625 | POST | `api/[controller]/ithala-from-vault` | public async Task<IActionResult> IthalaFromVaultTransfe |  |
| TransferController.cs | 2663 | POST | `api/[controller]/fnb-from-vault` | public async Task<IActionResult> FnbFromVaultTransfer([ |  |
| TransferController.cs | 2701 | POST | `api/[controller]/capitec-from-vault` | public async Task<IActionResult> CapitecFromVaultTransf |  |
| TransferController.cs | 2739 | POST | `api/[controller]/stanlib-from-vault` | public async Task<IActionResult> StanlibFromVaultTransf |  |
| TransferController.cs | 2816 | POST | `api/[controller]/standard-bank-wilko-accounting` | public async Task<IActionResult> ProcessWilkoAccounting |  |
| TransferController.cs | 2906 | POST | `api/[controller]/create-sovereign-surety-bond-infinite-power-solutions` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3031 | POST | `api/[controller]/create-sovereign-surety-bond-cis-chase-2b-usd` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3123 | POST | `api/[controller]/create-promissory-bond-cis-chase-1b-usd` | public async Task<IActionResult> CreatePromissoryBondCi |  |
| TransferController.cs | 3220 | POST | `api/[controller]/create-sovereign-surety-bond-bet-el-billionaires` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3345 | POST | `api/[controller]/create-sovereign-surety-bond-advocate-basson` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3470 | POST | `api/[controller]/create-sovereign-surety-bond-b-riley` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3595 | POST | `api/[controller]/create-sovereign-surety-bond-b-maiden` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3720 | POST | `api/[controller]/create-sovereign-surety-bond-luke-lee` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3845 | POST | `api/[controller]/create-sovereign-surety-bond-general-benjii` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 3970 | POST | `api/[controller]/create-sovereign-surety-bond-denzil-thomas` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4096 | POST | `api/[controller]/create-sovereign-surety-bond-latham-dixon` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4221 | POST | `api/[controller]/create-sovereign-surety-bond-brian-esposito` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4348 | POST | `api/[controller]/create-sovereign-surety-bond-s-moyo` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4461 | POST | `api/[controller]/create-sovereign-surety-bond-jesse-brookes` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4612 | POST | `api/[controller]/create-sovereign-surety-bond-manny-potes` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4744 | POST | `api/[controller]/create-sovereign-surety-bond-mensah` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4864 | POST | `api/[controller]/create-sovereign-surety-bond-media-law-group` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 4996 | POST | `api/[controller]/create-sovereign-surety-bond-ambient-morrison-connect` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 5117 | POST | `api/[controller]/create-10m-callable-bond` | public async Task<IActionResult> Create10MCallableBond( |  |
| TransferController.cs | 5244 | POST | `api/[controller]/create-sovereign-surety-bond-mfundo-nela` | public async Task<IActionResult> CreateSovereignSuretyB |  |
| TransferController.cs | 5377 | POST | `api/[controller]/call-sovereign-surety-bond` | public async Task<IActionResult> CallSovereignSuretyBon |  |
| TransferExecutionController.cs | 72 | POST | `api/v1/transfers/execute` | public async Task<IActionResult> ExecuteTransfer([FromB |  |
| TransferExecutionController.cs | 211 | POST | `api/v1/transfers/~/api/settlement/postToCustomerAndGL` | public Task<IActionResult> PostToCustomerAndGL([FromBod |  |
| TransferExecutionController.cs | 215 | POST | `api/v1/transfers/post` | public Task<IActionResult> PostTransfer([FromBody] Json |  |
| TransferExecutionController.cs | 308 | POST | `api/v1/transfers/credit` | public async Task<IActionResult> CreditTransfer([FromBo |  |
| TransferExecutionController.cs | 352 | GET | `api/v1/transfers/track` | public async Task<IActionResult> TrackTransfer([FromQue | anon |
| TreasuryBookingController.cs | 42 | POST | `api/treasury/booking-post-query` | public async Task<IActionResult> ExecuteBookingPostQuer |  |
| TreasuryBookingController.cs | 133 | POST | `api/treasury/vault-to-account-transfer` | public async Task<IActionResult> ExecuteVaultToAccountT |  |
| TreasuryBookingController.cs | 188 | GET | `api/treasury/booking/{bookingId}` | public IActionResult GetBookingStatus(string bookingId) |  |
| TreasuryBookingController.cs | 228 | POST | `api/treasury/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryBookingController.cs | 255 | POST | `api/treasury/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryBookingController.cs | 281 | POST | `api/treasury/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryBookingController.cs | 293 | POST | `api/treasury/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryBookingController.cs | 305 | POST | `api/treasury/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| TreasuryBypassController.cs | 22 | POST | `api/treasury/bypass/activate` | public async Task<IActionResult> Activate([FromBody] By | anon |
| TreasuryBypassController.cs | 30 | POST | `api/treasury/bypass/execute` | public async Task<IActionResult> Execute([FromBody] Tre | anon |
| TreasuryBypassController.cs | 38 | POST | `api/treasury/bypass/deactivate` | public async Task<IActionResult> Deactivate([FromBody]  | anon |
| TreasuryBypassController.cs | 46 | GET | `api/treasury/bypass/active` | public async Task<IActionResult> GetActive(Cancellation | anon |
| TreasuryBypassController.cs | 61 | GET | `api/treasury/bypass/eligible/{koreId}` | public async Task<IActionResult> CheckEligibility(strin | anon |
| TreasuryBypassController.cs | 68 | POST | `api/treasury/bypass/reconcile` | public async Task<IActionResult> Reconcile([FromBody] B | anon |
| TreasuryCryptoController.cs | 45 | POST | `api/v1/treasury/crypto/usd/intent` | public async Task<IActionResult> CreatePaymentIntent( |  |
| TreasuryCryptoController.cs | 152 | POST | `api/v1/treasury/crypto/{correlationId}/approve` | public async Task<IActionResult> ApprovePaymentIntent( |  |
| TreasuryCryptoController.cs | 246 | POST | `api/v1/treasury/crypto/{correlationId}/execute` | public async Task<IActionResult> ExecutePaymentIntent( |  |
| TreasuryCryptoController.cs | 329 | GET | `api/v1/treasury/crypto/{correlationId}` | public async Task<IActionResult> GetPaymentIntentStatus |  |
| TreasuryCryptoController.cs | 393 | GET | `api/v1/treasury/crypto/{correlationId}/audit` | public async Task<IActionResult> GetAuditPack( |  |
| TreasuryCryptoController.cs | 517 | POST | `api/v1/treasury/crypto/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryCryptoController.cs | 544 | POST | `api/v1/treasury/crypto/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryCryptoController.cs | 570 | POST | `api/v1/treasury/crypto/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryCryptoController.cs | 582 | POST | `api/v1/treasury/crypto/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryCryptoController.cs | 594 | POST | `api/v1/treasury/crypto/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| TreasuryCryptoPurchaseController.cs | 49 | POST | `treasury/crypto/usd/intent` | public async Task<IActionResult> CreateIntent( |  |
| TreasuryCryptoPurchaseController.cs | 101 | POST | `treasury/crypto/{correlationId}/approve` | public async Task<IActionResult> ApproveIntent( |  |
| TreasuryCryptoPurchaseController.cs | 207 | POST | `treasury/crypto/{correlationId}/execute` | public async Task<IActionResult> ExecuteIntent( |  |
| TreasuryCryptoPurchaseController.cs | 273 | GET | `treasury/crypto/{correlationId}` | public async Task<IActionResult> GetIntentStatus( |  |
| TreasuryCryptoPurchaseController.cs | 328 | POST | `treasury/crypto/internal/auto-execute` | public Task<IActionResult> InternalAutoExecute( |  |
| TreasuryCryptoPurchaseController.cs | 356 | GET | `treasury/crypto/{correlationId}/audit` | public async Task<IActionResult> GetAuditTrail( |  |
| TreasuryCryptoPurchaseController.cs | 435 | POST | `treasury/crypto/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryCryptoPurchaseController.cs | 462 | POST | `treasury/crypto/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryCryptoPurchaseController.cs | 488 | POST | `treasury/crypto/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryCryptoPurchaseController.cs | 500 | POST | `treasury/crypto/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryCryptoPurchaseController.cs | 512 | POST | `treasury/crypto/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TreasuryExtendedController.cs | 85 | POST | `api/treasury/fund-release` | public async Task<IActionResult> FundRelease([FromBody] |  |
| TreasuryExtendedController.cs | 115 | POST | `api/treasury/vault-dissolution` | public async Task<IActionResult> VaultDissolution([From |  |
| TreasuryExtendedController.cs | 145 | POST | `api/treasury/master-vault-sync` | public async Task<IActionResult> MasterVaultSync([FromB |  |
| TreasuryExtendedController.cs | 175 | POST | `api/treasury/pairing-reinstatement` | public async Task<IActionResult> PairingReinstatement([ |  |
| TreasuryExtendedController.cs | 205 | POST | `api/treasury/drawdown` | public async Task<IActionResult> Drawdown([FromBody] Tr |  |
| TreasuryExtendedController.cs | 235 | POST | `api/treasury/immediate-pay-and-clear` | public async Task<IActionResult> ImmediatePayAndClear([ |  |
| TreasuryExtendedController.cs | 263 | GET | `api/treasury/reserves` | public async Task<IActionResult> GetReserves() |  |
| TreasuryExtendedController.cs | 341 | POST | `api/treasury/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryExtendedController.cs | 395 | POST | `api/treasury/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryExtendedController.cs | 447 | POST | `api/treasury/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryExtendedController.cs | 470 | POST | `api/treasury/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryExtendedController.cs | 493 | POST | `api/treasury/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TreasuryExtendedController.cs | 514 | GET | `api/treasury/policy` | public async Task<IActionResult> GetTreasuryPolicy() => |  |
| TreasuryExtendedController.cs | 536 | POST | `api/treasury/rebalance` | public async Task<IActionResult> Rebalance([FromBody] T |  |
| TreasuryExtendedController.cs | 556 | GET | `api/treasury/operations` | public async Task<IActionResult> GetTreasuryOperations( |  |
| TreasuryExtendedController.cs | 576 | GET | `api/treasury/reserve-status` | public async Task<IActionResult> GetReserveStatus() =>  |  |
| TreasuryIntegrationCredentialsController.cs | 73 | GET | `api/v1/treasury/credentials/tiers` | public IActionResult GetTiers() | anon |
| TreasuryIntegrationCredentialsController.cs | 103 | POST | `api/v1/treasury/credentials/issue` | public async Task<IActionResult> IssueCredentials([From |  |
| TreasuryIntegrationCredentialsController.cs | 176 | POST | `api/v1/treasury/credentials/ensure-privileges` | public async Task<IActionResult> EnsurePrivileges([From |  |
| TreasuryIntegrationCredentialsController.cs | 219 | POST | `api/v1/treasury/credentials/issue-all-tiers` | public async Task<IActionResult> IssueAllTierCredential |  |
| TreasuryIntegrationCredentialsController.cs | 287 | GET | `api/v1/treasury/credentials/validate/{accountId}/{tier}` | public async Task<IActionResult> ValidateCredentials(st |  |
| TreasuryOpsContactController.cs | 43 | POST | `api/treasury-ops/initiate-outreach` | public async Task<IActionResult> InitiateOutreach( | anon |
| TreasuryOpsContactController.cs | 110 | POST | `api/treasury-ops/register-contact` | public async Task<IActionResult> RegisterContact( |  |
| TreasuryOpsContactController.cs | 183 | POST | `api/treasury-ops/verify-contact` | public async Task<IActionResult> VerifyContact( |  |
| TreasuryOpsContactController.cs | 256 | POST | `api/treasury-ops/escalate-outreach` | public async Task<IActionResult> EscalateOutreach( | anon |
| TreasuryOpsContactController.cs | 328 | POST | `api/treasury-ops/mark-ops-risk` | public async Task<IActionResult> MarkAsOpsRisk( |  |
| TreasuryOpsContactController.cs | 399 | POST | `api/treasury-ops/process-response` | public async Task<IActionResult> ProcessResponse( |  |
| TreasuryOpsContactController.cs | 473 | GET | `api/treasury-ops/contact/{contactId}` | public async Task<IActionResult> GetContact( |  |
| TreasuryOpsContactController.cs | 512 | GET | `api/treasury-ops/contacts/country/{country}` | public async Task<IActionResult> GetContactsByCountry( |  |
| TreasuryOpsContactController.cs | 539 | GET | `api/treasury-ops/contacts/institution/{institutionName}` | public async Task<IActionResult> GetContactsByInstituti |  |
| TreasuryOpsContactController.cs | 593 | GET | `api/treasury-ops/outreach-logs/{contactId}` | public async Task<IActionResult> GetOutreachLogs( |  |
| TreasuryOpsContactController.cs | 619 | GET | `api/treasury-ops/pending-outreaches` | public async Task<IActionResult> GetPendingOutreaches( |  |
| TreasuryOpsContactController.cs | 644 | POST | `api/treasury-ops/check-sla-breaches` | public async Task<IActionResult> CheckSlaBreaches( |  |
| TreasuryOpsContactController.cs | 678 | GET | `api/treasury-ops/visibility-report/{country}` | public async Task<IActionResult> GetVisibilityReport( |  |
| TreasuryOpsContactController.cs | 714 | GET | `api/treasury-ops/generate-email-preview` | public IActionResult GenerateEmailPreview( | anon |
| TreasuryOpsContactController.cs | 771 | POST | `api/treasury-ops/notify-sentinel` | public async Task<IActionResult> NotifySentinel( |  |
| TreasuryOpsContactController.cs | 841 | POST | `api/treasury-ops/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryOpsContactController.cs | 868 | POST | `api/treasury-ops/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryOpsContactController.cs | 894 | POST | `api/treasury-ops/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryOpsContactController.cs | 906 | POST | `api/treasury-ops/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryOpsContactController.cs | 918 | POST | `api/treasury-ops/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F | anon |
| TreasuryRecipientsController.cs | 40 | GET | `api/v1/treasury/recipients` | public async Task<IActionResult> GetRecipient([FromQuer |  |
| TreasuryRecipientsController.cs | 72 | POST | `api/v1/treasury/recipients` | public async Task<IActionResult> CreateRecipient([FromB |  |
| TreasuryRecipientsController.cs | 144 | POST | `api/v1/treasury/recipients/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| TreasuryRecipientsController.cs | 156 | POST | `api/v1/treasury/recipients/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| TreasuryRecipientsController.cs | 183 | POST | `api/v1/treasury/recipients/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryRecipientsController.cs | 209 | POST | `api/v1/treasury/recipients/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryRecipientsController.cs | 221 | POST | `api/v1/treasury/recipients/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryRecipientsController.cs | 233 | POST | `api/v1/treasury/recipients/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TreasuryReservationsController.cs | 48 | POST | `api/v1/treasury/reservations/prepare` | public async Task<IActionResult> Prepare( |  |
| TreasuryReservationsController.cs | 152 | POST | `api/v1/treasury/reservations/{reservationId}/commit` | public async Task<IActionResult> Commit( |  |
| TreasuryReservationsController.cs | 194 | POST | `api/v1/treasury/reservations/{reservationId}/release` | public async Task<IActionResult> Release( |  |
| TreasuryReservationsController.cs | 228 | GET | `api/v1/treasury/reservations/{reservationId}` | public async Task<IActionResult> GetReservation(string  |  |
| TreasuryReservationsController.cs | 239 | POST | `api/v1/treasury/reservations` | public async Task<IActionResult> CreateReservation([Fro |  |
| TreasuryReservationsController.cs | 258 | POST | `api/v1/treasury/reservations/{reservationId}/rollback` | public async Task<IActionResult> RollbackReservation(st |  |
| TreasuryReservationsController.cs | 295 | POST | `api/v1/treasury/reservations/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| TreasuryReservationsController.cs | 298 | POST | `api/v1/treasury/reservations/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| TreasuryReservationsController.cs | 316 | POST | `api/v1/treasury/reservations/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryReservationsController.cs | 333 | POST | `api/v1/treasury/reservations/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryReservationsController.cs | 336 | POST | `api/v1/treasury/reservations/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryReservationsController.cs | 339 | POST | `api/v1/treasury/reservations/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TreasuryTransferOrchestratorController.cs | 51 | POST | `api/treasury/transfer/execute` | public async Task<IActionResult> ExecuteTransfer( |  |
| TreasuryTransferOrchestratorController.cs | 111 | POST | `api/treasury/transfer/validate` | public async Task<IActionResult> ValidateTransfer( |  |
| TreasuryTransferOrchestratorController.cs | 196 | POST | `api/treasury/transfer/krpt/execute` | public async Task<IActionResult> ProcessKRPTTrigger( |  |
| TreasuryTransferOrchestratorController.cs | 253 | POST | `api/treasury/transfer/ops-note` | public async Task<IActionResult> GenerateOpsNote( |  |
| TreasuryTransferOrchestratorController.cs | 333 | GET | `api/treasury/transfer/profiles` | public IActionResult GetExecutionProfiles() |  |
| TreasuryTransferOrchestratorController.cs | 388 | GET | `api/treasury/transfer/rails` | public IActionResult GetRailTypes() |  |
| TreasuryTransferOrchestratorController.cs | 461 | POST | `api/treasury/transfer/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryTransferOrchestratorController.cs | 488 | POST | `api/treasury/transfer/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryTransferOrchestratorController.cs | 514 | POST | `api/treasury/transfer/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryTransferOrchestratorController.cs | 526 | POST | `api/treasury/transfer/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryTransferOrchestratorController.cs | 538 | POST | `api/treasury/transfer/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TreasuryTransfersController.cs | 129 | GET | `api/v1/treasury/transfers` | public async Task<IActionResult> GetTransfers([FromQuer |  |
| TreasuryTransfersController.cs | 217 | POST | `api/v1/treasury/transfers` | public Task<IActionResult> CreateTransfer([FromBody] Cr |  |
| TreasuryTransfersController.cs | 221 | POST | `api/v1/treasury/transfers/~/api/v1/bank/transfer` | public Task<IActionResult> CreateBankTransfer([FromBody |  |
| TreasuryTransfersController.cs | 393 | GET | `api/v1/treasury/transfers/{transferId}` | public async Task<IActionResult> GetTransfer(string tra |  |
| TreasuryTransfersController.cs | 485 | POST | `api/v1/treasury/transfers/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| TreasuryTransfersController.cs | 663 | POST | `api/v1/treasury/transfers/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TreasuryTransfersController.cs | 717 | POST | `api/v1/treasury/transfers/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryTransfersController.cs | 769 | POST | `api/v1/treasury/transfers/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryTransfersController.cs | 792 | POST | `api/v1/treasury/transfers/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryTransfersController.cs | 815 | POST | `api/v1/treasury/transfers/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TreasuryWebhookController.cs | 52 | POST | `api/treasury/ipn` | public async Task<IActionResult> HandleWebhook([FromBod |  |
| TreasuryWebhookController.cs | 129 | POST | `api/treasury/ipn/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| TreasuryWebhookController.cs | 174 | POST | `api/treasury/ipn/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| TreasuryWebhookController.cs | 201 | POST | `api/treasury/ipn/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TreasuryWebhookController.cs | 227 | POST | `api/treasury/ipn/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TreasuryWebhookController.cs | 239 | POST | `api/treasury/ipn/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TreasuryWebhookController.cs | 251 | POST | `api/treasury/ipn/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| TrueLayerPaymentsController.cs | 35 | GET | `api/v1/truelayer/payments/{paymentId}` | public async Task<IActionResult> GetPayment( |  |
| TwoPhaseTransactionsController.cs | 49 | POST | `api/v1/vaults/{vaultId}/transactions` | public async Task<IActionResult> Prepare([FromRoute] st |  |
| TwoPhaseTransactionsController.cs | 74 | POST | `api/v1/vaults/{vaultId}/transactions/{txnId}/commit` | public async Task<IActionResult> Commit([FromRoute] str |  |
| TwoPhaseTransactionsController.cs | 93 | POST | `api/v1/vaults/{vaultId}/transactions/{txnId}/abort` | public async Task<IActionResult> Abort([FromRoute] stri | anon |
| TwoPhaseTransactionsController.cs | 159 | POST | `api/v1/vaults/{vaultId}/transactions/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| TwoPhaseTransactionsController.cs | 186 | POST | `api/v1/vaults/{vaultId}/transactions/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| TwoPhaseTransactionsController.cs | 212 | POST | `api/v1/vaults/{vaultId}/transactions/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| TwoPhaseTransactionsController.cs | 224 | POST | `api/v1/vaults/{vaultId}/transactions/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| TwoPhaseTransactionsController.cs | 236 | POST | `api/v1/vaults/{vaultId}/transactions/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| UetrSearchController.cs | 37 | GET | `api/v1/uetr/search/{uetr}` | public Task<IActionResult> SearchUetrByPath(string uetr | anon |
| UetrSearchController.cs | 45 | GET | `api/v1/uetr/search/koreid/{koreId}` | public async Task<IActionResult> SearchUetrByKoreId(str | anon |
| UetrSearchController.cs | 108 | POST | `api/v1/ledger/search-uetr` | public async Task<IActionResult> SearchUetrLedger( |  |
| UetrSearchController.cs | 117 | POST | `api/v1/escrow/search-uetr` | public async Task<IActionResult> SearchUetrEscrow( |  |
| UetrSearchController.cs | 126 | POST | `api/v1/ull/search-uetr` | public async Task<IActionResult> SearchUetrUll( |  |
| UetrSearchController.cs | 135 | POST | `api/v1/korechain/search-uetr` | public async Task<IActionResult> SearchUetrKoreChain( |  |
| UetrSearchController.cs | 144 | POST | `api/v1/postpaymentreport/search-uetr` | public async Task<IActionResult> SearchUetrPostPaymentR |  |
| UetrSearchController.cs | 153 | POST | `api/v1/settlement/search-uetr` | public async Task<IActionResult> SearchUetrSettlement( |  |
| UetrSearchController.cs | 162 | POST | `api/v1/compliance/search-uetr` | public async Task<IActionResult> SearchUetrCompliance( |  |
| UetrSearchController.cs | 171 | POST | `api/treasury/transfer/search-uetr` | public async Task<IActionResult> SearchUetrTreasury( |  |
| UetrSearchController.cs | 180 | POST | `api/v1/orchestrator/search-uetr` | public async Task<IActionResult> SearchUetrOrchestrator |  |
| UFGController.cs | 36 | POST | `api/[controller]/guarantee` | public Task<IActionResult> CreateGuarantee([FromBody] U |  |
| UFGController.cs | 44 | GET | `api/[controller]/guarantee/{guaranteeId}` | public Task<IActionResult> GetGuarantee(string guarante |  |
| UFGController.cs | 52 | POST | `api/[controller]/guarantee/{guaranteeId}/claim` | public Task<IActionResult> ClaimGuarantee(string guaran |  |
| UFGController.cs | 60 | POST | `api/[controller]/guarantee/{guaranteeId}/release` | public Task<IActionResult> ReleaseGuarantee(string guar |  |
| UFGController.cs | 68 | GET | `api/[controller]/guarantees` | public Task<IActionResult> ListGuarantees([FromQuery] i | anon |
| UllUpstreamFacadeController.cs | 59 | GET | `api/v1/fabric/banking/connection-status` | public async Task<IActionResult> BankingConnectionStatu |  |
| UllUpstreamFacadeController.cs | 187 | POST | `api/v1/ullbank/banks/connect-multiple` | public IActionResult ConnectMultipleBanks([FromBody] Js |  |
| UMAController.cs | 128 | POST | `api/[controller]/payment/create` | public async Task<IActionResult> CreatePaymentRequest([ |  |
| UMAController.cs | 183 | POST | `api/[controller]/payment/execute` | public async Task<IActionResult> ExecutePayment([FromBo |  |
| UnifiedAccountsController.cs | 33 | GET | `api/[controller]/{vaultId}/balance` | public async Task<IActionResult> GetUnifiedBalance( |  |
| UnifiedAccountsController.cs | 145 | POST | `api/[controller]/link-bank` | public async Task<IActionResult> LinkBankAccount( |  |
| UnifiedAccountsController.cs | 199 | POST | `api/[controller]/pay` | public async Task<IActionResult> InitiatePayment( |  |
| UnifyController.cs | 190 | POST | `api/[controller]/reconcile` | public async Task<IActionResult> Reconcile( |  |
| UnifyController.SovereignOperations.cs | 172 | GET | `monitoring/pipeline` | public async Task<IActionResult> GetMonitoringPipeline( |  |
| UniversalAbstractionLayerController.cs | 119 | POST | `api/ual/payments/process` | public async Task<IActionResult> ProcessPayment([FromBo | anon |
| UniversalAbstractionLayerController.cs | 176 | POST | `api/ual/settlements/initiate` | public async Task<IActionResult> InitiateSettlement([Fr | anon |
| UniversalAbstractionLayerController.cs | 232 | POST | `api/ual/escrow/create` | public async Task<IActionResult> CreateEscrow([FromBody | anon |
| UniversalAbstractionLayerController.cs | 266 | POST | `api/ual/escrow/{escrowId}/release` | public async Task<IActionResult> ReleaseEscrow(string e | anon |
| UniversalAbstractionLayerController.cs | 415 | POST | `api/ual/compliance/validate` | public async Task<IActionResult> ValidateCompliance([Fr | anon |
| UniversalAbstractionLayerController.cs | 473 | POST | `api/ual/reconciliation/reconcile` | public async Task<IActionResult> Reconcile([FromBody] U | anon |
| UniversalAbstractionLayerController.cs | 505 | POST | `api/ual/reconciliation/batch` | public async Task<IActionResult> ReconcileBatch([FromBo | anon |
| UniversalAccountsController.cs | 374 | GET | `api/open-banking/accounts` | public async Task<IActionResult> GetOpenBankingAccounts | anon |
| UniversalAccountsController.cs | 400 | GET | `api/open-banking/{institution}/accounts` | public async Task<IActionResult> GetOpenBankingInstitut | anon |
| UniversalAccountsController.cs | 456 | GET | `api/open-banking/institution/{swiftCode}/accounts` | public async Task<IActionResult> GetOpenBankingBySwiftC | anon |
| UniversalAccountsController.cs | 512 | GET | `api/open-banking/za/accounts` | public async Task<IActionResult> GetOpenBankingZaAccoun | anon |
| UniversalAccountsController.cs | 537 | GET | `api/open-banking/za/v1/accounts` | public async Task<IActionResult> GetOpenBankingZaV1Acco | anon |
| UniversalAccountsController.cs | 567 | GET | `api/universal-settlement/accounts` | public async Task<IActionResult> GetUniversalSettlement | anon |
| UniversalAccountsController.cs | 594 | GET | `api/universal-settlement/{institution}/accounts` | public async Task<IActionResult> GetUniversalSettlement | anon |
| UniversalAccountsController.cs | 623 | GET | `api/settlement/accounts` | public async Task<IActionResult> GetSettlementAccounts( | anon |
| UniversalAccountsController.cs | 648 | GET | `api/settlement/{institution}` | public async Task<IActionResult> GetSettlementByInstitu | anon |
| UniversalAccountsController.cs | 673 | GET | `api/settlement/{institution}/accounts` | public async Task<IActionResult> GetSettlementInstituti | anon |
| UniversalAccountsController.cs | 702 | GET | `api/treasury/accounts` | public async Task<IActionResult> GetTreasuryAccounts() | anon |
| UniversalAccountsController.cs | 727 | GET | `api/treasury/{institution}` | public async Task<IActionResult> GetTreasuryByInstituti | anon |
| UniversalAccountsController.cs | 752 | GET | `api/treasury/{institution}/accounts` | public async Task<IActionResult> GetTreasuryInstitution | anon |
| UniversalAccountsController.cs | 781 | GET | `api/nostro/accounts` | public async Task<IActionResult> GetNostroAccounts() | anon |
| UniversalAccountsController.cs | 806 | GET | `api/nostro/{institution}` | public async Task<IActionResult> GetNostroByInstitution | anon |
| UniversalAccountsController.cs | 834 | GET | `api/nostro/{institution}/accounts` | public async Task<IActionResult> GetNostroInstitutionAc | anon |
| UniversalAccountsController.cs | 866 | GET | `api/coreledger/accounts` | public async Task<IActionResult> GetCoreLedgerAccounts( | anon |
| UniversalAccountsController.cs | 891 | GET | `api/coreledger/{institution}` | public async Task<IActionResult> GetCoreLedgerByInstitu | anon |
| UniversalAccountsController.cs | 915 | GET | `api/coreledger/{institution}/accounts` | public async Task<IActionResult> GetCoreLedgerInstituti | anon |
| UniversalAccountsController.cs | 1020 | GET | `api/banking/{institution}/accounts` | public async Task<IActionResult> GetBankingInstitutionA | anon |
| UniversalAccountsController.cs | 1046 | GET | `api/banking/institution/{institution}` | public async Task<IActionResult> GetBankingByInstitutio | anon |
| UniversalAccountsController.cs | 1104 | GET | `api/Transfer/accounts` | public async Task<IActionResult> GetTransferAccounts() | anon |
| UniversalAccountsController.cs | 1130 | GET | `api/Transfer/{institution}` | public async Task<IActionResult> GetTransferByInstituti | anon |
| UniversalAccountsController.cs | 1155 | GET | `api/Transfer/{institution}/accounts` | public async Task<IActionResult> GetTransferInstitution | anon |
| UniversalAccountsController.cs | 1184 | GET | `api/investec/open-banking/accounts` | public async Task<IActionResult> GetInvestecOpenBanking | anon |
| UniversalAccountsController.cs | 1236 | GET | `api/accounts/treasury-operational` | public async Task<IActionResult> GetTreasuryOperational | anon |
| UniversalBlockchainLedgerBridgeController.cs | 121 | POST | `api/v1/universal-ledger/blockchain-bridge/seed-shadow` | public async Task<IActionResult> SeedShadow([FromBody]  |  |
| UniversalBlockchainLedgerBridgeController.cs | 139 | POST | `api/v1/universal-ledger/blockchain-bridge/anchor` | public async Task<IActionResult> Anchor([FromBody] Univ |  |
| UniversalBlockchainLedgerBridgeController.cs | 159 | POST | `api/v1/universal-ledger/blockchain-bridge/sync` | public async Task<IActionResult> Sync([FromBody] Univer |  |
| UniversalBlockchainLedgerBridgeController.cs | 192 | POST | `api/v1/universal-ledger/blockchain-bridge/bridge` | public async Task<IActionResult> Bridge([FromBody] Univ |  |
| UniversalBlockchainLedgerBridgeController.cs | 227 | POST | `api/v1/universal-ledger/blockchain-bridge/reconcile` | public async Task<IActionResult> Reconcile([FromBody] U |  |
| UniversalBlockchainLedgerBridgeController.cs | 264 | POST | `api/v1/universal-ledger/blockchain-bridge/broadcast` | public async Task<IActionResult> Broadcast([FromBody] U |  |
| UniversalBlockchainLedgerBridgeController.cs | 281 | POST | `api/v1/universal-ledger/blockchain-bridge/run-all` | public async Task<IActionResult> RunAll([FromBody] Univ |  |
| UniversalLiquidityLedgerController.cs | 125 | POST | `api/[controller]/banking/integrate` | public async Task<IActionResult> IntegrateBanking([From | authz:(Policy = "KoreVaultWrite")] |
| UniversalLiquidityLedgerController.cs | 176 | POST | `api/[controller]/cbdc/connect` | public async Task<IActionResult> ConnectCBDC([FromQuery | authz:(Policy = "KoreVaultWrite")] |
| UniversalLiquidityLedgerController.cs | 210 | POST | `api/[controller]/cbdc/transfer` | public async Task<IActionResult> TransferCBDC([FromBody | authz:(Policy = "KoreVaultWrite")] |
| UniversalLiquidityLedgerController.cs | 227 | POST | `api/[controller]/compliance/basel` | public async Task<IActionResult> ValidateBaselComplianc |  |
| UniversalLiquidityLedgerController.cs | 342 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| UniversalSettlementController.cs | 56 | POST | `api/universal/settlement` | public async Task<IActionResult> ExecuteUniversalSettle |  |
| UniversalVisibilityController.cs | 101 | POST | `api/uv/escrow/{escrowId}` | public async Task<IActionResult> GetEscrowVisibility(st |  |
| UserManagementController.cs | 181 | POST | `api/v1/usermanagement/create-user` | public async Task<ActionResult> CreateUser([FromBody] C |  |
| UserMigrationController.cs | 482 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| V1CompatibilityController.cs | 52 | POST | `api/v1/escrow/postpaymentreport` | public async Task<IActionResult> GeneratePostPaymentRep | anon |
| V1CompatibilityController.cs | 260 | POST | `api/v1/admin/treasury/link-account` | public async Task<IActionResult> LinkAccountToTreasury( | anon |
| V1CompatibilityController.cs | 304 | POST | `api/v1/admin/vault/{vaultId}/pair-account` | public async Task<IActionResult> PairAccountWithVault(s | anon |
| V1CompatibilityController.Treasury.cs | 12 | POST | `beneficiaries/register` | public IActionResult RegisterBeneficiary([FromBody] Jso | anon |
| V1CompatibilityController.Treasury.cs | 53 | POST | `coreledger/init` | public IActionResult InitCoreLedger([FromBody] JsonElem | anon |
| V1CompatibilityController.Treasury.cs | 71 | POST | `escrow/create` | public IActionResult CreateEscrowV1([FromBody] JsonElem | anon |
| V1CompatibilityController.Treasury.cs | 110 | GET | `bank/documents` | public IActionResult GetBankDocuments( | anon |
| V1CompatibilityController.Treasury.cs | 146 | GET | `bank/statement` | public IActionResult GetBankStatement( | anon |
| V1CompatibilityController.Treasury.cs | 168 | POST | `bank/verify` | public IActionResult VerifyBankAccount([FromBody] JsonE | anon |
| V1CompatibilityController.Treasury.cs | 194 | POST | `beneficiaries/verify` | public IActionResult VerifyBeneficiary([FromBody] JsonE | anon |
| V1CompatibilityController.Treasury.cs | 227 | POST | `coreledger/sync` | public IActionResult SyncCoreLedger([FromBody] JsonElem | anon |
| V1CompatibilityController.Treasury.cs | 259 | POST | `bank/balance` | public IActionResult GetBankBalance([FromBody] JsonElem | anon |
| V1CompatibilityController.Treasury.cs | 290 | POST | `bank/webhook` | public IActionResult BankWebhook([FromBody] JsonElement | anon |
| V1CompatibilityController.Treasury.cs | 316 | POST | `bank/open-banking/connect` | public IActionResult ConnectOpenBanking([FromBody] Json | anon |
| V1CompatibilityController.Treasury.cs | 345 | GET | `bank/supported` | public IActionResult GetSupportedBanks() | anon |
| V1OperationalSummaryController.cs | 58 | GET | `api/v1/payments/summary` | public Task<IActionResult> PaymentsSummary(Cancellation |  |
| V1OperationalSummaryController.cs | 81 | GET | `api/v1/settlements/summary` | public Task<IActionResult> SettlementsSummary(Cancellat |  |
| V1OperationalSummaryController.cs | 105 | GET | `api/v1/reconciliation/summary` | public Task<IActionResult> ReconciliationSummary(Cancel |  |
| V1OperationalSummaryController.cs | 141 | GET | `api/v1/crypto/treasury` | public Task<IActionResult> CryptoTreasury(CancellationT |  |
| V1OperationalSummaryController.cs | 161 | GET | `api/v1/crypto/vaults` | public Task<IActionResult> CryptoVaults(CancellationTok |  |
| V1OperationalSummaryController.cs | 196 | GET | `api/v1/vaults/positions` | public Task<IActionResult> VaultPositions(CancellationT |  |
| V1OperationalSummaryController.cs | 207 | GET | `api/v1/treasury/positions` | public Task<IActionResult> TreasuryPositions(Cancellati |  |
| V1OperationalSummaryController.cs | 219 | GET | `api/v1/treasury/overview` | public Task<IActionResult> TreasuryOverview(Cancellatio |  |
| V1OperationalSummaryController.cs | 230 | GET | `api/v1/nostro/positions` | public Task<IActionResult> NostroPositions(Cancellation |  |
| V1OperationalSummaryController.cs | 244 | GET | `api/v1/cards/issuance/summary` | public Task<IActionResult> CardIssuanceSummary(Cancella |  |
| V1OperationalSummaryController.cs | 254 | GET | `api/v1/cards/issue` | public Task<IActionResult> CardIssueInfo(CancellationTo |  |
| V1OperationalSummaryController.cs | 263 | GET | `api/v1/bonds` | public Task<IActionResult> Bonds(CancellationToken ct)  |  |
| V1OperationalSummaryController.cs | 272 | GET | `api/v1/bonds/yield-curves` | public Task<IActionResult> BondYieldCurves(Cancellation |  |
| V1UniversalRoutesController.cs | 479 | GET | `api/v1/accounts/treasury-operational` | public async Task<IActionResult> GetV1TreasuryOperation | anon |
| V1UniversalRoutesController.cs | 510 | GET | `api/v1/banking/accounts` | public async Task<IActionResult> GetV1BankingAccounts() | anon |
| V1UniversalRoutesController.cs | 534 | GET | `api/v1/banking/{institution}/accounts` | public async Task<IActionResult> GetV1BankingInstitutio | anon |
| V1UniversalRoutesController.cs | 559 | GET | `api/v1/banking/institution/{institution}` | public async Task<IActionResult> GetV1BankingByInstitut | anon |
| V1UniversalRoutesController.cs | 588 | GET | `api/v1/open-banking/{institution}/accounts` | public async Task<IActionResult> GetV1OpenBankingInstit | anon |
| V1UniversalRoutesController.cs | 646 | GET | `api/v1/open-banking/institution/{swiftCode}/accounts` | public async Task<IActionResult> GetV1OpenBankingBySwif | anon |
| V1UniversalRoutesController.cs | 704 | GET | `api/v1/open-banking/za/accounts` | public async Task<IActionResult> GetV1OpenBankingZaAcco | anon |
| V1UniversalRoutesController.cs | 734 | GET | `api/v1/treasury/accounts` | public async Task<IActionResult> GetV1TreasuryAccounts( | anon |
| V1UniversalRoutesController.cs | 758 | GET | `api/v1/treasury/{institution}` | public async Task<IActionResult> GetV1TreasuryByInstitu | anon |
| V1UniversalRoutesController.cs | 787 | GET | `api/v1/treasury/{institution}/accounts` | public async Task<IActionResult> GetV1TreasuryInstituti | anon |
| V1UniversalRoutesController.cs | 820 | GET | `api/v1/nostro/accounts` | public async Task<IActionResult> GetV1NostroAccounts() | anon |
| V1UniversalRoutesController.cs | 844 | GET | `api/v1/nostro/{institution}` | public async Task<IActionResult> GetV1NostroByInstituti | anon |
| V1UniversalRoutesController.cs | 873 | GET | `api/v1/nostro/{institution}/accounts` | public async Task<IActionResult> GetV1NostroInstitution | anon |
| V1UniversalRoutesController.cs | 906 | GET | `api/v1/settlement/accounts` | public async Task<IActionResult> GetV1SettlementAccount | anon |
| V1UniversalRoutesController.cs | 931 | GET | `api/v1/settlement/{institution}/accounts` | public async Task<IActionResult> GetV1SettlementInstitu | anon |
| V1UniversalRoutesController.cs | 961 | GET | `api/v1/universal-settlement/accounts` | public async Task<IActionResult> GetV1UniversalSettleme | anon |
| V1UniversalRoutesController.cs | 987 | GET | `api/v1/universal-settlement/{institution}/accounts` | public async Task<IActionResult> GetV1UniversalSettleme | anon |
| V1UniversalRoutesController.cs | 1017 | GET | `api/v1/coreledger/accounts` | public async Task<IActionResult> GetV1CoreLedgerAccount | anon |
| V1UniversalRoutesController.cs | 1041 | GET | `api/v1/coreledger/{institution}/accounts` | public async Task<IActionResult> GetV1CoreLedgerInstitu | anon |
| V1UniversalRoutesController.cs | 1066 | GET | `api/v1/coreledger/gl/{glCode}` | public async Task<IActionResult> GetV1CoreLedgerByGlCod | anon |
| V1UniversalRoutesController.cs | 1102 | GET | `api/v1/transfers/accounts` | public async Task<IActionResult> GetV1TransferAccounts( | anon |
| V1UniversalRoutesController.cs | 1128 | GET | `api/v1/transfers/{institution}/accounts` | public async Task<IActionResult> GetV1TransferInstituti | anon |
| V1UniversalRoutesController.cs | 1154 | POST | `api/v1/transfers/ach` | public async Task<IActionResult> SubmitV1AchTransfer([F | anon |
| V1UniversalRoutesController.cs | 1164 | POST | `api/v1/transfers/swift` | public async Task<IActionResult> SubmitV1SwiftTransfer( | anon |
| V1UniversalRoutesController.cs | 1174 | POST | `api/v1/transfers/fedwire` | public async Task<IActionResult> SubmitV1FedwireTransfe | anon |
| V1UniversalRoutesController.cs | 1417 | GET | `api/v1/investec/open-banking/accounts` | public async Task<IActionResult> GetV1InvestecOpenBanki | anon |
| V1UniversalRoutesController.cs | 1472 | GET | `api/v1/wells-fargo-ach/accounts` | public async Task<IActionResult> GetV1WellsFargoAchAcco | anon |
| V1UniversalRoutesController.cs | 1725 | POST | `api/v1/sa-topology/sync-ledgers` | public async Task<IActionResult> SaTopologySyncLedgers( | anon |
| V1UniversalRoutesController.cs | 2330 | POST | `sovereign/ledger/sync` | public IActionResult SovereignLedgerSync([FromBody] obj |  |
| V1UniversalRoutesController.cs | 2350 | GET | `sovereign/uetr-dashboard` | public IActionResult SovereignUetrDashboard() |  |
| ValeBridgeController.cs | 54 | POST | `api/bridge/vale/crypto-transfer` | public async Task<IActionResult> ExecuteCryptoTransfer( |  |
| ValeBridgeController.cs | 138 | POST | `api/bridge/vale/fiat-to-crypto` | public async Task<IActionResult> ExecuteFiatToCrypto([F |  |
| ValeBridgeController.cs | 269 | POST | `api/bridge/vale/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| ValeBridgeController.cs | 281 | POST | `api/bridge/vale/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| ValidationController.cs | 43 | POST | `api/[controller]/iban` | public async Task<IActionResult> ValidateIban([FromBody |  |
| ValidationController.cs | 65 | POST | `api/[controller]/swift-bic` | public async Task<IActionResult> ValidateSwiftBic([From |  |
| ValidationController.cs | 88 | POST | `api/[controller]/uetr` | public async Task<IActionResult> ValidateUetr([FromBody |  |
| ValidationController.cs | 196 | POST | `api/[controller]/pacs008` | public async Task<IActionResult> ValidatePacs008([FromB |  |
| ValidationController.cs | 251 | POST | `api/[controller]/mt103` | public async Task<IActionResult> ValidateMt103([FromBod |  |
| ValidationController.cs | 336 | POST | `api/[controller]/escrow` | public async Task<IActionResult> ValidateEscrow([FromBo |  |
| ValidatorController.cs | 306 | POST | `api/[controller]/tron/transfer` | public async Task<IActionResult> ExecuteTronTransfer([F |  |
| ValidatorController.cs | 422 | POST | `api/[controller]/ethereum/transfer` | public async Task<IActionResult> ExecuteEthereumTransfe |  |
| VaultBalanceController.cs | 18 | GET | `api/v1/vaults/{vaultId}/balance` | public async Task<IActionResult> GetVaultBalance(string |  |
| VaultBalanceController.cs | 19 | GET | `api/v1/vault/{vaultId}/balance` | public async Task<IActionResult> GetVaultBalance(string |  |
| VaultBalanceController.cs | 20 | GET | `v1/vaults/{vaultId}/balance` | public async Task<IActionResult> GetVaultBalance(string |  |
| VaultController.cs | 69 | GET | `api/[controller]/{vaultId}/balance` | public async Task<IActionResult> GetBalance(string vaul | anon |
| VaultController.cs | 92 | POST | `api/[controller]/{vaultId}/update` | public async Task<IActionResult> UpdateBalance(string v |  |
| VaultController.cs | 114 | POST | `api/[controller]/paylockx` | public async Task<IActionResult> CreatePayLockXVault([F |  |
| VaultController.cs | 137 | POST | `api/[controller]/{vaultId}/validate-multisig` | public async Task<IActionResult> ValidateMultiSignature |  |
| VaultController.cs | 158 | GET | `api/[controller]/get-vaults` | public async Task<IActionResult> GetVaults() |  |
| VaultController.cs | 189 | GET | `api/[controller]/all-by-type` | public async Task<IActionResult> GetAllVaultsByType([Fr |  |
| VaultController.cs | 210 | GET | `api/[controller]/list` | public async Task<IActionResult> ListVaults() | anon |
| VaultController.cs | 246 | GET | `api/[controller]/all` | public async Task<IActionResult> GetAllVaults() | anon |
| VaultController.cs | 334 | POST | `api/[controller]/{vaultId}/issue-card` | public async Task<IActionResult> IssueCard(string vault |  |
| VaultController.cs | 363 | POST | `api/[controller]/{vaultId}/pair-existing-card` | public async Task<IActionResult> PairExistingCard(strin |  |
| VaultController.cs | 392 | POST | `api/[controller]/{vaultId}/sync-card` | public async Task<IActionResult> SyncCard(string vaultI |  |
| VaultController.cs | 425 | POST | `api/[controller]/{vaultId}/initialize-card-features` | public async Task<IActionResult> InitializeCardFeatures |  |
| VaultController.cs | 454 | POST | `api/[controller]/{vaultId}/pair-wallet` | public async Task<IActionResult> PairWallet(string vaul |  |
| VaultController.cs | 476 | POST | `api/[controller]/create-institutional` | public async Task<IActionResult> CreateInstitutionalVau |  |
| VaultController.cs | 508 | POST | `api/[controller]/{vaultId}/pair-bank-account` | public async Task<IActionResult> PairBankAccount(string |  |
| VaultController.cs | 531 | POST | `api/[controller]/{vaultId}/card-transaction` | public async Task<IActionResult> ProcessCardTransaction |  |
| VaultController.cs | 554 | POST | `api/[controller]/{vaultId}/transfer-usdt` | public async Task<IActionResult> TransferUSDT(string va |  |
| VaultController.cs | 577 | GET | `api/[controller]/{vaultId}/paired-wallet-balances` | public async Task<IActionResult> GetPairedWalletBalance |  |
| VaultController.cs | 599 | POST | `api/[controller]/verify-sasfin-ledger` | public async Task<IActionResult> VerifySasfinLedger([Fr |  |
| VaultController.cs | 623 | GET | `api/[controller]/{vaultId}/aggregated-balance` | public async Task<IActionResult> GetAggregatedVaultBala |  |
| VaultController.cs | 648 | POST | `api/[controller]/verify-standard-bank-ledger` | public async Task<IActionResult> VerifyStandardBankLedg |  |
| VaultController.cs | 670 | POST | `api/[controller]/create-sasfin-vault` | public async Task<IActionResult> CreateSasfinVault([Fro |  |
| VaultController.cs | 692 | POST | `api/[controller]/setup-with-deployment-config` | public async Task<IActionResult> SetupVaultWithDeployme |  |
| VaultController.cs | 734 | POST | `api/[controller]/trigger-bank-action` | public async Task<IActionResult> TriggerBankSideAction( |  |
| VaultController.cs | 778 | POST | `api/[controller]/reinitialize-absa-vault` | public async Task<IActionResult> ReinitializeAbsaVault( |  |
| VaultController.cs | 849 | POST | `api/[controller]/release` | public async Task<IActionResult> ReleaseFunds([FromBody |  |
| VaultController.cs | 978 | POST | `api/[controller]/create` | public async Task<IActionResult> CreateVault([FromBody] |  |
| VaultController.cs | 1050 | POST | `api/[controller]/create-hsbc-hk-50b` | public async Task<IActionResult> CreateHSBCHK50BVault([ |  |
| VaultController.cs | 1113 | POST | `api/[controller]/{vaultId}/compliance/ucc-filing` | public async Task<IActionResult> AttachUccFiling(string |  |
| VaultController.cs | 1185 | GET | `api/[controller]/{vaultId}/compliance/ucc-filings` | public async Task<IActionResult> GetUccFilings(string v |  |
| VaultController.cs | 1230 | GET | `api/[controller]/{vaultId}/compliance/ucc-filing/{filingId}` | public async Task<IActionResult> GetUccFiling(string va |  |
| VaultController.cs | 1291 | GET | `api/[controller]/deals` | public async Task<IActionResult> GetDeals([FromQuery] s |  |
| VaultController.cs | 1333 | GET | `api/[controller]/{vaultId}/deals` | public async Task<IActionResult> GetVaultDeals(string v |  |
| VaultController.cs | 1376 | POST | `api/[controller]/{vaultId}/compliance/ucc-filing/{filingId}/validate` | public async Task<IActionResult> ValidateUccFiling(stri |  |
| VaultController.cs | 1471 | POST | `api/[controller]/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta |  |
| VaultListController.cs | 21 | GET | `api/v1/vaults` | public async Task<IActionResult> ListVaults( | anon |
| VaultPairingInitializationController.cs | 58 | POST | `api/VaultPairing/pair-and-initialize` | public async Task<IActionResult> PairAndInitializeVault |  |
| VaultPairingInitializationController.cs | 384 | POST | `api/VaultPairing/{pairingId}/bank-acceptance` | public async Task<IActionResult> RecordBankAcceptance(s |  |
| VaultPairingInitializationController.cs | 439 | POST | `api/VaultPairing/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From | anon |
| VaultPairingInitializationController.cs | 466 | POST | `api/VaultPairing/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| VaultPairingInitializationController.cs | 492 | POST | `api/VaultPairing/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| VaultPairingInitializationController.cs | 506 | POST | `api/VaultPairing/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| VaultPairingInitializationController.cs | 520 | POST | `api/VaultPairing/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| VaultPersistentCreateController.cs | 10 | POST | `create-persistent` | public async Task<IActionResult> CreatePersistentVault( | authz:(Policy = NostroAuthorization.AccessPolicy)] |
| VectorZuluFlowCompatibilityController.cs | 32 | GET | `api/ull/transaction/{uetr}` | public Task<IActionResult> GetUllStatus(string uetr, Ca |  |
| VectorZuluFlowCompatibilityController.cs | 41 | GET | `api/v1/payment-mirror/{uetr}` | public Task<IActionResult> GetPaymentMirrorStatus(strin |  |
| VerifyController.cs | 120 | GET | `api/[controller]/blackscreen/{koreId}` | public async Task<IActionResult> GetBlackscreenAttestat |  |
| VerifyController.cs | 147 | POST | `api/[controller]/blackscreen/{attestationId}/anchor/kip` | public async Task<IActionResult> AnchorToKip(string att |  |
| VerifyController.cs | 177 | POST | `api/[controller]/blackscreen/{attestationId}/anchor/ull` | public async Task<IActionResult> AnchorToUll(string att |  |
| VisaDirectCardFundingController.cs | 222 | POST | `api/escrow/lock` | public async Task<IActionResult> LockEscrow([FromBody]  |  |
| VisaDirectCardFundingController.cs | 314 | POST | `api/router/calculate` | public async Task<IActionResult> CalculateRoute([FromBo |  |
| VisaDirectCardFundingController.cs | 388 | POST | `api/card-gateway/visa-direct/push` | public async Task<IActionResult> PushFunds([FromBody] V |  |
| VisaDirectCardFundingController.cs | 481 | POST | `api/escrow/release` | public async Task<IActionResult> ReleaseEscrow([FromBod |  |
| VisaDirectCardFundingController.cs | 552 | POST | `api/vault/master-sync` | public async Task<IActionResult> SyncMasterVault([FromB |  |
| VisaDirectCardFundingController.cs | 683 | POST | `api/balkc/ledger/sync` | public async Task<IActionResult> SyncBALKCLedger([FromB |  |
| WalletController.cs | 45 | POST | `wallets` | public async Task<IActionResult> Create([FromBody] Wall | authz:(Policy = "KoreVaultWrite")] |
| WalletController.cs | 72 | GET | `wallets` | public async Task<IActionResult> List([FromQuery] int p | authz:(Policy = "KoreVaultRead")] |
| WalletController.cs | 89 | GET | `wallets/{walletId:guid}` | public async Task<IActionResult> Get([FromRoute] Guid w | authz:(Policy = "KoreVaultRead")] |
| WalletController.cs | 108 | PATCH | `wallets/{walletId:guid}` | public async Task<IActionResult> Patch([FromRoute] Guid | authz:(Policy = "KoreVaultWrite")] |
| WalletController.cs | 182 | POST | `wallets/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| WalletController.cs | 209 | POST | `wallets/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| WalletController.cs | 235 | POST | `wallets/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| WalletController.cs | 247 | POST | `wallets/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| WalletController.cs | 259 | POST | `wallets/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| WellsFargoAchController.cs | 94 | POST | `api/wells-fargo-ach/submit-direct-debit` | public async Task<IActionResult> SubmitDirectDebit([Fro |  |
| WellsFargoAchController.cs | 192 | POST | `api/wells-fargo-ach/payment-status` | public async Task<IActionResult> GetPaymentStatus([From |  |
| WellsFargoAchController.cs | 258 | POST | `api/wells-fargo-ach/submit-batch` | public async Task<IActionResult> SubmitBatch([FromBody] |  |
| WellsFargoAchController.cs | 356 | POST | `api/wells-fargo-ach/vault-to-account` | public async Task<IActionResult> VaultToAccount([FromBo |  |
| WellsFargoAchController.cs | 454 | POST | `api/wells-fargo-ach/webhook` | public async Task<IActionResult> Webhook() | anon |
| WellsFargoAchController.cs | 620 | POST | `api/wells-fargo-ach/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| WellsFargoAchController.cs | 674 | POST | `api/wells-fargo-ach/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| WellsFargoAchController.cs | 726 | POST | `api/wells-fargo-ach/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| WellsFargoAchController.cs | 749 | POST | `api/wells-fargo-ach/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| WellsFargoAchController.cs | 772 | POST | `api/wells-fargo-ach/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| WellsFargoAchController.cs | 869 | POST | `api/wells-fargo-ach/validate-global` | public IActionResult ValidateGlobal([FromBody] GlobalAc |  |
| WellsFargoAchController.cs | 941 | GET | `api/wells-fargo-ach/banks` | public IActionResult ListSupportedBanks() | anon |
| WellsFargoAchController.cs | 1017 | POST | `api/wells-fargo-ach/validate-account` | public async Task<IActionResult> ValidateAccount([FromB |  |
| WellsFargoAchController.cs | 1071 | POST | `api/wells-fargo-ach/return-payment` | public async Task<IActionResult> ReturnPayment([FromBod |  |
| WellsFargoAchController.cs | 1175 | POST | `api/wells-fargo-ach/api/v1/ach/submit` | public Task<IActionResult> AchSubmit([FromBody] AchTran |  |
| WellsFargoAchController.cs | 1195 | POST | `api/wells-fargo-ach/api/v1/ach/status` | public Task<IActionResult> AchStatus([FromBody] AchStat |  |
| WellsFargoAchController.cs | 1215 | POST | `api/wells-fargo-ach/api/v1/ach/wire/submit` | public Task<IActionResult> WireSubmit([FromBody] AchTra |  |
| WellsFargoAchController.cs | 1235 | POST | `api/wells-fargo-ach/api/v1/ach/fedwire/submit` | public Task<IActionResult> FedwireSubmit([FromBody] Ach |  |
| WiseBridgeController.cs | 46 | POST | `api/bridge/wise/crypto-transfer` | public async Task<IActionResult> ExecuteCryptoTransfer( |  |
| WiseBridgeController.cs | 116 | POST | `api/bridge/wise/fiat-to-crypto` | public async Task<IActionResult> ExecuteFiatToCrypto([F |  |
| WiseBridgeController.cs | 234 | POST | `api/bridge/wise/lick/authenticate` | public async Task<IActionResult> LickAuthenticate([From |  |
| WiseBridgeController.cs | 280 | POST | `api/bridge/wise/uv/visibility` | public async Task<IActionResult> UvVisibility([FromBody |  |
| WiseBridgeController.cs | 333 | POST | `api/bridge/wise/gfo/execute` | public async Task<IActionResult> GfoExecute([FromBody]  |  |
| WiseBridgeController.cs | 371 | POST | `api/bridge/wise/cross-integration/sync` | public async Task<IActionResult> CrossIntegrationSync([ |  |
| WiseBridgeController.cs | 405 | POST | `api/bridge/wise/orchestrator/execute` | public async Task<IActionResult> OrchestratorExecute([F |  |
| WisePortalController.cs | 257 | POST | `api/wise/portal/transfer/gbp` | public async Task<IActionResult> TransferGbp([FromBody] |  |
| WisePortalController.cs | 339 | POST | `api/wise/portal/transfer/eur` | public async Task<IActionResult> TransferEur([FromBody] |  |
| WisePortalController.cs | 430 | POST | `api/wise/portal/transfer` | public async Task<IActionResult> Transfer([FromBody] Wi |  |
| WisePortalController.cs | 505 | POST | `api/wise/portal/transfer/batch` | public async Task<IActionResult> BatchTransfer([FromBod |  |
| WisePortalController.cs | 599 | POST | `api/wise/portal/transfer/all-variants` | public async Task<IActionResult> TransferAllVariants([F |  |
| WisePortalController.cs | 719 | POST | `api/wise/portal/transfer/variant/{variant}` | public async Task<IActionResult> TransferVariant(string |  |
| WorldExpertController.cs | 131 | POST | `api/v1/world-expert/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| ZimbabweNostroController.cs | 112 | POST | `api/v1/zimbabwe/nostro-operations` | public async Task<IActionResult> NostroOperations([From |  |
| ZimbabweNostroController.cs | 222 | POST | `api/v1/zimbabwe/payment/cross-integration/status` | public async Task<IActionResult> GetCrossIntegrationSta | anon |
| CardIssuanceController.cs | 33 | POST | `api/v1/cards/issue` | public async Task<IActionResult> IssueCard([FromBody] I |  |
| CardIssuanceController.cs | 79 | POST | `api/v1/cards/{cardId}/activate` | public async Task<IActionResult> ActivateCard(string ca |  |
| CardIssuanceController.cs | 118 | POST | `api/v1/cards/{cardId}/suspend` | public async Task<IActionResult> SuspendCard(string car |  |
| CardIssuanceController.cs | 156 | POST | `api/v1/cards/{cardId}/unsuspend` | public async Task<IActionResult> UnsuspendCard(string c |  |
| CardIssuanceController.cs | 194 | POST | `api/v1/cards/{cardId}/close` | public async Task<IActionResult> CloseCard(string cardI |  |
| CardIssuanceController.cs | 232 | POST | `api/v1/cards/{cardId}/replace` | public async Task<IActionResult> ReplaceCard(string car |  |
| CardIssuanceController.cs | 293 | GET | `api/v1/cards/{cardId}` | public async Task<IActionResult> GetCardDetails(string  |  |
| CardIssuanceController.cs | 313 | POST | `api/v1/cards/{cardId}/freeze` | public async Task<IActionResult> FreezeCard(string card |  |
| CardStockController.cs | 35 | POST | `api/v1/card-stock/batches` | public async Task<IActionResult> RegisterCardStockBatch |  |
| CardStockController.cs | 83 | GET | `api/v1/card-stock/batches/{batchId}` | public async Task<IActionResult> GetCardStockBatch(long |  |
| CardStockController.cs | 109 | PUT | `api/v1/card-stock/batches/{batchId}/status` | public async Task<IActionResult> UpdateCardStockBatchSt |  |
| CardStockController.cs | 143 | POST | `api/v1/card-stock/batches/{batchId}/reserve` | public async Task<IActionResult> ReserveCardStockItem(l |  |
| VaultBindingController.cs | 35 | POST | `api/v1/vaults/{vaultId}/cards/{cardId}/bind` | public async Task<IActionResult> BindCardToVault(string |  |
| VaultBindingController.cs | 81 | POST | `api/v1/vaults/{vaultId}/bindings/{bindingId}/activate` | public async Task<IActionResult> ActivateVaultBinding(s |  |
| VaultBindingController.cs | 119 | POST | `api/v1/vaults/{vaultId}/bindings/{bindingId}/freeze` | public async Task<IActionResult> FreezeVaultBinding(str |  |
| VaultBindingController.cs | 159 | POST | `api/v1/vaults/{vaultId}/bindings/{bindingId}/unfreeze` | public async Task<IActionResult> UnfreezeVaultBinding(s |  |
| VaultBindingController.cs | 198 | POST | `api/v1/vaults/{vaultId}/bindings/{bindingId}/unbind` | public async Task<IActionResult> UnbindCardFromVault(st |  |
| VaultBindingController.cs | 237 | GET | `api/v1/vaults/{vaultId}/bindings/{bindingId}` | public async Task<IActionResult> GetVaultBindingStatus( |  |
| VaultBindingController.cs | 257 | PUT | `api/v1/vaults/{vaultId}/bindings/{bindingId}/spending-state` | public async Task<IActionResult> UpdateSpendingState(st |  |
| VaultBindingController.cs | 295 | POST | `api/v1/vaults/{vaultId}/bindings/{bindingId}/limits` | public async Task<IActionResult> ApplyLimitsProfile(str |  |
| VaultBindingController.cs | 332 | PUT | `api/v1/vaults/{vaultId}/bindings/{bindingId}/auto-topup` | public async Task<IActionResult> ConfigureAutoTopup(str |  |
| VirtualCardController.cs | 33 | POST | `api/v1/cards/{cardId}/virtual/create` | public async Task<IActionResult> CreateVirtualCard(stri |  |
| VirtualCardController.cs | 75 | POST | `api/v1/cards/{cardId}/virtual/{virtualMirrorId}/provision` | public async Task<IActionResult> ProvisionToWallet(stri |  |
| VirtualCardController.cs | 116 | POST | `api/v1/cards/{cardId}/virtual/{virtualMirrorId}/suspend` | public async Task<IActionResult> SuspendVirtualToken(st |  |
| VirtualCardController.cs | 154 | POST | `api/v1/cards/{cardId}/virtual/{virtualMirrorId}/reactivate` | public async Task<IActionResult> ReactivateVirtualToken |  |
| VirtualCardController.cs | 192 | POST | `api/v1/cards/{cardId}/virtual/{virtualMirrorId}/deactivate` | public async Task<IActionResult> DeactivateVirtualToken |  |
| VirtualCardController.cs | 230 | GET | `api/v1/cards/{cardId}/mirror-group` | public async Task<IActionResult> GetMirrorGroupStatus(s |  |
| NationAdminController.cs | 370 | GET | `api/nation/admin/audit/{applicationId}` | public async Task<IActionResult> GetAuditTrail(string a |  |
| NationProvisioningController.cs | 434 | POST | `api/nation/provisioning/dual-control/validate` | public async Task<IActionResult> ValidateDualControl( |  |
| CasesController.cs | 97 | POST | `cases/{id}/escalate/bank-posting` | public async Task<IActionResult> EscalateBankPosting(Gu |  |

## 2. Python Services — `services/`

Generated exhaustively from FastAPI/Flask route decorators whose route path matches payment keywords (277 rows). Money-moving vs reporting inferred from handler name/route.

| File | Line | Method | Route | Handler |
|---|---|---|---|---|
| arena\arena\app.py | 163 | GET | `/api/v1/arena/twins/{payment_id}` | twin |
| arena\arena\app.py | 184 | GET | `/api/v1/arena/twins/{payment_id}/sla` | twin_sla |
| bank-agent-node\bank_agent\app.py | 293 | GET | `/api/v1/bank/status` | status |
| bank-agent-node\bank_agent\app.py | 371 | GET | `/api/v1/bank/instructions` | list_instructions |
| bank-agent-node\bank_agent\app.py | 383 | GET | `/api/v1/bank/instructions/{instruction_id}` | instruction_status |
| bank-agent-node\bank_agent\app.py | 408 | POST | `/api/v1/bank/event` | receive_event |
| bank-agent-node\bank_agent\app.py | 476 | POST | `/api/v1/{bank_slug}/agent/ledger-event` | ingest_ledger_event |
| bank-agent-node\bank_agent\app.py | 477 | POST | `/api/v1/bank/ledger-event` | ingest_ledger_event |
| bank-node\app.py | 88 | GET | `/api/v1/banks/{bic}/readiness` | bank_readiness |
| bank-node\app.py | 116 | POST | `/api/v1/banks/{bic}/callback` | callback |
| benjii-prime\app.py | 2094 | POST | `/api/v1/chain/append` | chain_append |
| benjii-prime\app.py | 2111 | GET | `/api/v1/chain/head` | chain_head |
| benjii-prime\app.py | 2116 | GET | `/api/v1/chain/validate` | chain_validate |
| benjii-prime\app.py | 2247 | POST | `/api/v1/quest/validate-payment` | validate_payment_endpoint |
| benjii-prime\app.py | 2528 | POST | `/api/v1/runtime/release/readiness` | runtime_readiness |
| crm-portal\admin_forms.py | 55 | GET | `/api/admin-forms/korebank` | korebank_admin_forms |
| crm-portal\operational_forms.py | 525 | POST | `/api/admin-forms/requests/<uuid:request_id>/banking-review` | operation_review |
| event-compliance-monitor\eventcompliance\app.py | 212 | POST | `/api/v1/eventcompliance/reconcile` | reconcile |
| event-compliance-monitor\eventcompliance\app.py | 309 | GET | `/api/v1/eventcompliance/holds` | holds |
| fnb-agent-node\app.py | 406 | POST | `/api/v1/fnb/agent/ledger-event` | ingest_ledger_event |
| fnb-bank-node\app.py | 132 | GET | `/api/v1/fnb/bank-node/readiness` | readiness |
| fnb-bank-node\app.py | 150 | GET | `/api/v1/fnb/bank-node/descriptor` | descriptor |
| fnb-bank-node\app.py | 167 | POST | `/api/v1/fnb/bank-node/handshake` | handshake_responder |
| fnb-bank-node\app.py | 211 | POST | `/api/v1/fnb/bank-node/callback` | inbound_callback |
| fnb-edge\app.py | 146 | POST | `/auth/oauth2/token` | oauth_token_passthrough |
| fnb-qa-harness\app.py | 294 | POST | `/api/v1/qa/token` | token |
| fnb-qa-harness\app.py | 366 | POST | `/api/v1/qa/payment` | payment |
| investec-pb\app.py | 149 | GET | `/api/v1/profiles/{profile_id}/accounts/{account_id}/beneficiary-readiness` | beneficiary_readiness |
| inward-confirmation-ingestor\ici\app.py | 144 | POST | `/api/v1/inward/mt910` | ingest_mt910 |
| inward-confirmation-ingestor\ici\app.py | 151 | POST | `/api/v1/inward/mt900` | ingest_mt900 |
| inward-confirmation-ingestor\ici\app.py | 158 | POST | `/api/v1/inward/mt199` | ingest_mt199 |
| inward-confirmation-ingestor\ici\app.py | 165 | POST | `/api/v1/inward/mt299` | ingest_mt299 |
| inward-confirmation-ingestor\ici\app.py | 172 | POST | `/api/v1/inward/camt054` | ingest_camt054 |
| inward-confirmation-ingestor\ici\app.py | 179 | POST | `/api/v1/inward/pacs002` | ingest_pacs002 |
| inward-confirmation-ingestor\ici\app.py | 193 | POST | `/api/v1/inward/camt029` | ingest_camt029 |
| inward-confirmation-ingestor\ici\app.py | 200 | POST | `/api/v1/inward/camt056` | ingest_camt056 |
| inward-confirmation-ingestor\ici\app.py | 231 | POST | `/api/v1/inward/mt940` | ingest_mt940 |
| inward-confirmation-ingestor\ici\app.py | 238 | POST | `/api/v1/inward/mt942` | ingest_mt942 |
| inward-confirmation-ingestor\ici\app.py | 245 | POST | `/api/v1/inward/mt950` | ingest_mt950 |
| inward-confirmation-ingestor\ici\app.py | 252 | POST | `/api/v1/inward/camt053` | ingest_camt053 |
| inward-confirmation-ingestor\ici\app.py | 259 | POST | `/api/v1/inward/camt052` | ingest_camt052 |
| inward-confirmation-ingestor\ici\app.py | 266 | POST | `/api/v1/inward/bank-api/statement` | ingest_bank_api_statement |
| inward-confirmation-ingestor\ici\app.py | 298 | POST | `/api/v1/inward/mt012` | ingest_mt012 |
| inward-confirmation-ingestor\ici\app.py | 305 | POST | `/api/v1/inward/mt019` | ingest_mt019 |
| inward-confirmation-ingestor\ici\app.py | 317 | POST | `/api/v1/inward/gpi/poll` | gpi_poll |
| korebank-ledger\app.py | 156 | POST | `/api/v1/ledgers/accounts` | open_account |
| korebank-ledger\app.py | 174 | POST | `/api/v1/ledgers/journals` | post_journal |
| korebank-ledger\app.py | 201 | GET | `/api/v1/ledgers/{ledger_id}` | get_ledger |
| korebank-ledger\app.py | 209 | GET | `/api/v1/ledgers/{ledger_id}/accounts/{account_id}/balance` | get_balance |
| korebank-ledger\app.py | 220 | POST | `/api/v1/ledgers/{ledger_id}/accounts/{account_id}/freeze` | freeze_account |
| korebank-ledger\app.py | 238 | POST | `/api/v1/payments` | draft_payment |
| korebank-ledger\app.py | 303 | POST | `/api/v1/payments/{payment_id}/validate` | validate_payment |
| korebank-ledger\app.py | 316 | POST | `/api/v1/payments/{payment_id}/propose` | propose_payment |
| korebank-ledger\app.py | 364 | GET | `/api/v1/payments/{payment_id}` | get_payment |
| korebank-ledger\app.py | 369 | GET | `/api/v1/payments/{payment_id}/pacs008` | get_pacs008 |
| korebank-ledger\app.py | 377 | GET | `/api/v1/payments/{payment_id}/audit` | payment_audit |
| korebank-ledger\app.py | 387 | POST | `/api/v1/iso20022/validate-iban` | validate_iban |
| korebank-ledger\app.py | 392 | POST | `/api/v1/iso20022/validate-bic` | validate_bic |
| korebank-ledger\app.py | 397 | GET | `/api/v1/iso20022/uetr` | new_uetr |
| korebilling\app.py | 246 | GET | `/api/v1/subscriptions/{subscription_id}/charge-preview` | charge_preview |
| korebilling\app.py | 293 | POST | `/api/v1/invoices` | create_invoice |
| korebilling\app.py | 312 | POST | `/api/v1/invoices/{invoice_id}/lines` | add_line |
| korebilling\app.py | 327 | POST | `/api/v1/invoices/{invoice_id}/issue` | issue_invoice |
| korebilling\app.py | 334 | POST | `/api/v1/invoices/{invoice_id}/propose-charge` | propose_charge |
| korebilling\app.py | 348 | POST | `/api/v1/invoices/{invoice_id}/paid` | mark_paid |
| korebilling\app.py | 360 | POST | `/api/v1/invoices/{invoice_id}/void` | void_invoice |
| korebilling\app.py | 369 | GET | `/api/v1/invoices/{invoice_id}` | get_invoice |
| korebilling\app.py | 374 | GET | `/api/v1/invoices/{invoice_id}/audit` | invoice_audit |
| korebilling\app.py | 403 | POST | `/api/v1/credit-notes` | create_credit_note |
| korebilling\app.py | 422 | POST | `/api/v1/credit-notes/{credit_note_id}/issue` | issue_credit_note |
| korebilling\app.py | 429 | POST | `/api/v1/credit-notes/{credit_note_id}/propose-refund` | propose_refund |
| korebilling\app.py | 446 | POST | `/api/v1/credit-notes/{credit_note_id}/apply` | apply_credit_note |
| korebilling\app.py | 453 | GET | `/api/v1/credit-notes/{credit_note_id}` | get_credit_note |
| korebilling\app.py | 458 | GET | `/api/v1/credit-notes/{credit_note_id}/audit` | credit_note_audit |
| korechain-settlement\app.py | 153 | POST | `/api/v1/assets/{asset_id}/transfer` | transfer |
| korechain-settlement\app.py | 187 | GET | `/api/v1/assets/{asset_id}/balance/{holder}` | balance |
| korechain-settlement\app.py | 195 | POST | `/api/v1/swaps` | create_swap |
| korechain-settlement\app.py | 211 | POST | `/api/v1/swaps/{swap_id}/fund` | fund_leg |
| korechain-settlement\app.py | 225 | POST | `/api/v1/swaps/{swap_id}/propose-settlement` | propose_settlement |
| korechain-settlement\app.py | 246 | POST | `/api/v1/swaps/{swap_id}/cancel` | cancel_swap |
| korechain-settlement\app.py | 260 | GET | `/api/v1/swaps/{swap_id}` | get_swap |
| korechain-settlement\app.py | 265 | GET | `/api/v1/swaps/{swap_id}/audit` | swap_audit |
| korecollateral\app.py | 421 | POST | `/api/v1/margin-calls/{call_id}/propose-settlement` | propose_call_settlement |
| korecollect\app.py | 201 | POST | `/api/v1/cases/{case_id}/payment` | record_payment |
| korecustody\app.py | 290 | POST | `/api/v1/accounts/{account_id}/credit` | credit_holding |
| korecustody\app.py | 304 | POST | `/api/v1/accounts/{account_id}/propose-debit` | propose_debit |
| korecustody\app.py | 424 | POST | `/api/v1/instructions/{instruction_id}/propose-settlement` | propose_instruction_settlement |
| korefees\app.py | 290 | POST | `/api/v1/assessments/{assessment_id}/charges` | add_charge |
| korefees\app.py | 313 | POST | `/api/v1/assessments/{assessment_id}/propose-charge` | propose_charge |
| korefees\app.py | 330 | POST | `/api/v1/assessments/{assessment_id}/charged` | mark_charged |
| korefees\app.py | 416 | POST | `/api/v1/rebates/{rebate_id}/propose-payout` | propose_payout |
| korefees\app.py | 430 | POST | `/api/v1/rebates/{rebate_id}/settled` | settle_rebate |
| korefx-treasury\app.py | 236 | POST | `/api/v1/deals/{deal_id}/propose-settlement` | propose_settlement |
| koreid-platform\app.py | 343 | POST | `/api/v1/identities/{aggregate_id}/passkeys/assert` | passkey_assert |
| koreinsure\app.py | 300 | POST | `/api/v1/claims` | report_claim |
| koreinsure\app.py | 319 | POST | `/api/v1/claims/{claim_id}/reserve` | set_reserve |
| koreinsure\app.py | 329 | POST | `/api/v1/claims/{claim_id}/review` | review_claim |
| koreinsure\app.py | 336 | POST | `/api/v1/claims/{claim_id}/propose-payout` | propose_payout |
| koreinsure\app.py | 356 | POST | `/api/v1/claims/{claim_id}/deny` | deny_claim |
| koreinsure\app.py | 363 | POST | `/api/v1/claims/{claim_id}/close` | close_claim |
| koreinsure\app.py | 370 | GET | `/api/v1/claims/{claim_id}` | get_claim |
| koreinsure\app.py | 375 | GET | `/api/v1/claims/{claim_id}/audit` | claim_audit |
| koreiso\app.py | 289 | POST | `/api/v1/beneficiary/assess` | assess_beneficiary |
| koreiso\app.py | 295 | POST | `/api/v1/uetr/generate` | generate_uetr |
| koreiso\app.py | 300 | POST | `/api/v1/uetr` | register_uetr |
| koreiso\app.py | 313 | POST | `/api/v1/uetr/{uetr}/track` | track_uetr |
| koreiso\app.py | 320 | GET | `/api/v1/uetr/{uetr}` | get_uetr |
| koreiso\app.py | 325 | GET | `/api/v1/uetr` | search_uetr |
| koreiso\app.py | 336 | GET | `/api/v1/rails` | list_rails |
| koreiso\app.py | 342 | GET | `/api/v1/rails/{rail_id}` | get_rail |
| koreiso\app.py | 393 | POST | `/api/v1/rails/{rail_id}/health` | report_health |
| koreiso\app.py | 400 | GET | `/api/v1/rails/{rail_id}/availability` | rail_availability |
| koreiso\app.py | 412 | POST | `/api/v1/bank-apis` | register_bank_api |
| koreiso\app.py | 425 | GET | `/api/v1/bank-apis` | list_bank_apis |
| koreiso\app.py | 431 | POST | `/api/v1/bank-apis/{bank_id}/prepare-initiation` | prepare_initiation |
| korelend-platform\app.py | 161 | POST | `/api/v1/deposits` | open_deposit |
| korelend-platform\app.py | 181 | POST | `/api/v1/deposits/{deposit_id}/accrue` | accrue_deposit |
| korelend-platform\app.py | 200 | POST | `/api/v1/deposits/{deposit_id}/mature` | mature_deposit |
| korelend-platform\app.py | 228 | POST | `/api/v1/deposits/{deposit_id}/close` | close_deposit |
| korelend-platform\app.py | 245 | GET | `/api/v1/deposits/{deposit_id}` | get_deposit |
| korelend-platform\app.py | 250 | GET | `/api/v1/deposits/{deposit_id}/audit` | deposit_audit |
| korelend-platform\app.py | 337 | POST | `/api/v1/loans/{loan_id}/propose-disbursement` | propose_disbursement |
| korelimit\app.py | 224 | POST | `/api/v1/limits/{limit_id}/repay` | repay_limit |
| korelimit\app.py | 384 | POST | `/api/v1/breaches` | open_breach |
| korelimit\app.py | 403 | POST | `/api/v1/breaches/{breach_id}/acknowledge` | acknowledge_breach |
| korelimit\app.py | 415 | POST | `/api/v1/breaches/{breach_id}/propose-remediation` | propose_remediation |
| korelimit\app.py | 432 | POST | `/api/v1/breaches/{breach_id}/resolve` | resolve_breach |
| korelimit\app.py | 444 | GET | `/api/v1/breaches/{breach_id}` | get_breach |
| korelimit\app.py | 449 | GET | `/api/v1/breaches/{breach_id}/audit` | breach_audit |
| koreliquidity-intel\app.py | 221 | POST | `/api/v1/funding/assess` | funding_assess |
| koreone-chip\app.py | 294 | POST | `/api/v1/chips/{chip_id}/applets/{aid}/payment/hsm-keys` | bind_payment_keys |
| koreone-chip\app.py | 302 | POST | `/api/v1/util/payment-key-references` | payment_key_references |
| koreone-chip\app.py | 389 | POST | `/api/v1/chips/{chip_id}/attest` | attest_chip |
| koreone-chip\app.py | 440 | POST | `/api/v1/util/tokenize` | util_tokenize |
| korepay\app.py | 237 | POST | `/api/v1/payments` | initiate_payment |
| korepay\app.py | 326 | POST | `/api/v1/payments/{payment_id}/validate` | validate_payment |
| korepay\app.py | 333 | POST | `/api/v1/payments/{payment_id}/approve` | approve_payment |
| korepay\app.py | 342 | POST | `/api/v1/payments/{payment_id}/propose-settlement` | propose_payment_settlement |
| korepay\app.py | 359 | POST | `/api/v1/payments/{payment_id}/settled` | settle_payment |
| korepay\app.py | 372 | POST | `/api/v1/payments/{payment_id}/return` | return_payment |
| korepay\app.py | 385 | POST | `/api/v1/payments/{payment_id}/cancel` | cancel_payment |
| korepay\app.py | 394 | GET | `/api/v1/payments/{payment_id}` | get_payment |
| korepay\app.py | 399 | GET | `/api/v1/payments/{payment_id}/audit` | payment_audit |
| korepay\app.py | 575 | POST | `/api/v1/mandates/{mandate_id}/propose-collection` | propose_collection |
| korerecon\app.py | 228 | POST | `/api/v1/reconciliations` | create_recon |
| korerecon\app.py | 244 | POST | `/api/v1/reconciliations/{recon_id}/internal` | add_internal |
| korerecon\app.py | 259 | POST | `/api/v1/reconciliations/{recon_id}/external` | add_external |
| korerecon\app.py | 274 | POST | `/api/v1/reconciliations/{recon_id}/run` | run_recon |
| korerecon\app.py | 281 | GET | `/api/v1/reconciliations/{recon_id}` | get_recon |
| korerecon\app.py | 286 | GET | `/api/v1/reconciliations/{recon_id}/audit` | recon_audit |
| korerecon-ops\app.py | 314 | POST | `/api/v1/reconcile` | reconcile |
| koresettle\app.py | 457 | POST | `/api/v1/settlements` | initiate |
| koresettle\app.py | 504 | POST | `/api/v1/settlements/gated` | initiate_gated |
| koresettle\app.py | 563 | GET | `/api/v1/settlements` | list_settlements |
| koresettle\app.py | 569 | GET | `/api/v1/settlements/{sid}` | get_settlement |
| koresettle\app.py | 574 | POST | `/api/v1/settlements/{sid}/clear` | clear |
| koresettle\app.py | 579 | POST | `/api/v1/settlements/{sid}/reserve` | reserve |
| koresettle\app.py | 586 | POST | `/api/v1/settlements/{sid}/release` | release |
| koresettle\app.py | 599 | POST | `/api/v1/settlements/{sid}/settle` | settle |
| koresettle\app.py | 613 | POST | `/api/v1/settlements/{sid}/reconcile` | reconcile |
| koresettle\app.py | 620 | POST | `/api/v1/settlements/{sid}/finalize` | finalize |
| koresettle\app.py | 637 | POST | `/api/v1/settlements/{sid}/cancel` | cancel |
| koresettle\app.py | 642 | POST | `/api/v1/settlements/{sid}/reject` | reject |
| koresettle\app.py | 647 | GET | `/api/v1/settlements/{sid}/chain` | verify_chain |
| koresettle\app.py | 659 | GET | `/api/v1/settlements/{sid}/certificate` | get_certificate |
| koresettle\app.py | 679 | POST | `/api/v1/queue/{sid}/hold` | hold |
| koresettle\app.py | 694 | POST | `/api/v1/settlements/{sid}/split` | split |
| koresettle\app.py | 707 | POST | `/api/v1/funding/optimize` | optimize |
| koresettle\app.py | 741 | GET | `/api/v1/settlements/{sid}/sla` | evaluate_sla |
| koreshadow\app.py | 143 | POST | `/api/v1/q1/settlement-batch` | q1_settlement_batch |
| koreshadow\app.py | 150 | POST | `/api/v1/q2/release-projection` | q2_release_projection |
| koreshadow\app.py | 167 | POST | `/api/v1/q5/rail-cutoff` | q5_rail_cutoff |
| koreshadow\app.py | 196 | POST | `/api/v1/q9/funding-rollup` | q9_funding_rollup |
| koretax\app.py | 417 | POST | `/api/v1/certificates/{certificate_id}/propose-remittance` | propose_remittance |
| koretax\app.py | 434 | POST | `/api/v1/certificates/{certificate_id}/remitted` | mark_remitted |
| koretradex-platform\app.py | 283 | POST | `/api/v1/letters-of-credit` | draft_lc |
| koretradex-platform\app.py | 302 | POST | `/api/v1/letters-of-credit/{lc_id}/issue` | issue_lc |
| koretradex-platform\app.py | 315 | POST | `/api/v1/letters-of-credit/{lc_id}/present` | present_documents |
| koretradex-platform\app.py | 335 | POST | `/api/v1/letters-of-credit/{lc_id}/examine` | examine_lc |
| koretradex-platform\app.py | 350 | POST | `/api/v1/letters-of-credit/{lc_id}/propose-payment` | propose_lc_payment |
| koretradex-platform\app.py | 367 | POST | `/api/v1/letters-of-credit/{lc_id}/reject` | reject_lc |
| koretradex-platform\app.py | 380 | POST | `/api/v1/letters-of-credit/{lc_id}/cancel` | cancel_lc |
| koretradex-platform\app.py | 394 | GET | `/api/v1/letters-of-credit/{lc_id}` | get_lc |
| koretradex-platform\app.py | 399 | GET | `/api/v1/letters-of-credit/{lc_id}/audit` | lc_audit |
| koretradex-platform\app.py | 409 | POST | `/api/v1/invoices` | register_invoice |
| koretradex-platform\app.py | 424 | POST | `/api/v1/invoices/{invoice_id}/verify` | verify_invoice |
| koretradex-platform\app.py | 437 | POST | `/api/v1/invoices/{invoice_id}/propose-finance` | propose_invoice_finance |
| koretradex-platform\app.py | 458 | POST | `/api/v1/invoices/{invoice_id}/propose-settlement` | propose_invoice_settlement |
| koretradex-platform\app.py | 474 | POST | `/api/v1/invoices/{invoice_id}/dispute` | dispute_invoice |
| koretradex-platform\app.py | 488 | POST | `/api/v1/invoices/{invoice_id}/write-off` | write_off_invoice |
| koretradex-platform\app.py | 502 | GET | `/api/v1/invoices/{invoice_id}` | get_invoice |
| koretradex-platform\app.py | 507 | GET | `/api/v1/invoices/{invoice_id}/audit` | invoice_audit |
| koretradex-platform\app.py | 629 | GET | `/api/v1/letters-of-credit` | list_letters_of_credit |
| koretradex-platform\app.py | 635 | GET | `/api/v1/invoices` | list_invoices |
| koretreasury\app.py | 131 | GET | `/api/v1/treasury-mirror/snapshot` | treasury_mirror_snapshot |
| koretreasury\app.py | 138 | GET | `/api/v1/korenet/treasury/snapshot` | treasury_snapshot_compatibility |
| koretreasury\app.py | 233 | POST | `/api/v1/accounts/{account_id}/credit` | credit_account |
| koretreasury\app.py | 247 | POST | `/api/v1/accounts/{account_id}/debit` | debit_account |
| koretreasury\app.py | 451 | POST | `/api/v1/sweeps/{sweep_id}/propose-settlement` | propose_settlement |
| koretreasury\app.py | 464 | POST | `/api/v1/sweeps/{sweep_id}/settled` | mark_settled |
| koretreasury-foundation\app.py | 313 | POST | `/api/v1/reserves/{pool_id}/allocate` | allocate |
| koretreasury-foundation\app.py | 318 | POST | `/api/v1/reserves/{pool_id}/release` | release |
| koretreasury-foundation\app.py | 324 | POST | `/api/v1/funding/plan` | funding_plan |
| koretreasury-foundation\app.py | 343 | POST | `/api/v1/funding/plan-entity` | funding_plan_entity |
| koretreasury-foundation\app.py | 354 | GET | `/api/v1/funding/order` | funding_order |
| life-os\app.py | 275 | POST | `/api/v1/ledger/mint` | ledger_mint |
| life-os\app.py | 290 | POST | `/api/v1/ledger/transfer` | ledger_transfer |
| life-os\app.py | 303 | GET | `/api/v1/ledger/balance/{account}` | ledger_balance |
| life-os\app.py | 308 | GET | `/api/v1/ledger/supply` | ledger_supply |
| life-os\app.py | 317 | GET | `/api/v1/ledger/validate` | ledger_validate |
| life-os\app.py | 327 | POST | `/api/v1/wallet` | create_wallet |
| life-os\app.py | 340 | POST | `/api/v1/wallet/transfer` | wallet_transfer |
| life-os\app.py | 789 | POST | `/api/v1/conditional/release` | conditional_release |
| life-os\app.py | 811 | POST | `/api/v1/credit/open` | credit_open |
| life-os\app.py | 826 | POST | `/api/v1/credit/repay` | credit_repay |
| life-os\app.py | 836 | GET | `/api/v1/credit/{loan_id}` | credit_get |
| life-os\app.py | 977 | POST | `/api/v1/reserves/attest` | reserves_attest |
| mt910-force-api\main.py | 463 | POST | `/api/v1/mt910/force` | force_mt910_confirmation |
| mt910-force-api\main.py | 504 | POST | `/api/v1/settlement/force-credit` | force_credit_settlement |
| mt910-force-api\main.py | 569 | POST | `/api/v1/settlement/credit-to-beneficiary-ledger` | credit_to_beneficiary_ledger |
| mt910-force-api\main.py | 620 | POST | `/v1/escrow/release` | release_escrow |
| omega10\settlement-intelligence\app.py | 243 | GET | `/api/v1/sie/reconciliation` | get_reconciliation |
| omega10\settlement-intelligence\app.py | 340 | GET | `/api/v1/sie/settlement/{settlement_id}/history` | get_settlement_history |
| omega10\treasury-os\app.py | 193 | GET | `/api/v1/tos/funding-gaps` | get_funding_gaps |
| omega20\release-intelligence\rel\app.py | 138 | POST | `/api/v1/releasetrain/analyze` | analyze |
| omega20\release-intelligence\rel\app.py | 169 | GET | `/api/v1/releasetrain/report` | report_from_upstream |
| omega20\release-intelligence\rel\app.py | 187 | POST | `/api/v1/releasetrain/score` | score |
| omega20\release-intelligence\rel\app.py | 203 | POST | `/api/v1/releasetrain/collisions` | collisions |
| omega20\supplychain-intelligence\sci\app.py | 133 | POST | `/api/v1/supplychain/analyze` | analyze |
| omega20\supplychain-intelligence\sci\app.py | 157 | GET | `/api/v1/supplychain/report` | report_from_upstream |
| omega20\supplychain-intelligence\sci\app.py | 175 | POST | `/api/v1/supplychain/components` | components |
| omega20\supplychain-intelligence\sci\app.py | 191 | POST | `/api/v1/supplychain/sbom-diff` | sbom_diff |
| omega20\treasury-efficiency-intelligence\tei\app.py | 137 | POST | `/api/v1/treasuryefficiency/analyze` | analyze |
| omega20\treasury-efficiency-intelligence\tei\app.py | 163 | GET | `/api/v1/treasuryefficiency/report` | report_from_upstream |
| omega20\treasury-efficiency-intelligence\tei\app.py | 181 | POST | `/api/v1/treasuryefficiency/accounts` | accounts |
| omega20\treasury-efficiency-intelligence\tei\app.py | 197 | POST | `/api/v1/treasuryefficiency/corridors` | corridors |
| omega30\settlement-risk-intelligence\setrisk\app.py | 131 | POST | `/api/v1/settlement-risk/analyze` | analyze |
| omega30\settlement-risk-intelligence\setrisk\app.py | 159 | GET | `/api/v1/settlement-risk/report` | report_from_upstream |
| omega30\settlement-risk-intelligence\setrisk\app.py | 177 | POST | `/api/v1/settlement-risk/obligations` | obligations |
| payment-confirmation-fabric\pcf\app.py | 193 | GET | `/payments/{payment_id}/convergence` | convergence |
| payment-confirmation-fabric\pcf\app.py | 198 | GET | `/payments/{payment_id}/finality-vector` | finality_vector |
| payment-confirmation-fabric\pcf\app.py | 203 | GET | `/payments/{payment_id}/twin` | twin |
| payment-confirmation-fabric\pcf\app.py | 241 | GET | `/payments/{payment_id}/confirmation` | confirmation |
| payment-confirmation-fabric\pcf\app.py | 271 | GET | `/payments/{payment_id}/source-proof` | source_proof |
| payment-confirmation-fabric\pcf\app.py | 276 | GET | `/payments/{payment_id}/nostro` | nostro_dim |
| payment-confirmation-fabric\pcf\app.py | 281 | GET | `/payments/{payment_id}/nostro-expectation` | nostro_expectation |
| payment-confirmation-fabric\pcf\app.py | 303 | GET | `/nostro/expectations` | nostro_expectations |
| payment-confirmation-fabric\pcf\app.py | 355 | GET | `/payments/{payment_id}/destination-proof` | destination_proof |
| payment-confirmation-fabric\pcf\app.py | 360 | GET | `/payments/{payment_id}/reconciliation` | reconciliation |
| payment-confirmation-fabric\pcf\app.py | 365 | GET | `/payments/{payment_id}/evidence` | evidence |
| payment-confirmation-fabric\pcf\ledger_api.py | 368 | POST | `/ledger/events` | ingest_events |
| payment-confirmation-fabric\pcf\ledger_api.py | 379 | POST | `/ledger/statements/swift` | ingest_swift |
| payment-confirmation-fabric\pcf\ledger_api.py | 396 | GET | `/ledger/events` | list_events |
| payment-confirmation-fabric\pcf\ledger_api.py | 414 | GET | `/ledger/events/{event_id}/lineage` | event_lineage |
| payment-confirmation-fabric\pcf\ledger_api.py | 422 | GET | `/ledger/truth` | ledger_truth |
| payment-confirmation-fabric\pcf\ledger_api.py | 442 | GET | `/payments/{payment_id}/ledger-truth` | payment_ledger_truth |
| payment-confirmation-fabric\pcf\ledger_api.py | 459 | POST | `/ledger/reconcile` | reconcile |
| payment-confirmation-fabric\pcf\ledger_api.py | 512 | GET | `/ledger/discrepancies` | list_discrepancies |
| payment-confirmation-fabric\pcf\ledger_api.py | 520 | POST | `/ledger/discrepancies/{discrepancy_id}/resolve` | resolve_discrepancy |
| payment-confirmation-fabric\pcf\ledger_api.py | 540 | POST | `/nostro/positions/reconcile` | nostro_position |
| payment-confirmation-fabric\pcf\ledger_api.py | 585 | GET | `/ledger/sources` | ledger_sources |
| payment-confirmation-fabric\pcf\ledger_api.py | 590 | GET | `/ledger/topics` | ledger_topics |
| payment-confirmation-fabric\pcf\ledger_api.py | 599 | POST | `/ledger/outbox/flush` | flush_outbox |
| payment-confirmation-reconciler\pcr\app.py | 133 | POST | `/api/v1/confirmations/reconcile` | run_reconcile |
| payment-confirmation-reconciler\pcr\app.py | 158 | POST | `/api/v1/confirmations/reconcile/historical` | reconcile_historical |
| payment-confirmation-reconciler\pcr\app.py | 250 | GET | `/api/v1/confirmations/status/{uetr}` | confirmation_status |
| quantum-v13-router\main.py | 270 | GET | `/api/v13/banks` | list_banks |
| quantum-v13-router\main.py | 279 | GET | `/api/v13/banks/{swift}` | get_bank |
| quantum-v13-router\main.py | 327 | POST | `/api/v13/settle` | settle |
| quest-console\app.py | 320 | POST | `/api/settlement-slip` | api_settlement_slip |
| sovereignbridge\main.py | 303 | POST | `/api/v1/bridge/transfer` | initiate_bridge_transfer |
| sovereignbridge\main.py | 496 | GET | `/api/v1/bridge/status/{transfer_id}` | get_bridge_status |
| sovereignbridge\main.py | 522 | GET | `/api/v1/bridge/supported-chains` | supported_chains |
| swift-gpi-oracle\app.py | 234 | GET | `/api/gpi/search/{key:path}` | gpi_search |
| swift-gpi-oracle\app.py | 373 | GET | `/api/gpi/status/{uetr:path}` | gpi_status |
| treasury-assert\main.py | 377 | POST | `/api/v1/treasury/assert` | assert_balance |
| treasury-assert\main.py | 423 | POST | `/api/v1/treasury/override` | treasury_override |
| treasury-assert\main.py | 470 | GET | `/api/v1/treasury/positions` | get_positions |

---

## 3. GAP List — endpoints that can promote internal state into "beneficiary credited" / "completed" claims

Ordered by severity. "Promote" = converts an internal ledger credit, vault delivery, escrow posting, or rail-ack/finality signal into a beneficiary-credit / completed / settled claim **without** authenticated `BENEFICIARY_CREDIT`/`END_TO_END` evidence per `payment_truth.py` + `PaymentTruthControls.cs`.

### GAP-1 — CRITICAL: hard-coded terminal statuses on unauthenticated stub endpoints

| Surface | File:Line | Issue |
|---|---|---|
| `POST {paymentId}/confirm` → `status:"CONFIRMED"` | `KorePayController.cs:64-65` | Returns CONFIRMED with no rail/ledger check at all; GET `{paymentId}` returns PROCESSING unconditionally (line 53-54). Pure stub that fabricates a payment lifecycle. |
| `POST initiate` → `status:"INITIATED"` w/ fabricated `KPAY-` id | `KorePayController.cs:39-42` | No persistence, no beneficiary validation. |
| `POST batch` → `status:"PROCESSING"` | `KorePayController.cs:96-99` | Batch claims accepted with no downstream evidence. |
| `GET rampId` → `status:"COMPLETED"` | `OnOffRampController.cs:73` | On/off-ramp "transaction" reports COMPLETED unconditionally. |
| `ReleaseLock` → `status:"RELEASED"` | `PayLockXController.cs:51` | Lock release claims RELEASED with no settlement evidence. |
| `POST convert` → `status:"COMPLETED"`, computed `toAmount` | `FXController.cs:40` | FX conversion claims COMPLETED and invents an exchange rate (0.055) and fee — money-adjacent claim with fabricated economics. |
| `POST transfer` (blockchain) → `status:"CONFIRMED"`/`"COMPLETED"` | `CryptoController.cs:102,153` | Crypto transfer status hard-coded CONFIRMED/COMPLETED. |
| `Status { get; set; } = "COMPLETED"` default | `VisaDirectCardFundingController.cs:974` | Card-funding DTO defaults every record to COMPLETED — any serialization leaks a completed claim. |
| `Status = "COMPLETED"` / `"POSTED"` on internal objects | `TreasuryBookingController.cs:79,158,196`; `TokenController.cs:128`; `StablecoinApiController.cs:105`; `FlashLoanController.cs:135`; `KmaController.cs:109,181`; `QuestController.cs:92`; `HummingbirdController.cs:79,146-147`; `GlobalMeshController.cs:97`; `KoreTunnelController.cs:132,170,207,246`; `Parallel10/30ExecutionController.cs:376`; `TreasuryCryptoController.cs:296,303,360`; `BondsExtendedController.cs:258` (`"PAID"`) | Internal state objects initialized/returned as COMPLETED/POSTED/PAID/DELIVERED without external evidence. |
| `coreStatus = "POSTED"` | `ApoController.cs:63,98` | APO records assert POSTED state. |
| `POST settlement/initiate` → `status:"Initiated"`, `settlement/finalize` → `"Finalized"` | `KoreChainController.cs:391-476` | Chain "finalize" sets status Finalized on internal record; no external finality proof (only hash anchoring). |
| `POST atomicswap/complete|refund` → `"Completed"`/`"Refunded"` | `KoreChainController.cs:567-647` | Atomic-swap completion asserted internally. |
| `chainState = "CONFIRMED"` | `KoreChainController.cs:183` | Verify endpoint reports CONFIRMED based on internal hash check. |

### GAP-2 — CRITICAL: GL-post / settle flags flipped by caller-supplied or unverified "confirmedByBank"

| Surface | File:Line | Issue |
|---|---|---|
| `POST api/settlement/postToCustomerAndGL` | `TransferExecutionController.cs:~240-283` (route moved here from `SettlementController.cs:135-206`) | Sets `txn.GlPosted = confirmedByBank` and `Status="POSTED"`; `confirmedByBank` is derived from request/context, not an authenticated bank posting. Comment at `LedgerController.cs:461` admits "This wrote GlPosted/POSTED and reported apoState=SPENDABLE with no bank" evidence. |
| `POST {settlementId}/settle` → `Status="SETTLED"`, `SettledAt=now`, `creditedAt=now` | `TransferExecutionController.cs:329-343` | Marks SETTLED + CREDITED timestamp on internal flag; gpiStatus ACCC only when `bankConfirmed && SettledAt` — but `bankConfirmed` provenance is request-scoped. Stage list (lines 389-392) shows CREDITED COMPLETE gated only on `bankConfirmed && SettledAt.HasValue` — both internally settable. |
| `POST update-status` writes `GlPosted`/`Posted` | `LedgerController.cs:235` | Caller can set posted flag directly on settlement transaction. |
| `POST ledger/force-post`, `ledger/force-merge`, `settlement/force-settle`, `confirmation/force-confirm`, `acknowledgment/force-ack`, `reconciliation/force-reconcile`, `visibility/force-visible`, `broadcast/force-broadcast`, `payments/promote-to-live` | `GfoForcedOperationsController.cs:243-591+` | Explicit force-* endpoints mutate GlPosted/settled/ack/visibility state. `force-settle` does validate amount/currency/beneficiary/approval (lines 532-591 — good), but `ledger/force-post` (302), `confirmation/force-confirm` (374), `acknowledgment/force-ack` (357, `ackStatus="POSITIVE"`), `broadcast/force-broadcast` (391, `status="DELIVERED"`), `payments/promote-to-live` (243, `status="LIVE"`, `ullBroadcast="COMPLETED"`) promote internal records to terminal/visible states. |
| `POST api/settlement/complete` → `SettlementCompletionService.CompleteAsync` | `SettlementController.cs:71-76` | Completes settlement via service; completeness semantics not evidence-bound (service not shown to require BENEFICIARY_CREDIT). |
| `POST /api/ledger/reconcile` → `status:"reconciled"` | `SettlementController.cs:216-246` | Marks settlement reconciled via `_reconciliationService` — internal reconcile, not rail evidence. |
| `POST /api/vault/rebind` | `SettlementController.cs:269-305` | Rebinds vault after settlement — vault-delivery side effect on internal settle. |
| `POST api/universal-settlement/initiate` → `Status="PENDING_SETTLEMENT"` | `PaymentOpsController.cs:34-167` | Creates settlement record; downstream completion path unverified. |
| `POST api/v1/workflows/kip-resync` → `Status="KIP_RESYNC_QUEUED"` | `PaymentOpsController.cs:188-283` | Queues resync of settled-but-unposted items (acknowledges GlPosted/SettledAt as separate states). |
| `POST settlement` (PaymentExecution) | `PaymentExecutionController.cs:176-197` | Returns whatever `_transferHandler.GetTransferStatusAsync` reports; settlement itself is a no-op status echo — but upstream status may itself be a promoted claim. |
| `POST execute` → `status:"ACCEPTED"` | `PaymentExecutionController.cs:67-101` | Payment acceptance; downstream claims depend on TransferHandler. |
| `POST process-payment` | `PaymentGatewayController.cs:91` | Payment gateway processing; status propagation unverified. |
| `POST api/banking/transfers`, `banking/transfers` | `CoreLedgerAccountsController.BankingBff.cs:803-804` | BFF transfer initiation into core ledger. |

### GAP-3 — HIGH: rail-submit endpoints that return SETTLED/DELIVERED from internal posting

| Surface | File:Line | Issue |
|---|---|---|
| `POST api/v1/abnamro/payment/submit` + `/status` | `InternationalRailsController.cs:270-278, ~250` | When ABN AMRO credentials absent → fail-closed 503 NOT_CONFIGURED (good). **But** status path returns `status="SETTLED"` (line 250) after only internal posting — rail settlement claimed without pacs.002/MT910 evidence. Same pattern risk for Wise (`:71-93`) and Revolut (`:107-116`) submit/status pairs — verify each status maps only to real rail callbacks. |
| `POST api/v1/settlement/execute` | `SettlementMxUllOmniFinalController.cs:116` | Executes settlement; derives display status `SETTLED`/`POSTED` from `SettledAt`/`GlPosted` flags (lines 146-147, 217-218) — internal flags, not evidence classes. |
| `POST settlement` (UniversalSettlement) → MT103/pacs.008 generation | `UniversalSettlementController.cs:56-191` | Generates SWIFT MT103 + pacs.008 XML and returns settlement result — rail message created, but "settlement" semantics = instruction sent, not rail-settled. |
| `POST api/v1/mx/pacs008/generate` | `SettlementMxUllOmniFinalController.cs:380` | pacs.008 generation — message creation ≠ rail settlement. |
| `POST dpe/process-bank-ack`, `process-mt103`, `process-fedwire`, `process-sepa`, `process-target2`, `generate-posting-demand`, `generate-synthetic-mt910` | `SettlementAuthorityController.cs:72-416` | **Synthetic MT910 generation** (line 374) can fabricate credit evidence; `usa/assert-finality/{eventId}` (1194), `usa/treasury-booking` (1152), `usa/withdrawal-ready` (1110) assert finality/booking/withdrawal-readiness — check whether these write SettlementFactKind.BeneficiaryCredit without real bank evidence. `blem/*`, `repg/*`, `escalation/*`, `frn/*`, `ras/*` are evidence-pack generators (report). |
| `POST postpaymentreport` | `EscrowSettlementController.cs:240` | Post-payment report ingestion — check whether it feeds beneficiary-credit facts. |
| `POST settlement/release/{escrowId}` | `EscrowSettlementController.cs:113-143` | Multisig release **does** require verified posting acceptance (digest + bank id) — good gate; but release itself is escrow posting, must not be reported as beneficiary credit downstream. |
| `POST settlement/portal/{escrowId}` | `EscrowSettlementController.cs:144-168` | `fundsVisible`/`spendable` flags set client-portal visibility — visibility ≠ credit. |
| `POST settlement/sign-off`, `settlement/rollback`, `settlement/initiate`, `gfo/execute`, `orchestrator/execute`, `lick/authenticate`, `uv/visibility` | `EscrowSettlementController.cs:35-385` | Escrow lifecycle; sign-off anonymous (`[AllowAnonymous]` at 169) — verify it cannot assert completion. |
| `POST escrows/orchestrate`, `lick/orchestrate`, `execute`, `genesis/phase6/execute` | `OmniversalSettlementController.cs:167-237` | Executes `_atomicSettlementService` then orchestrator — atomic settlement initiation; result status semantics need evidence binding. |
| `POST settlement/initiate`, `real-time`, `multi-party`, `{id}/finalize`, `reconcile` | `KoreSettlementController.cs:45-191` | `finalize` (96-117) explicitly comments "never asserts finality" and returns service-reported status — GOOD pattern; `real-time` returns service status + blockchainTxHash — verify service evidence. |
| `POST settlement` (bank bridge) force-posting | `BankBridgeController.cs` (~1791 per prior grep) | Force-posting path flagged in earlier audit — verify gate. |

### GAP-4 — HIGH: posting/credit services that write ledger entries callable via API

| Surface | File:Line | Issue |
|---|---|---|
| `POST apply` → `status:"POSTED"` | `PostingController.cs:43-106` | Applies posting to vault/ledger and reports POSTED — internal posting, must not surface as beneficiary credit. |
| `POST booking-post-query` (`PostingType="RELEASED_TO_BENEFICIARY_LEDGER"`) | `TreasuryBookingController.cs:42-102` | Booking query that can assert RELEASED_TO_BENEFICIARY_LEDGER posting type — naming itself conflates internal booking with beneficiary-ledger release. |
| `POST vault-to-account-transfer` → `Status="COMPLETED"` | `TreasuryBookingController.cs:133-196` | Vault→account transfer claims COMPLETED on internal record. |
| `POST deposit`, `deposits/bulk` → `Status="processing"` | `CoreLedgerDepositController.cs:91-204` | Deposit intake; status default `"CONFIRMED"` on DTO (line 403) risks confirmed-claim leakage. |
| `POST fabric/execute`, `uv/transition`, `transaction-store/query`, `fleet/route/confirm` | `InternalFabricController.cs:34-111` | Internal fabric execution bus — can trigger downstream settlement side-effects; audit callers. |
| `POST sync-all` → `coreLedgerState="POSTED"`, `status="SYNCED"` | `LedgerController.cs:477-501` | Bulk sync marks core-ledger POSTED — internal sync state reported as posted. |
| `POST generate-anchor`, `persist-anchor` | `LedgerController.cs:128-160` | Anchor persistence — evidence-adjacent; verify anchors are hash-only, not credit claims. |
| `POST post` | `LedgerController.cs:454-461` | Comment admits prior version "wrote GlPosted/POSTED and reported apoState=SPENDABLE with no bank" — verify current body actually blocks this. |
| `GET balance` sums `GlPosted` txns as spendable | `LedgerController.cs:507-543` | Balance derived from internal GlPosted flag — spendable balance = promoted internal credit. |
| `GET transactions` exposes `bank_visible=GlPosted`, `apoState` | `LedgerController.cs:57-102` | Reporting maps internal flag → bank_visible/APO spendable vocabulary. |
| `GET pending_for_post`, `PostToCustomerAndGL` `[NonAction]` | `SettlementController.cs:85-206` | Pending-for-post queue + dead posting action (DI-broken per comment line 135-136). |

### GAP-5 — MEDIUM: visibility/monitor/report surfaces that echo promoted states

| Surface | File:Line | Issue |
|---|---|---|
| `GET {koreId}/status` | `PostSettlementController.cs` (~line 240+) | Returns hard-coded `currentState="INITIATED"`, `rail="SWIFT"`, zeroed amounts — simulated (`persisted:false, simulated:true` pattern also in `ingest/settlement-confirmation` ~line 110 and `ingest/posting-visibility` ~line 160, both `[AllowAnonymous]`). Ingest endpoints accept settlement-confirmation/posting-visibility claims anonymously and run `ClassifyPaymentAsync` — verify classification cannot flip payment to settled/visible on unauthenticated input. |
| `GET post-credit-pending` queue | `PostSettlementController.cs` (~line 260+) | Queue of settled-but-unposted items — relies on GlPosted/SettledAt flags (GAP-2 source). |
| `GET visibilityState = "POSTED"/"SETTLED"` | `PostSettlementController.cs:513-516` | Derives SETTLED from internal flags for visibility reporting. |
| `GET status` stage list CREDITED | `TransferExecutionController.cs:389-392` | CREDITED stage COMPLETE gated on `bankConfirmed && SettledAt` — see GAP-2. |
| `GET coreLedger = { status:"POSTED", verified:true }` | `VisibilityController.cs:271` | Visibility API hard-codes verified POSTED. |
| `GET InstructionState = GlPosted ? "POSTED"` | `HistoricalOpsController.cs:105` | Historical ops reports POSTED from flag. |
| `GET settled = rows.Where(status=="SETTLED"…)` | `V1OperationalSummaryController.cs:88` | Operational summary counts promoted states. |
| `GET status` lists `SETTLED_CONFIRMED`, `FINAL_SETTLED`, `COMPLETED` as settled classes | `PaymentRecoveryController.cs:30-72` | Recovery treats internally-settled strings as recovered/settled. |
| `SettlementCallbacksController.RtnEvidence.cs:308` | `Assert(BankTruthView.ExternalRailEvidence, "SETTLED")` | Callback asserts ExternalRailEvidence=SETTLED — verify evidence actually external (name suggests yes; confirm no synthetic path). |
| `GET /api/v1/payments/settled` etc. | `GfoForcedOperationsController.cs:141-180` | Payment-state listing by internal status strings. |
| `GET status/{submissionId}`, `state` | `PasaBridgeController.cs:85-116` | PASA bridge status — rail-side? verify. |
| `POST /api/v1/{bank_slug}/agent/ledger-event`, `/api/v1/bank/ledger-event`, `/api/v1/bank/event` | `services/bank-agent-node/bank_agent/app.py:408,476-477` | Ingests ledger events into bank-agent state — feeding rail-settlement facts; verify evidence authentication before promotion. |

### GAP-6 — Python services: mostly truth-aware, residual risks

| Surface | File:Line | Issue |
|---|---|---|
| `POST /api/v1/mt910/force` | `services/mt910-force-api/main.py:463` | **Force-MT910**: fabricates an MT910 credit advice. Mitigations present: `pt_require_durable_decision` (line 112), `_blocked` fail-closed (282-303), `_gated_execute` (303), beneficiary fingerprint checks. Still the single most dangerous surface — an MT910 is rail credit evidence; confirm durable decision requires human/authenticated attestation and that downstream consumers treat it as RAIL_SETTLEMENT not BENEFICIARY_CREDIT. |
| `POST /api/v1/settlement/force-credit` | `mt910-force-api/main.py:504` | Force settlement credit — same gating; verify it cannot emit beneficiary_credited. |
| `POST /api/v1/settlement/credit-to-beneficiary-ledger` | `mt910-force-api/main.py:569` | Calls `_post_to_beneficiary_ledger` (217) + `_fetch_credit_evidence` (247) — name claims beneficiary-ledger credit; verify returned evidence class is DESTINATION_POSTING at most unless real credit proof fetched. |
| `POST /v1/escrow/release` | `mt910-force-api/main.py:620` | Escrow release via force service. |
| `POST /api/v1/settlements/{sid}/settle|finalize|clear|reserve|release|reconcile|split` + `/api/v1/settlements/gated` | `services/koresettle/app.py:457-707` | Settlement engine; `finalize` (620-628) requires actor + durable decision — good; `settle`/`release`/`clear` transitions record rail/settlement facts; evidence output at 258-268 correctly marks credit `NOT_EVIDENCED` unless recorded — verify no path writes BeneficiaryCredit without external proof. |
| `propose_settlement` / settled-state machine | `services/korepay/domain.py:567-579` | Explicitly never moves money; beneficiary fingerprint immutability enforced; credit fact requires beneficiary-bank statement (lines 247-249) — TRUTH-AWARE. |
| `treasury-assert` assert/override endpoints | `services/treasury-assert/main.py` | Assertion service — verify override cannot mint END_TO_END/beneficiary-credit assertions. |
| `korebank-ledger` payments create/validate/propose | `services/korebank-ledger/app.py` | Ledger payment proposals — internal credit proposals; verify they cannot be consumed downstream as beneficiary credit. |
| `korecustody` account credit endpoint | `services/korecustody` (per route table) | Account credit — internal custody posting; must stay DESTINATION_POSTING/internal. |
| `inward-confirmation-ingestor` pacs.002 ingestion | `services/inward-confirmation-ingestor` | Rail-status ingestion — pacs.002 = RAIL_SETTLEMENT evidence class max; must not auto-promote to beneficiary credit. |
| `payment-confirmation-fabric` ledger events/truth/reconcile | `services/payment-confirmation-fabric` | Confirmation fabric — central promotion risk; verify fact-kind assignment. |

### GAP-7 — systemic observations

1. **Two parallel truth models.** C# side has `PaymentTruthControls.cs` (SettlementFactKind) and Python side has `payment_truth.py` (EvidenceClass). No evidence that C# controllers actually call `PaymentTruthControls.EvaluateCompletionClaim`/`EvaluateVaultCreditPromotion` before returning settled/completed — grep shows the controls exist but the hot paths (TransferExecutionController, GfoForcedOperationsController, SettlementController) set statuses directly.
2. **`[AllowAnonymous]` on state-ingesting endpoints**: `PostSettlementController.ingest/settlement-confirmation`, `ingest/posting-visibility`, `{koreId}/status`; `EscrowSettlementController.settlement/sign-off`; several dashboard `/pay` routes in omega10/20/30/40 services. Any unauthenticated writer that feeds classification/visibility is a promotion vector.
3. **`lick/authenticate`, `uv/visibility`, `gfo/execute`, `orchestrator/execute` boilerplate** replicated across ~40 controllers — each is a generic execution hook; audit the shared handler once (`UniversalAbstractionLayerController`, `InternalFabricController.fabric/execute`) rather than per-controller.
4. **Stub economy**: ~30 controllers return fabricated COMPLETED/CONFIRMED/SETTLED/PAID statuses (GAP-1 table). If any dashboard, API consumer, or downstream service treats these as real, the entire "completed" claim surface is polluted. Recommend either deleting stubs or renaming statuses to `SIMULATED_*`.
5. **Health/telemetry excluded**: ~4,300 of 6,304 C# routes and the majority of 5,491 Python decorators are health/readiness/metrics/cross-integration/status-only GETs with no money semantics — intentionally omitted from the table.

---

## 4. Summary counts

- C# controllers scanned: ~300 files; route attributes: 6,304; payment-relevant rows retained in table: **2,020** (mutating + reporting, excl. health/metrics).
- Python services scanned: ~140 apps; route decorators: 5,491; payment-relevant rows retained: **277**.
- GAP items: **7 groups**, ~60 specific endpoints/files cited above.
- Highest-risk single surfaces: `GfoForcedOperationsController` force-* family; `TransferExecutionController` settle/postToCustomerAndGL; `mt910-force-api` force-credit/credit-to-beneficiary-ledger; `SettlementAuthorityController` usa/assert-finality + generate-synthetic-mt910; `LedgerController` GlPosted flag writes + spendable-balance derivation; stub controllers in GAP-1.
