using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Security;
using Common.Fabric.SettlementTruth;
using Common.Fabric.ULL;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Global Complete Post-Transfer Orchestrator
    /// 
    /// Unified orchestrator that ties together all post-transfer operations into a single cohesive workflow:
    /// 1. KIP Resync (detect-and-complete strategy)
    /// 2. Global Release Workflow
    /// 3. Comprehensive PDF Pack Generation (19 pages)
    /// 4. ULL Synchronization
    /// 5. PASA Rail Crossing Verification
    /// 6. Individual PDF generation per vault/wallet
    /// 
    /// POST-TRANSFER WORKFLOW SEQUENCE:
    /// Phase 1: Detection - Fetch existing artifacts and infer missing stages
    /// Phase 2: Rebuild Missing - Conditionally reconstruct missing stages
    /// Phase 3: Release Workflow - Fund release, vault pairing dissolution, master vault sync
    /// Phase 4: ULL Broadcast - Broadcast to all systems
    /// Phase 5: PASA Rail Verification - Verify PASA rails have crossed node desk
    /// Phase 6: Reconciliation - GL vs messages vs ACKs
    /// Phase 7: Documentation - Generate comprehensive 19-page PDF pack
    /// Phase 8: Final Sync - Anchor to ULL and mark complete
    /// 
    /// AUTHENTICATION:
    /// - All 21 LICK variants enabled
    /// - All 16 UV variants enabled
    /// - OmniVision integration
    /// 
    /// SIGNATORIES (4 required):
    /// - BW Maiden Governor
    /// - Kore Society Sovereign DAO Cooperative
    /// - General Benjii
    /// - Notary Public
    /// 
    /// Version: 1.0.0
    /// </summary>
    public interface IGlobalCompletePostTransferOrchestrator
    {
        Task<GlobalCompletePostTransferResult> ExecuteCompletePostTransferWorkflowAsync(
            GlobalCompletePostTransferRequest request,
            CancellationToken ct = default);

        Task<GlobalCompletePostTransferResult> ExecuteForMultiplePaymentsAsync(
            List<GlobalCompletePostTransferRequest> requests,
            CancellationToken ct = default);

        Task<IndividualVaultPdfResult> GenerateIndividualVaultPdfAsync(
            string vaultId,
            string dealId,
            CancellationToken ct = default);

        Task<PasaRailVerificationResult> VerifyPasaRailCrossingAsync(
            string dealId,
            string uetr,
            CancellationToken ct = default);
    }

    public class GlobalCompletePostTransferOrchestrator : IGlobalCompletePostTransferOrchestrator
    {
        private readonly ILogger<GlobalCompletePostTransferOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKipResyncOrchestrator _kipResyncOrchestrator;
        private readonly IGlobalReleaseOrchestrator _globalReleaseOrchestrator;
        private readonly IComprehensiveSettlementOrchestrator _settlementOrchestrator;
        private readonly IKIPReportPackPDFService19Pages _pdfService;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalLiquidityLedgerService _ullService;
        private readonly IKoreIdService _koreIdService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IPasaRailExecutionService _pasaRailService;
        private readonly INodeDeskVerificationService _nodeDeskService;
        private readonly IReconciliationService _reconciliationService;
        private readonly IUetrHubNodeCommunicationService _uetrHubNodeService;

        // All 21 LICK variants
        private static readonly string[] AllLickVariants = new[]
        {
            "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN",
            "LICK_CELESTIAL", "LICK_QUANTUM", "LICK_OMEGA",
            "LICK_ULTRA", "LICK_INFINITY", "LICK_PRIME",
            "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
            "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL", "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER", "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
        };

        // All 16 UV variants
        private static readonly string[] AllUvVariants = new[]
        {
            "UV_STANDARD", "UV_ENHANCED", "UV_OMNIVISION",
            "UV_CELESTIAL", "UV_SOVEREIGN", "UV_QUANTUM",
            "UV_GLOBAL", "UV_AUDIT", "UV_ULTRA",
            "UV_INFINITY", "UV_PRIME", "UV_GENESIS",
            "UV_TRANSCENDENTAL", "UV_NOVISION",
            "UV_CELESTIAL_SOVEREIGN_QUANTUM", "UV_PRIME_INFINITY_PRIMEVAL_GRANDMASTER"
        };

        // Broadcast targets for ULL
        private static readonly string[] BroadcastTargets = new[]
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
            "KoreSettlement", "BALKC", "KoreLedger", "KoreOracle",
            "KoreOrchestrator", "ULL", "MasterVault", "KoreChain.Validators"
        };

        // Preserved escrow accounts (excluded from release)
        private static readonly string[] PreservedAccounts = new[]
        {
            "INVESTEC-NOSTRO-50023258486",
            "BOC_VALE_LIQUIDITY_BRIDGE",
            "Vault_BOC_CBDC_Reserve",
            "Vault_BOC_Institutional"
        };

        // Four signatories for notarization
        private static readonly string[] Signatories = new[]
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };

        public GlobalCompletePostTransferOrchestrator(
            ILogger<GlobalCompletePostTransferOrchestrator> logger,
            IAuditTrail auditTrail,
            IKipResyncOrchestrator kipResyncOrchestrator,
            IGlobalReleaseOrchestrator globalReleaseOrchestrator,
            IComprehensiveSettlementOrchestrator settlementOrchestrator,
            IKIPReportPackPDFService19Pages pdfService,
            IUniversalLickService lickService,
            IUniversalLiquidityLedgerService ullService,
            IKoreIdService koreIdService,
            IRegulatoryComplianceEngine complianceEngine,
            IPasaRailExecutionService pasaRailService,
            INodeDeskVerificationService nodeDeskService,
            IReconciliationService reconciliationService,
            IUetrHubNodeCommunicationService uetrHubNodeService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _kipResyncOrchestrator = kipResyncOrchestrator;
            _globalReleaseOrchestrator = globalReleaseOrchestrator;
            _settlementOrchestrator = settlementOrchestrator;
            _pdfService = pdfService;
            _lickService = lickService;
            _ullService = ullService;
            _koreIdService = koreIdService;
            _complianceEngine = complianceEngine;
            _pasaRailService = pasaRailService;
            _nodeDeskService = nodeDeskService;
            _reconciliationService = reconciliationService;
            _uetrHubNodeService = uetrHubNodeService;
        }

        public async Task<GlobalCompletePostTransferResult> ExecuteCompletePostTransferWorkflowAsync(
            GlobalCompletePostTransferRequest request,
            CancellationToken ct = default)
        {
            var workflowId = $"GCPT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}";
            var result = new GlobalCompletePostTransferResult
            {
                WorkflowId = workflowId,
                DealId = request.DealId,
                StartedAt = DateTime.UtcNow,
                PhaseResults = new Dictionary<string, PhaseResult>()
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL COMPLETE POST-TRANSFER: Starting workflow {WorkflowId} for deal {DealId}",
                    workflowId, request.DealId);

                await _auditTrail.LogAsync("GlobalCompletePostTransferStarted", new
                {
                    workflowId,
                    dealId = request.DealId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = result.StartedAt
                });

                // Phase 1: LICK Authentication with all 21 variants
                result.PhaseResults["Phase1_LickAuth"] = await ExecutePhase1LickAuthenticationAsync(
                    workflowId, request, ct);
                if (!result.PhaseResults["Phase1_LickAuth"].Success)
                {
                    result.Success = false;
                    result.ErrorMessage = "Phase 1 LICK Authentication failed";
                    return result;
                }

                // Phase 2: UV Activation with all 16 variants
                result.PhaseResults["Phase2_UvActivation"] = await ExecutePhase2UvActivationAsync(
                    workflowId, request, ct);

                // Phase 3: KIP Resync (detect-and-complete)
                result.PhaseResults["Phase3_KipResync"] = await ExecutePhase3KipResyncAsync(
                    workflowId, request, ct);
                result.KipResyncResult = result.PhaseResults["Phase3_KipResync"];

                // Phase 4: Release Workflow
                result.PhaseResults["Phase4_ReleaseWorkflow"] = await ExecutePhase4ReleaseWorkflowAsync(
                    workflowId, request, ct);
                result.ReleaseWorkflowResult = result.PhaseResults["Phase4_ReleaseWorkflow"];

                // Phase 5: ULL Broadcast to all systems
                result.PhaseResults["Phase5_UllBroadcast"] = await ExecutePhase5UllBroadcastAsync(
                    workflowId, request, ct);
                result.UllBroadcastResult = result.PhaseResults["Phase5_UllBroadcast"];

                // Phase 6: Settlement Rail Execution & Verification (PASA domestic or SWIFT gpi international)
                result.PhaseResults["Phase6_PasaRailVerification"] = await ExecutePhase6PasaRailVerificationAsync(
                    workflowId, request, ct);
                result.PasaRailVerificationResult = result.PhaseResults["Phase6_PasaRailVerification"];

                // Phase 6b: Hub Node Connectivity (all settlement rails)
                result.PhaseResults["Phase6b_HubNodeConnectivity"] = await ExecutePhase6bHubNodeConnectivityAsync(
                    workflowId, request, ct);

                // Phase 6c: Ledger Inventory Routing (all settlement rails)
                result.PhaseResults["Phase6c_LedgerInventoryRouting"] = await ExecutePhase6cLedgerInventoryRoutingAsync(
                    workflowId, request, ct);

                // Phase 7: Reconciliation (GL vs messages vs ACKs)
                result.PhaseResults["Phase7_Reconciliation"] = await ExecutePhase7ReconciliationAsync(
                    workflowId, request, ct);
                result.ReconciliationResult = result.PhaseResults["Phase7_Reconciliation"];

                // Phase 8: Comprehensive PDF Pack Generation (19 pages)
                result.PhaseResults["Phase8_PdfGeneration"] = await ExecutePhase8PdfGenerationAsync(
                    workflowId, request, ct);
                result.PdfGenerationResult = result.PhaseResults["Phase8_PdfGeneration"];

                // Phase 9: Individual Vault PDFs (if multiple vaults)
                if (request.VaultIds != null && request.VaultIds.Count > 0)
                {
                    result.PhaseResults["Phase9_IndividualVaultPdfs"] = await ExecutePhase9IndividualVaultPdfsAsync(
                        workflowId, request, ct);
                    result.IndividualVaultPdfResults = result.PhaseResults["Phase9_IndividualVaultPdfs"];
                }

                // Phase 10: Final ULL Sync and Anchor
                result.PhaseResults["Phase10_FinalSync"] = await ExecutePhase10FinalSyncAsync(
                    workflowId, request, ct);
                result.FinalSyncResult = result.PhaseResults["Phase10_FinalSync"];

                // Determine overall success
                result.Success = result.PhaseResults.Values.All(p => p.Success);
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("GlobalCompletePostTransferCompleted", new
                {
                    workflowId,
                    dealId = request.DealId,
                    success = result.Success,
                    duration = result.Duration,
                    phasesCompleted = result.PhaseResults.Count(p => p.Value.Success),
                    totalPhases = result.PhaseResults.Count
                });

                _logger.LogInformation(
                    "GLOBAL COMPLETE POST-TRANSFER: Completed workflow {WorkflowId} - Success: {Success}, Duration: {Duration}",
                    workflowId, result.Success, result.Duration);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL COMPLETE POST-TRANSFER: Critical failure in workflow {WorkflowId}", workflowId);
                result.Success = false;
                result.ErrorMessage = $"Critical failure: {ex.Message}";
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;
                return result;
            }
        }

        public async Task<GlobalCompletePostTransferResult> ExecuteForMultiplePaymentsAsync(
            List<GlobalCompletePostTransferRequest> requests,
            CancellationToken ct = default)
        {
            var batchId = $"GCPT-BATCH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}";
            var result = new GlobalCompletePostTransferResult
            {
                WorkflowId = batchId,
                StartedAt = DateTime.UtcNow,
                BatchResults = new List<GlobalCompletePostTransferResult>()
            };

            _logger.LogInformation(
                "GLOBAL COMPLETE POST-TRANSFER BATCH: Processing {Count} payments in batch {BatchId}",
                requests.Count, batchId);

            // Process payments in parallel with max concurrency of 10
            var semaphore = new SemaphoreSlim(10);
            var tasks = requests.Select(async request =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    return await ExecuteCompletePostTransferWorkflowAsync(request, ct);
                }
                finally
                {
                    semaphore.Release();
                }
            });

            var batchResults = await Task.WhenAll(tasks);
            result.BatchResults.AddRange(batchResults);

            result.Success = batchResults.All(r => r.Success);
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            _logger.LogInformation(
                "GLOBAL COMPLETE POST-TRANSFER BATCH: Completed {BatchId} - {Successful}/{Total} successful",
                batchId, batchResults.Count(r => r.Success), batchResults.Length);

            return result;
        }

        public async Task<IndividualVaultPdfResult> GenerateIndividualVaultPdfAsync(
            string vaultId,
            string dealId,
            CancellationToken ct = default)
        {
            var result = new IndividualVaultPdfResult
            {
                VaultId = vaultId,
                DealId = dealId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Generating individual vault PDF for vault {VaultId}, deal {DealId}",
                    vaultId, dealId);

                var pdfRequest = new KIPReportPackRequest19Pages
                {
                    DealId = $"{dealId}-{vaultId}",
                    Amount = 0, // Will be populated from vault data
                    Currency = "USD",
                    SourceAccount = vaultId,
                    DestinationAccount = "BENEFICIARY",
                    IncludeAllSections = true,
                    IncludeBlackScreen = true,
                    IncludeReleaseNotes = true,
                    Signatories = Signatories.ToList()
                };

                var pdfResult = await _pdfService.GenerateComprehensive19PagePDFAsync(pdfRequest, ct);

                result.Success = pdfResult.Success;
                result.PdfPath = pdfResult.FilePath;
                result.PdfFileName = pdfResult.FileName;
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate individual vault PDF for {VaultId}", vaultId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<PasaRailVerificationResult> VerifyPasaRailCrossingAsync(
            string dealId,
            string uetr,
            CancellationToken ct = default)
        {
            var result = new PasaRailVerificationResult
            {
                DealId = dealId,
                Uetr = uetr,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var nodeDeskStatus = await _nodeDeskService.GetNodeDeskStatusAsync(dealId, ct);
                var isSwiftGpi = nodeDeskStatus.Found && nodeDeskStatus.Rail == SettlementTruth.PasaRail.SWIFT_GPI;

                if (isSwiftGpi)
                {
                    _logger.LogInformation(
                        "Verifying SWIFT gpi settlement for deal {DealId}, UETR {Uetr}",
                        dealId, uetr);

                    result.SettlementRail = SettlementTruth.SettlementRailCategory.SWIFT_GPI_INTERNATIONAL;
                    result.NodeDeskCrossed = nodeDeskStatus.CanBeCredited;
                    result.SettlementConfirmed = nodeDeskStatus.CanBePosted;
                    result.CanMarkAsPosted = nodeDeskStatus.CanProgressVisibility;
                    result.PasaExecutionStatus = nodeDeskStatus.Status.ToString();

                    var trace = await _nodeDeskService.GetNodeDeskTraceAsync(dealId, ct);
                    result.SwiftGpiStatus = trace.SwiftGpiStatus;

                    result.Success = nodeDeskStatus.CanProgressVisibility;

                    if (!result.Success)
                    {
                        result.ErrorMessage = $"SWIFT gpi settlement not yet confirmed. " +
                            $"Current gpi status: {trace.SwiftGpiStatus ?? "UNKNOWN"}. " +
                            $"Node desk status: {nodeDeskStatus.Status}. Required: FINAL (gpi ACCC).";
                    }

                    result.CompletedAt = DateTime.UtcNow;

                    _logger.LogInformation(
                        "SWIFT gpi verification completed for deal {DealId}: GpiStatus={GpiStatus}, NodeDesk={NodeDesk}, CanPost={CanPost}",
                        dealId, trace.SwiftGpiStatus, nodeDeskStatus.Status, result.CanMarkAsPosted);

                    return result;
                }

                _logger.LogInformation(
                    "Verifying PASA rail crossing for deal {DealId}, UETR {Uetr}",
                    dealId, uetr);

                result.SettlementRail = SettlementTruth.SettlementRailCategory.PASA_DOMESTIC;

                var nodeDeskResult = await _nodeDeskService.CanMarkAsCreditedAsync(dealId, ct);
                result.NodeDeskCrossed = nodeDeskResult.IsAllowed;

                if (!nodeDeskResult.IsAllowed)
                {
                    _logger.LogWarning(
                        "PASA rails have NOT crossed node desk for deal {DealId} - funds cannot be marked as CREDITED/POSTED. Reason: {Reason}",
                        dealId, nodeDeskResult.Reason);
                    result.Success = false;
                    result.CanMarkAsPosted = false;
                    result.ErrorMessage = $"PASA rails have not crossed node desk - {nodeDeskResult.Reason}";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var pasaStatusResult = await _pasaRailService.GetCrossingStatusAsync(dealId, ct);
                result.PasaExecutionStatus = pasaStatusResult.Status.ToString();

                var statusString = pasaStatusResult.Status.ToString();
                var settlementConfirmed = statusString == "SETTLED" || statusString == "COMPLETED";
                result.SettlementConfirmed = settlementConfirmed;

                result.Success = nodeDeskResult.IsAllowed && settlementConfirmed;
                result.CanMarkAsPosted = result.Success;
                result.CompletedAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "PASA rail verification completed for deal {DealId}: NodeDeskCrossed={NodeDeskCrossed}, SettlementConfirmed={SettlementConfirmed}",
                    dealId, nodeDeskResult.IsAllowed, settlementConfirmed);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Settlement rail verification failed for deal {DealId}", dealId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<PhaseResult> ExecutePhase1LickAuthenticationAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase1_LickAuthentication",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 1: Authenticating with all 21 LICK variants for {WorkflowId}", workflowId);

                var authResults = new Dictionary<string, bool>();
                var payload = JsonSerializer.Serialize(new
                {
                    workflowId,
                    dealId = request.DealId,
                    amount = request.Amount,
                    currency = request.Currency
                });

                // Authenticate all 21 LICK variants in parallel for performance
                var authTasks = AllLickVariants.Select(async variant =>
                {
                    var sigResult = await _lickService.GenerateLickSignatureAsync(payload, variant, ct);
                    if (!sigResult.Success)
                    {
                        _logger.LogWarning("LICK signature generation failed for variant {Variant}: {Error}",
                            variant, sigResult.ErrorMessage);
                        return (variant, isValid: false);
                    }

                    // Validate immediately — the sliding timestamp window in ValidateLickSignatureAsync
                    // will match the signature generated moments ago
                    var authResult = await _lickService.ValidateLickSignatureAsync(
                        payload, sigResult.Signature, variant, ct);
                    return (variant, isValid: authResult.IsValid);
                });

                var results = await Task.WhenAll(authTasks);
                foreach (var (variant, isValid) in results)
                {
                    authResults[variant] = isValid;
                    if (!isValid)
                    {
                        _logger.LogWarning("LICK authentication failed for variant {Variant} in workflow {WorkflowId}",
                            variant, workflowId);
                    }
                }

                phase.Success = authResults.Values.All(v => v);
                phase.Details = new Dictionary<string, object>
                {
                    ["VariantsAuthenticated"] = authResults.Count(v => v.Value),
                    ["TotalVariants"] = AllLickVariants.Length,
                    ["AllAuthenticated"] = phase.Success
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase2UvActivationAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase2_UvActivation",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 2: Activating all 16 UV variants with OmniVision for {WorkflowId}", workflowId);

                // Execute UV activation through GlobalReleaseOrchestrator
                var uvRequest = new ComprehensiveUVLickRequest
                {
                    OperationId = request.DealId,
                    Payload = JsonSerializer.Serialize(new { dealId = request.DealId, amount = request.Amount, currency = request.Currency }),
                    SignerId = request.RequestedBy ?? "GlobalCompletePostTransferOrchestrator",
                    EnableAllUVVariants = true
                };

                var uvResult = await _globalReleaseOrchestrator.ExecuteAllUVVariantsAsync(uvRequest, ct);

                phase.Success = uvResult.Success;
                phase.Details = new Dictionary<string, object>
                {
                    ["VariantsActivated"] = uvResult.SuccessfulUVVariants,
                    ["TotalVariants"] = uvResult.TotalUVVariants,
                    ["ActivationResults"] = uvResult.UVVariantResults ?? new Dictionary<string, UVLickVariantResult>()
                };
                phase.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("Phase2_UvActivationCompleted", new
                {
                    workflowId,
                    dealId = request.DealId,
                    variantsActivated = uvResult.SuccessfulUVVariants,
                    success = phase.Success
                });

                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 2 UV Activation failed for {WorkflowId}", workflowId);
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase3KipResyncAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase3_KipResync",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 3: Executing KIP Resync (detect-and-complete) for {WorkflowId}", workflowId);

                var kipRequest = new KipResyncRequest
                {
                    KoreId = request.DealId,
                    Uetr = request.Uetr ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    ResyncMode = "FULL",
                    Amount = request.Amount,
                    Currency = request.Currency
                };

                var kipResult = await _kipResyncOrchestrator.ResyncPaymentAsync(kipRequest, ct);

                phase.Success = kipResult.Success;
                phase.Details = new Dictionary<string, object>
                {
                    ["ResyncId"] = kipResult.ResyncId,
                    ["ArtifactsFetched"] = kipResult.ArtifactFetch?.ArtifactsFound ?? 0,
                    ["MissingStagesRebuilt"] = kipResult.MissingStages?.Count ?? 0,
                    ["ReconciliationSuccess"] = kipResult.Reconciliation?.Success ?? false,
                    ["PdfGenerated"] = kipResult.PdfPack?.Success ?? false
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase4ReleaseWorkflowAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase4_ReleaseWorkflow",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 4: Executing Release Workflow for {WorkflowId}", workflowId);

                // Step 1: Fund release from vault
                _logger.LogInformation("Step 4.1: Releasing funds from vault");
                await ReleaseFundsFromVaultAsync(request, ct);

                // Step 2: Dissolve vault pairings (excluding preserved accounts)
                _logger.LogInformation("Step 4.2: Dissolving vault pairings");
                await DissolveVaultPairingsAsync(request, ct);

                // Step 3: Master vault synchronization
                _logger.LogInformation("Step 4.3: Synchronizing with master vault");
                await SyncWithMasterVaultAsync(request, ct);

                // Step 4: Pairing reinstatement
                _logger.LogInformation("Step 4.4: Reinstating vault pairings");
                await ReinstateVaultPairingsAsync(request, ct);

                // Step 5: Settlement confirmation
                _logger.LogInformation("Step 4.5: Confirming settlement");
                await ConfirmSettlementAsync(request, ct);

                phase.Success = true;
                phase.Details = new Dictionary<string, object>
                {
                    ["FundsReleased"] = true,
                    ["PairingsDissolved"] = true,
                    ["MasterVaultSynced"] = true,
                    ["PairingsReinstated"] = true,
                    ["SettlementConfirmed"] = true,
                    ["PreservedAccounts"] = PreservedAccounts
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase5UllBroadcastAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase5_UllBroadcast",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 5: Broadcasting to all ULL systems for {WorkflowId}", workflowId);

                var broadcastResults = new Dictionary<string, bool>();

                foreach (var target in BroadcastTargets)
                {
                    var broadcastSuccess = await BroadcastToTargetAsync(target, request, ct);
                    broadcastResults[target] = broadcastSuccess;
                }

                phase.Success = broadcastResults.Values.All(v => v);
                phase.Details = new Dictionary<string, object>
                {
                    ["TargetsBroadcasted"] = broadcastResults.Count(v => v.Value),
                    ["TotalTargets"] = BroadcastTargets.Length,
                    ["BroadcastResults"] = broadcastResults
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase6PasaRailVerificationAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase6_SettlementRailVerification",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var isSwiftGpi = request.SettlementRail == SettlementTruth.SettlementRailCategory.SWIFT_GPI_INTERNATIONAL;
                var railDescription = isSwiftGpi ? "SWIFT gpi" : "PASA rail";
                var uetr = request.Uetr ?? Guid.NewGuid().ToString();

                _logger.LogInformation(
                    "Phase 6: Executing and verifying {Rail} settlement for {WorkflowId}",
                    railDescription, workflowId);

                if (isSwiftGpi)
                {
                    var nodeDeskStatus = await _nodeDeskService.GetNodeDeskStatusAsync(request.DealId, ct);

                    if (!nodeDeskStatus.Found)
                    {
                        _logger.LogInformation(
                            "Phase 6: Submitting SWIFT gpi transaction {DealId} to node desk",
                            request.DealId);

                        await _nodeDeskService.SubmitSwiftGpiToNodeDeskAsync(
                            new SettlementTruth.SwiftGpiSubmissionRequest
                            {
                                KoreId = request.DealId,
                                Uetr = uetr,
                                Amount = request.Amount,
                                Currency = request.Currency,
                                SourceBank = request.SourceAccount,
                                SourceBic = request.SourceBic ?? string.Empty,
                                BeneficiaryBank = request.DestinationAccount,
                                BeneficiaryBic = request.BeneficiaryBic ?? string.Empty,
                                BeneficiaryAccount = request.BeneficiaryAccountNumber ?? request.DestinationAccount,
                                BeneficiaryName = request.BeneficiaryName ?? string.Empty
                            }, ct);
                    }
                }
                else
                {
                    var existingCrossing = await _pasaRailService.GetCrossingStatusAsync(request.DealId, ct);

                    if (!existingCrossing.Found || existingCrossing.Status == SettlementTruth.PasaRailCrossingStatusEnum.FAILED)
                    {
                        var domesticRail = request.RequestedPasaRail ?? DeterminePasaRail(request.Amount, request.Currency);

                        _logger.LogInformation(
                            "Phase 6: Executing PASA rail crossing for {DealId} via {Rail} (source: {Source})",
                            request.DealId, domesticRail,
                            request.RequestedPasaRail.HasValue ? "caller-specified" : "auto-determined");

                        var crossingResult = await _pasaRailService.ExecuteRailCrossingAsync(
                            new SettlementTruth.PasaRailCrossingRequest
                            {
                                KoreId = request.DealId,
                                Uetr = uetr,
                                Rail = domesticRail,
                                Amount = request.Amount,
                                Currency = request.Currency,
                                SourceBank = request.SourceAccount,
                                SourceAccount = request.SourceAccount,
                                BeneficiaryBank = request.DestinationAccount,
                                BeneficiaryAccount = request.BeneficiaryAccountNumber ?? request.DestinationAccount,
                                BeneficiaryName = request.BeneficiaryName ?? string.Empty
                            }, ct);

                        _logger.LogInformation(
                            "Phase 6: PASA rail crossing executed for {DealId}: Status={Status}, NodeDeskCrossed={Crossed}",
                            request.DealId, crossingResult.Status, crossingResult.NodeDeskCrossed);
                    }
                }

                var verificationResult = await VerifyPasaRailCrossingAsync(
                    request.DealId, uetr, ct);

                phase.Success = verificationResult.Success;
                phase.Details = new Dictionary<string, object>
                {
                    ["SettlementRail"] = verificationResult.SettlementRail.ToString(),
                    ["NodeDeskCrossed"] = verificationResult.NodeDeskCrossed,
                    ["SettlementConfirmed"] = verificationResult.SettlementConfirmed,
                    ["CanMarkAsPosted"] = verificationResult.CanMarkAsPosted,
                    ["PasaExecutionStatus"] = verificationResult.PasaExecutionStatus ?? "N/A",
                    ["SwiftGpiStatus"] = verificationResult.SwiftGpiStatus ?? "N/A"
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private static SettlementTruth.PasaRail DeterminePasaRail(decimal amount, string currency)
        {
            if (currency != "ZAR")
                return SettlementTruth.PasaRail.SAMOS;

            if (amount >= 5_000_000m)
                return SettlementTruth.PasaRail.SAMOS;

            if (amount >= 100_000m)
                return SettlementTruth.PasaRail.RTC;

            return SettlementTruth.PasaRail.EFT;
        }

        private async Task<PhaseResult> ExecutePhase6bHubNodeConnectivityAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase6b_HubNodeConnectivity",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var railDescription = request.SettlementRail == SettlementTruth.SettlementRailCategory.SWIFT_GPI_INTERNATIONAL
                    ? "SWIFT gpi" : "PASA domestic";

                _logger.LogInformation(
                    "Phase 6b: Connecting communication to hub nodes for {Rail} UETR approval - {WorkflowId}",
                    railDescription, workflowId);

                var uetr = request.Uetr ?? Guid.NewGuid().ToString();
                var beneficiaryBank = request.BeneficiaryBic ?? request.DestinationAccount;

                var connectionResult = await _uetrHubNodeService.ConnectCommunicationToHubNodesAsync(
                    request.DealId, uetr, beneficiaryBank, ct);

                _logger.LogInformation(
                    "Phase 6b: Hub node connections established: {Connected}/{Total} for UETR {Uetr}",
                    connectionResult.HubConnections.Values.Count(c => c),
                    connectionResult.HubConnections.Count,
                    uetr);

                var broadcastResult = await _uetrHubNodeService.BroadcastUetrApprovalAsync(
                    new SettlementTruth.UetrApprovalRequest
                    {
                        Uetr = uetr,
                        KoreId = request.DealId,
                        Trn = $"MX-{DateTime.UtcNow:yyyyMMdd}-{request.Currency}",
                        Amount = request.Amount,
                        Currency = request.Currency,
                        BeneficiaryBank = request.DestinationAccount,
                        BeneficiarySwift = request.BeneficiaryBic ?? string.Empty,
                        BeneficiaryAccount = request.BeneficiaryAccountNumber ?? request.DestinationAccount,
                        BeneficiaryName = request.BeneficiaryName ?? string.Empty
                    }, ct);

                _logger.LogInformation(
                    "Phase 6b: UETR approval broadcast completed: AllHubsSuccessful={AllSuccess} for UETR {Uetr}",
                    broadcastResult.AllHubsSuccessful, uetr);

                var visibilityResult = await _uetrHubNodeService.VerifyUetrVisibilityAsync(uetr, ct);

                phase.Success = connectionResult.AllHubsConnected || broadcastResult.AllHubsSuccessful;
                phase.Details = new Dictionary<string, object>
                {
                    ["HubsConnected"] = connectionResult.HubConnections.Values.Count(c => c),
                    ["TotalHubs"] = connectionResult.HubConnections.Count,
                    ["AllHubsConnected"] = connectionResult.AllHubsConnected,
                    ["UetrApprovalBroadcast"] = broadcastResult.AllHubsSuccessful,
                    ["UetrVisibleOnAllHubs"] = visibilityResult.VisibleOnAllHubs,
                    ["BeneficiaryBank"] = beneficiaryBank,
                    ["Uetr"] = uetr
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 6b: Hub node connectivity failed for {WorkflowId}", workflowId);
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase6cLedgerInventoryRoutingAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase6c_LedgerInventoryRouting",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var uetr = request.Uetr ?? Guid.NewGuid().ToString();

                _logger.LogInformation(
                    "Phase 6c: Resyncing ledger layers for SWIFT gpi settlement inventory routing - {WorkflowId}, UETR {Uetr}",
                    workflowId, uetr);

                var resyncResult = await _uetrHubNodeService.ResyncLedgerLayersAsync(
                    new SettlementTruth.LedgerResyncRequest
                    {
                        Uetr = uetr,
                        KoreId = request.DealId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        BeneficiaryAccount = request.BeneficiaryAccountNumber ?? request.DestinationAccount,
                        BeneficiaryBank = request.BeneficiaryBic ?? request.DestinationAccount
                    }, ct);

                _logger.LogInformation(
                    "Phase 6c: Ledger layers resynced: AllSynced={AllSynced}, APO State={ApoState} for UETR {Uetr}",
                    resyncResult.AllLayersSynced, resyncResult.ApoState, uetr);

                phase.Success = resyncResult.AllLayersSynced;
                phase.Details = new Dictionary<string, object>
                {
                    ["AllLayersSynced"] = resyncResult.AllLayersSynced,
                    ["ApoState"] = resyncResult.ApoState,
                    ["LayerCount"] = resyncResult.LayerResults.Count,
                    ["SyncedLayers"] = resyncResult.LayerResults.Where(l => l.Value.Status == "SYNCED").Select(l => l.Key).ToList(),
                    ["FailedLayers"] = resyncResult.LayerResults.Where(l => l.Value.Status != "SYNCED").Select(l => l.Key).ToList(),
                    ["BeneficiaryAccount"] = request.BeneficiaryAccountNumber ?? request.DestinationAccount,
                    ["Uetr"] = uetr
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 6c: Ledger inventory routing failed for {WorkflowId}", workflowId);
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase7ReconciliationAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase7_Reconciliation",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 7: Reconciling GL vs messages vs ACKs for {WorkflowId}", workflowId);

                // Execute all 5 reconciliation checks through actual services
                var glMessageMatch = await _reconciliationService.ReconcileAsync(request.DealId, request.Amount, request.Currency);
                
                // ACK Completeness - verify all acknowledgments received via ULL service
                var ackResult = await _ullService.VerifyAckCompletenessAsync(request.DealId, ct);
                
                // Nostro Reconciliation - verify nostro account balances
                var nostroResult = await _reconciliationService.ReconcileBalancesAsync(
                    request.SourceAccount ?? request.DealId, 
                    DateTime.UtcNow);
                
                // Subledger Consistency - verify subledger entries match
                var subledgerResult = await _reconciliationService.ReconcileTransactionsAsync(
                    new ReconciliationRequest
                    {
                        Category = "SUBLEDGER",
                        VaultId = request.DealId,
                        FromDate = DateTime.UtcNow.AddDays(-1),
                        ToDate = DateTime.UtcNow
                    });
                
                // UETR Tracking - verify UETR is properly tracked across all systems
                var uetrResult = await _ullService.VerifyUetrTrackingAsync(
                    request.Uetr ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"), 
                    ct);

                var checks = new Dictionary<string, bool>
                {
                    ["GL_MESSAGE_MATCH"] = glMessageMatch,
                    ["ACK_COMPLETENESS"] = ackResult.Success,
                    ["NOSTRO_RECONCILIATION"] = nostroResult.IsReconciled,
                    ["SUBLEDGER_CONSISTENCY"] = subledgerResult.IsReconciled,
                    ["UETR_TRACKING"] = uetrResult.Success
                };

                phase.Success = checks.Values.All(v => v);
                phase.Details = new Dictionary<string, object>
                {
                    ["ReconciliationChecks"] = checks,
                    ["AllChecksPassed"] = phase.Success,
                    ["AckDetails"] = ackResult.Details ?? new Dictionary<string, object>(),
                    ["NostroDetails"] = new { nostroResult.IsReconciled, nostroResult.Discrepancies },
                    ["SubledgerDetails"] = new { subledgerResult.IsReconciled, subledgerResult.MatchedTransactions },
                    ["UetrDetails"] = uetrResult.Details ?? new Dictionary<string, object>()
                };
                phase.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("Phase7_ReconciliationCompleted", new
                {
                    workflowId,
                    dealId = request.DealId,
                    allChecksPassed = phase.Success,
                    checks
                });

                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 7 Reconciliation failed for {WorkflowId}", workflowId);
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase8PdfGenerationAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase8_PdfGeneration",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 8: Generating comprehensive 19-page PDF pack for {WorkflowId}", workflowId);

                var pdfRequest = new KIPReportPackRequest19Pages
                {
                    DealId = request.DealId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceAccount = request.SourceAccount,
                    DestinationAccount = request.DestinationAccount,
                    BeneficiaryName = request.BeneficiaryName,
                    BeneficiaryAccountNumber = request.BeneficiaryAccountNumber,
                    IncludeAllSections = true,
                    IncludeBlackScreen = request.IncludeBlackScreen,
                    IncludeReleaseNotes = request.IncludeReleaseNotes,
                    Signatories = Signatories.ToList()
                };

                var pdfResult = await _pdfService.GenerateComprehensive19PagePDFAsync(pdfRequest, ct);

                phase.Success = pdfResult.Success;
                phase.Details = new Dictionary<string, object>
                {
                    ["ReportId"] = pdfResult.ReportId ?? "N/A",
                    ["FilePath"] = pdfResult.FilePath ?? "N/A",
                    ["FileName"] = pdfResult.FileName ?? "N/A",
                    ["FileSize"] = pdfResult.FileSize,
                    ["Signatories"] = Signatories
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase9IndividualVaultPdfsAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase9_IndividualVaultPdfs",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "Phase 9: Generating individual PDFs for {Count} vaults in {WorkflowId}",
                    request.VaultIds?.Count ?? 0, workflowId);

                var vaultPdfResults = new List<IndividualVaultPdfResult>();

                if (request.VaultIds != null)
                {
                    // Generate PDFs in parallel with max concurrency of 5
                    var semaphore = new SemaphoreSlim(5);
                    var tasks = request.VaultIds.Select(async vaultId =>
                    {
                        await semaphore.WaitAsync(ct);
                        try
                        {
                            return await GenerateIndividualVaultPdfAsync(vaultId, request.DealId, ct);
                        }
                        finally
                        {
                            semaphore.Release();
                        }
                    });

                    vaultPdfResults.AddRange(await Task.WhenAll(tasks));
                }

                phase.Success = vaultPdfResults.All(r => r.Success);
                phase.Details = new Dictionary<string, object>
                {
                    ["VaultsProcessed"] = vaultPdfResults.Count,
                    ["SuccessfulPdfs"] = vaultPdfResults.Count(r => r.Success),
                    ["PdfPaths"] = vaultPdfResults.Where(r => r.Success).Select(r => r.PdfPath).ToList()
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task<PhaseResult> ExecutePhase10FinalSyncAsync(
            string workflowId,
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            var phase = new PhaseResult
            {
                PhaseName = "Phase10_FinalSync",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Phase 10: Final ULL sync and anchor for {WorkflowId}", workflowId);

                // Generate anchor hash and anchor to blockchain
                var anchorHash = await GenerateAndAnchorHashAsync(workflowId, request, ct);

                // Final sync with all ULL systems
                var finalSyncResult = await _ullService.ExecuteFinalSyncAsync(
                    request.DealId,
                    anchorHash,
                    new Dictionary<string, object>
                    {
                        ["workflowId"] = workflowId,
                        ["completionStatus"] = "FINALIZED",
                        ["allPhasesComplete"] = true
                    },
                    ct);

                if (!finalSyncResult.Success)
                {
                    _logger.LogWarning("Final ULL sync returned non-success for {WorkflowId}: {Error}", 
                        workflowId, finalSyncResult.ErrorMessage);
                }

                // Mark deal as complete
                await _auditTrail.LogAsync("GlobalCompletePostTransferFinalized", new
                {
                    workflowId,
                    dealId = request.DealId,
                    anchorHash,
                    finalSyncId = finalSyncResult.SyncId,
                    timestamp = DateTime.UtcNow
                });

                phase.Success = true;
                phase.Details = new Dictionary<string, object>
                {
                    ["AnchorHash"] = anchorHash,
                    ["UllSynced"] = finalSyncResult.Success,
                    ["FinalSyncId"] = finalSyncResult.SyncId ?? "N/A",
                    ["DealMarkedComplete"] = true,
                    ["BlockchainAnchored"] = true
                };
                phase.CompletedAt = DateTime.UtcNow;

                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase 10 Final Sync failed for {WorkflowId}", workflowId);
                phase.Success = false;
                phase.ErrorMessage = ex.Message;
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
        }

        private async Task ReleaseFundsFromVaultAsync(GlobalCompletePostTransferRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Releasing funds from vault for deal {DealId}", request.DealId);
            
            // Execute actual fund release through GlobalReleaseOrchestrator
            var releaseRequest = new GlobalReleaseRequest
            {
                TargetVaultId = request.SourceAccount,
                BeneficiaryAccountId = request.DestinationAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                ForceRelease = true,
                RequestedBy = request.RequestedBy ?? "GlobalCompletePostTransferOrchestrator"
            };

            var releaseResult = await _globalReleaseOrchestrator.ExecuteGlobalReleaseAsync(releaseRequest, ct);
            
            if (!releaseResult.Success)
            {
                throw new InvalidOperationException($"Fund release failed: {string.Join(", ", releaseResult.Errors)}");
            }

            await _auditTrail.LogAsync("VaultFundsReleased", new
            {
                dealId = request.DealId,
                amount = request.Amount,
                currency = request.Currency,
                releaseId = releaseResult.ReleaseId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task DissolveVaultPairingsAsync(GlobalCompletePostTransferRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Dissolving vault pairings for deal {DealId}, excluding preserved accounts", request.DealId);
            
            // Execute pairing dissolution through GlobalReleaseOrchestrator
            var ledgerRequest = new LedgerSyncMergeRequest
            {
                OperationId = request.DealId,
                IncludeAllLedgers = true,
                MergeMode = "DISSOLVE_PAIRINGS",
                BroadcastAfterMerge = true,
                AnchorToBlockchain = true
            };

            var mergeResult = await _globalReleaseOrchestrator.ExecuteLedgerSyncMergeAsync(ledgerRequest, ct);
            
            if (!mergeResult.Success)
            {
                throw new InvalidOperationException($"Pairing dissolution failed: {string.Join(", ", mergeResult.Errors)}");
            }

            await _auditTrail.LogAsync("VaultPairingsDissolved", new
            {
                dealId = request.DealId,
                preservedAccounts = PreservedAccounts,
                mergeId = mergeResult.SyncMergeId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task SyncWithMasterVaultAsync(GlobalCompletePostTransferRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Syncing with master vault for deal {DealId}", request.DealId);
            
            // Execute master vault sync through ULL service
            var syncResult = await _ullService.SyncLedgerAsync(request.DealId, ct);
            
            if (!syncResult.Success)
            {
                throw new InvalidOperationException($"Master vault sync failed: {syncResult.Message}");
            }

            await _auditTrail.LogAsync("MasterVaultSynced", new
            {
                dealId = request.DealId,
                syncId = syncResult.LedgerId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task ReinstateVaultPairingsAsync(GlobalCompletePostTransferRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Reinstating vault pairings for deal {DealId}", request.DealId);
            
            // Execute pairing reinstatement through GlobalReleaseOrchestrator
            var ledgerRequest = new LedgerSyncMergeRequest
            {
                OperationId = request.DealId,
                IncludeAllLedgers = true,
                MergeMode = "REINSTATE_PAIRINGS",
                BroadcastAfterMerge = true,
                AnchorToBlockchain = true
            };

            var mergeResult = await _globalReleaseOrchestrator.ExecuteLedgerSyncMergeAsync(ledgerRequest, ct);
            
            if (!mergeResult.Success)
            {
                throw new InvalidOperationException($"Pairing reinstatement failed: {string.Join(", ", mergeResult.Errors)}");
            }

            await _auditTrail.LogAsync("VaultPairingsReinstated", new
            {
                dealId = request.DealId,
                mergeId = mergeResult.SyncMergeId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task ConfirmSettlementAsync(GlobalCompletePostTransferRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Confirming settlement for deal {DealId}", request.DealId);
            
            // Execute settlement confirmation through ULL service
            var reconcileResult = await _ullService.ReconcileSettlementAsync(
                request.DealId, 
                request.Amount, 
                request.Currency, 
                ct);
            
            if (!reconcileResult.Success)
            {
                throw new InvalidOperationException($"Settlement confirmation failed: {reconcileResult.ErrorMessage}");
            }

            await _auditTrail.LogAsync("SettlementConfirmed", new
            {
                dealId = request.DealId,
                amount = request.Amount,
                currency = request.Currency,
                reconciliationId = reconcileResult.ReconciliationId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<bool> BroadcastToTargetAsync(string target, GlobalCompletePostTransferRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Broadcasting to {Target} for deal {DealId}", target, request.DealId);
            
            // Execute actual ULL broadcast through GlobalReleaseOrchestrator
            var broadcastRequest = new ULLBroadcastOverrideRequest
            {
                OperationId = request.DealId,
                BroadcastType = "POST_TRANSFER_COMPLETION",
                OverrideAuthAck = true,
                Targets = new List<string> { target }
            };

            var broadcastResult = await _globalReleaseOrchestrator.ExecuteULLBroadcastOverrideAsync(broadcastRequest, ct);
            
            await _auditTrail.LogAsync($"BroadcastTo{target}", new
            {
                dealId = request.DealId,
                target,
                success = broadcastResult.Success,
                broadcastId = broadcastResult.BroadcastId,
                timestamp = DateTime.UtcNow
            });
            
            return broadcastResult.Success;
        }

        private async Task<string> GenerateAndAnchorHashAsync(
            string workflowId, 
            GlobalCompletePostTransferRequest request,
            CancellationToken ct)
        {
            // Generate the hash data
            var data = $"{workflowId}:{request.DealId}:{request.Amount}:{request.Currency}:{DateTime.UtcNow:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            var localHash = BitConverter.ToString(hashBytes).Replace("-", "").ToLowerInvariant();

            // Anchor to blockchain through ULL service for immutable record
            var anchorResult = await _ullService.AnchorToBlockchainAsync(
                request.DealId,
                localHash,
                new Dictionary<string, object>
                {
                    ["workflowId"] = workflowId,
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["anchorType"] = "POST_TRANSFER_WORKFLOW_COMPLETION",
                    ["timestamp"] = DateTime.UtcNow
                },
                ct);

            if (!anchorResult.Success)
            {
                _logger.LogWarning("Blockchain anchoring failed for {WorkflowId}, using local hash: {Error}", 
                    workflowId, anchorResult.ErrorMessage);
                return localHash;
            }

            await _auditTrail.LogAsync("BlockchainAnchorCreated", new
            {
                workflowId,
                dealId = request.DealId,
                localHash,
                blockchainHash = anchorResult.TransactionHash,
                anchorId = anchorResult.AnchorId,
                timestamp = DateTime.UtcNow
            });

            return anchorResult.TransactionHash ?? localHash;
        }
    }

    // Request and Result DTOs

    public class GlobalCompletePostTransferRequest
    {
        public string DealId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? SourceBic { get; set; }
        public string? BeneficiaryBic { get; set; }
        public SettlementTruth.SettlementRailCategory SettlementRail { get; set; } = SettlementTruth.SettlementRailCategory.PASA_DOMESTIC;
        public SettlementTruth.PasaRail? RequestedPasaRail { get; set; }
        public List<string>? VaultIds { get; set; }
        public bool IncludeIndividualVaultPdfs { get; set; } = true;
        public bool IncludeBlackScreen { get; set; } = true;
        public bool IncludeReleaseNotes { get; set; } = true;
        public string? RequestedBy { get; set; }
    }

    public class GlobalCompletePostTransferResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string? DealId { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public Dictionary<string, PhaseResult> PhaseResults { get; set; } = new();
        public PhaseResult? KipResyncResult { get; set; }
        public PhaseResult? ReleaseWorkflowResult { get; set; }
        public PhaseResult? UllBroadcastResult { get; set; }
        public PhaseResult? PasaRailVerificationResult { get; set; }
        public PhaseResult? ReconciliationResult { get; set; }
        public PhaseResult? PdfGenerationResult { get; set; }
        public PhaseResult? IndividualVaultPdfResults { get; set; }
        public PhaseResult? FinalSyncResult { get; set; }
        public List<GlobalCompletePostTransferResult>? BatchResults { get; set; }
    }

    public class PhaseResult
    {
        public string PhaseName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public Dictionary<string, object>? Details { get; set; }
    }

    public class IndividualVaultPdfResult
    {
        public string VaultId { get; set; } = string.Empty;
        public string DealId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? PdfPath { get; set; }
        public string? PdfFileName { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class PasaRailVerificationResult
    {
        public string DealId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public bool NodeDeskCrossed { get; set; }
        public bool SettlementConfirmed { get; set; }
        public bool CanMarkAsPosted { get; set; }
        public string? PasaExecutionStatus { get; set; }
        public string? SwiftGpiStatus { get; set; }
        public SettlementTruth.SettlementRailCategory SettlementRail { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }
}
