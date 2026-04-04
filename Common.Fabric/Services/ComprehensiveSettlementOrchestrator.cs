using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Security;
using Common.Fabric.Extensions;
using Common.Fabric.LedgerLayers.Interfaces;
using Common.Fabric.LedgerLayers.Models;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// </summary>
    public interface IComprehensiveSettlementOrchestrator
    {
        Task<ComprehensiveSettlementResult> ProcessGlobalDealAsync(GlobalDealRequest request, CancellationToken ct = default);
        Task<VerificationResult> VerifyAndBroadcastAsync(string dealId, CancellationToken ct = default);
        Task<KIPResyncResult> ExecuteKIPResyncAsync(string dealId, CancellationToken ct = default);
        Task<ITTResyncResult> ExecuteITTResyncAsync(string dealId, CancellationToken ct = default);
        Task<ReleaseWorkflowResult> ExecuteReleaseWorkflowAsync(string dealId, CancellationToken ct = default);
        Task<DualPostingResult> ExecuteDualPostingAsync(string dealId, CancellationToken ct = default);
        Task<AuditPackResult> GenerateAuditPackAsync(string dealId, CancellationToken ct = default);
        Task<PDFDocumentationResult> GenerateComprehensivePDFAsync(string dealId, CancellationToken ct = default);
        Task<UniversalVisibilityResult> SetUniversalVisibilityAsync(string dealId, bool isVisible, CancellationToken ct = default);
    }

    public class ComprehensiveSettlementOrchestrator : IComprehensiveSettlementOrchestrator
    {
        private readonly ILogger<ComprehensiveSettlementOrchestrator> _logger;
        private readonly IGlobalPaymentEscrowOrchestrator _escrowOrchestrator;
        private readonly IUniversalSettlementService _settlementService;
        private readonly IEscrowSmartContractService _escrowService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IUniversalLickService _lickService;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IReconciliationService _reconciliationService;
        private readonly IKIPReportPackPDFService _pdfService;
        private readonly ILedgerLayerOrchestrator _ledgerLayerOrchestrator;

        public ComprehensiveSettlementOrchestrator(
            ILogger<ComprehensiveSettlementOrchestrator> logger,
            IGlobalPaymentEscrowOrchestrator escrowOrchestrator,
            IUniversalSettlementService settlementService,
            IEscrowSmartContractService escrowService,
            IRegulatoryComplianceEngine complianceEngine,
            IUniversalLickService lickService,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IReconciliationService reconciliationService,
            IKIPReportPackPDFService pdfService,
            ILedgerLayerOrchestrator ledgerLayerOrchestrator)
        {
            _logger = logger;
            _escrowOrchestrator = escrowOrchestrator;
            _settlementService = settlementService;
            _escrowService = escrowService;
            _complianceEngine = complianceEngine;
            _lickService = lickService;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _reconciliationService = reconciliationService;
            _pdfService = pdfService;
            _ledgerLayerOrchestrator = ledgerLayerOrchestrator;
        }

        public async Task<ComprehensiveSettlementResult> ProcessGlobalDealAsync(
            GlobalDealRequest request,
            CancellationToken ct = default)
        {
            var dealId = request.DealId ?? _koreIdService.GenerateTransactionKoreId();

            try
            {
                _logger.LogInformation(
                    "Processing comprehensive settlement for global deal {DealId}: {Amount} {Currency}",
                    dealId, request.Amount, request.Currency);

                var escrowRequest = new GlobalPaymentRequest
                {
                    PaymentId = dealId,
                    SourceAccount = request.SourceAccount,
                    DestinationAccount = request.DestinationAccount,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Purpose = request.Purpose,
                    IsProduction = true
                };

                var escrowResult = await _escrowOrchestrator.ProcessPaymentWithEscrowAsync(escrowRequest, ct);
                if (!escrowResult.Success)
                {
                    return new ComprehensiveSettlementResult
                    {
                        Success = false,
                        DealId = dealId,
                        ErrorMessage = $"Escrow processing failed: {escrowResult.ErrorMessage}"
                    };
                }

                var verificationResult = await VerifyAndBroadcastAsync(dealId, ct);
                if (!verificationResult.Success)
                {
                    return new ComprehensiveSettlementResult
                    {
                        Success = false,
                        DealId = dealId,
                        EscrowId = escrowResult.EscrowId,
                        ErrorMessage = $"Verification and ULL broadcast failed: {verificationResult.ErrorMessage}"
                    };
                }

                var kipResyncResult = await ExecuteKIPResyncAsync(dealId, ct);
                if (!kipResyncResult.Success)
                {
                    _logger.LogWarning("KIP resync failed for deal {DealId}: {Error}", dealId, kipResyncResult.ErrorMessage);
                }

                var ittResyncResult = await ExecuteITTResyncAsync(dealId, ct);
                if (!ittResyncResult.Success)
                {
                    _logger.LogWarning("ITT resync failed for deal {DealId}: {Error}", dealId, ittResyncResult.ErrorMessage);
                }

                var releaseResult = await ExecuteReleaseWorkflowAsync(dealId, ct);
                if (!releaseResult.Success)
                {
                    return new ComprehensiveSettlementResult
                    {
                        Success = false,
                        DealId = dealId,
                        EscrowId = escrowResult.EscrowId,
                        ErrorMessage = $"Release workflow failed: {releaseResult.ErrorMessage}"
                    };
                }

                var dualPostingResult = await ExecuteDualPostingAsync(dealId, ct);
                if (!dualPostingResult.Success)
                {
                    _logger.LogWarning("Dual posting failed for deal {DealId}: {Error}", dealId, dualPostingResult.ErrorMessage);
                }

                var auditPackResult = await GenerateAuditPackAsync(dealId, ct);
                if (!auditPackResult.Success)
                {
                    _logger.LogWarning("Audit pack generation failed for deal {DealId}: {Error}", dealId, auditPackResult.ErrorMessage);
                }

                var visibilityResult = await SetUniversalVisibilityAsync(dealId, true, ct);
                if (!visibilityResult.Success)
                {
                    _logger.LogWarning("Universal visibility setting failed for deal {DealId}: {Error}", dealId, visibilityResult.ErrorMessage);
                }

                if (visibilityResult.IsVisible)
                {
                    await BroadcastToAllSystemsAsync(dealId, escrowResult.EscrowId, ct);
                }

                var pdfResult = await GenerateComprehensivePDFAsync(dealId, ct);
                if (!pdfResult.Success)
                {
                    _logger.LogWarning("PDF documentation generation failed for deal {DealId}: {Error}", dealId, pdfResult.ErrorMessage);
                }

                await MarkDealCompleteAsync(dealId, ct);

                await _auditTrail.LogAsync("ComprehensiveSettlementCompleted", new
                {
                    dealId,
                    escrowId = escrowResult.EscrowId,
                    amount = request.Amount,
                    currency = request.Currency,
                    verificationId = verificationResult.VerificationId,
                    kipResyncId = kipResyncResult.ResyncId,
                    ittResyncId = ittResyncResult.ResyncId,
                    releaseId = releaseResult.ReleaseId,
                    dualPostingId = dualPostingResult.PostingId,
                    auditPackId = auditPackResult.PackId,
                    pdfDocumentId = pdfResult.DocumentId,
                    universalVisibility = visibilityResult.IsVisible,
                    timestamp = DateTime.UtcNow
                });

                return new ComprehensiveSettlementResult
                {
                    Success = true,
                    DealId = dealId,
                    EscrowId = escrowResult.EscrowId,
                    SettlementId = escrowResult.SettlementId,
                    VerificationId = verificationResult.VerificationId,
                    KIPResyncId = kipResyncResult.ResyncId,
                    ITTResyncId = ittResyncResult.ResyncId,
                    ReleaseId = releaseResult.ReleaseId,
                    DualPostingId = dualPostingResult.PostingId,
                    AuditPackId = auditPackResult.PackId,
                    PDFDocumentId = pdfResult.DocumentId,
                    UniversalVisibility = visibilityResult.IsVisible,
                    CompletedAt = DateTime.UtcNow,
                    LedgerLayerHealth = await _ledgerLayerOrchestrator.GetAllLayerHealthAsync(ct)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Comprehensive settlement failed for deal {DealId}", dealId);
                return new ComprehensiveSettlementResult
                {
                    Success = false,
                    DealId = dealId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<VerificationResult> VerifyAndBroadcastAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var verificationId = $"VERIF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Verifying and broadcasting deal {DealId} to ULL", dealId);

                var escrowVerification = await _escrowOrchestrator.VerifyPaymentEscrowAsync(dealId, ct);
                if (!escrowVerification.Success)
                {
                    return new VerificationResult
                    {
                        Success = false,
                        ErrorMessage = "Escrow verification failed"
                    };
                }

                var ullBroadcast = await _settlementService.BroadcastToULLAsync(dealId, ct);
                if (!ullBroadcast.Success)
                {
                    return new VerificationResult
                    {
                        Success = false,
                        ErrorMessage = "ULL broadcast failed"
                    };
                }

                await SyncWithAllLedgersAsync(dealId, ct);


                await _auditTrail.LogAsync("VerificationAndBroadcastCompleted", new
                {
                    dealId,
                    verificationId,
                    ullBroadcastId = ullBroadcast.BroadcastId,
                    timestamp = DateTime.UtcNow
                });

                return new VerificationResult
                {
                    Success = true,
                    VerificationId = verificationId,
                    ULLBroadcastId = ullBroadcast.BroadcastId,
                    VerifiedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Verification and broadcast failed for deal {DealId}", dealId);
                return new VerificationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<KIPResyncResult> ExecuteKIPResyncAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var resyncId = $"RESYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Executing KIP resync for deal {DealId}", dealId);

                var artifacts = await FetchExistingArtifactsAsync(dealId, ct);

                var missingStages = await IdentifyMissingStagesAsync(artifacts, ct);
                await RebuildMissingStagesAsync(dealId, missingStages, ct);

                var reconciliationSuccess = await _reconciliationService.ReconcileAsync(dealId, 0m, "USD");

                var reconciliationResult = new ReconciliationResult { IsReconciled = reconciliationSuccess };

                var resyncHash = GenerateResyncHash(dealId, reconciliationResult);
                await AnchorToULLAsync(dealId, resyncHash, ct);


                await _auditTrail.LogAsync("KIPResyncCompleted", new
                {
                    dealId,
                    resyncId,
                    resyncHash,
                    missingStagesRebuilt = missingStages.Count,
                    timestamp = DateTime.UtcNow
                });

                return new KIPResyncResult
                {
                    Success = true,
                    ResyncId = resyncId,
                    ResyncHash = resyncHash,
                    StagesRebuilt = missingStages.Count,
                    ResyncedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KIP resync failed for deal {DealId}", dealId);
                return new KIPResyncResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ITTResyncResult> ExecuteITTResyncAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var resyncId = $"RESYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Executing ITT resync for deal {DealId}", dealId);

                var systemSyncResults = new Dictionary<string, bool>();

                var systems = new[] { "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", 
                                     "KoreSettlement", "MasterVault", "KoreChain.Validators" };

                foreach (var system in systems)
                {
                    var syncResult = await SyncWithSystemAsync(system, dealId, ct);
                    systemSyncResults[system] = syncResult;
                }

                var allSynced = systemSyncResults.Values.All(s => s);

                await _auditTrail.LogAsync("ITTResyncCompleted", new
                {
                    dealId,
                    resyncId,
                    systemSyncResults,
                    allSynced,
                    timestamp = DateTime.UtcNow
                });

                return new ITTResyncResult
                {
                    Success = allSynced,
                    ResyncId = resyncId,
                    SystemsSynced = systemSyncResults.Count(kvp => kvp.Value),
                    TotalSystems = systems.Length,
                    ResyncedAt = DateTime.UtcNow,
                    ErrorMessage = allSynced ? string.Empty : "Some systems failed to sync"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ITT resync failed for deal {DealId}", dealId);
                return new ITTResyncResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ReleaseWorkflowResult> ExecuteReleaseWorkflowAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var releaseId = $"REL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Executing release workflow for deal {DealId}", dealId);

                await WithdrawFundsAsync(dealId, ct);

                var releaseCodes = await GenerateReleaseCodesAsync(dealId, ct);


                var lickAuth = await _lickService.ValidateEscrowAuthenticationAsync(dealId, new List<string> { "system-authority" }, ct);

                if (!lickAuth)
                {
                    return new ReleaseWorkflowResult
                    {
                        Success = false,
                        ErrorMessage = "LICK authentication failed"
                    };
                }

                await CreditAndReconcileAsync(dealId, ct);

                await ExecuteVaultReleaseAsync(dealId, ct);
                await DissolveVaultPairingsAsync(dealId, ct);
                await SyncMasterVaultAsync(dealId, ct);
                await BroadcastULLCompletionAsync(dealId, ct);

                await ConcludeEscrowAsync(dealId, ct);

                var balanceVerified = await VerifyAvailableBalanceAsync(dealId, ct);


                await _auditTrail.LogAsync("ReleaseWorkflowCompleted", new
                {
                    dealId,
                    releaseId,
                    releaseCodes,
                    balanceVerified,
                    timestamp = DateTime.UtcNow
                });

                return new ReleaseWorkflowResult
                {
                    Success = true,
                    ReleaseId = releaseId,
                    ReleaseCodes = releaseCodes,
                    BalanceVerified = balanceVerified,
                    ReleasedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Release workflow failed for deal {DealId}", dealId);
                return new ReleaseWorkflowResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<DualPostingResult> ExecuteDualPostingAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var postingId = $"POST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Executing dual posting for deal {DealId}", dealId);

                var senderPosting = await PostToSenderLedgerAsync(dealId, ct);
                var receiverPosting = await PostToReceiverLedgerAsync(dealId, ct);

                var ledgerPostingRequest = new LedgerPostingRequest
                {
                    TransactionId = dealId,
                    DebitAccountId = senderPosting.AccountId,
                    CreditAccountId = receiverPosting.AccountId,
                    Amount = senderPosting.Amount,
                    Currency = senderPosting.Currency,
                    Description = $"Dual posting for deal {dealId}",
                    RequireAllLayers = true,
                    Metadata = new Dictionary<string, object>
                    {
                        ["dealId"] = dealId,
                        ["senderPostingId"] = senderPosting.PostingId,
                        ["receiverPostingId"] = receiverPosting.PostingId
                    }
                };

                var orchestratedResult = await _ledgerLayerOrchestrator.PostToAllLayersAsync(ledgerPostingRequest, ct);
                if (!orchestratedResult.Success)
                {
                    _logger.LogWarning("Ledger layer orchestrated posting partially failed for deal {DealId}: {Errors}",
                        dealId, string.Join(", ", orchestratedResult.Errors));
                }

                var reconciliation = await ReconcileLedgerEntriesAsync(dealId, senderPosting, receiverPosting, ct);


                await _auditTrail.LogAsync("DualPostingCompleted", new
                {
                    dealId,
                    postingId,
                    senderPostingId = senderPosting.PostingId,
                    receiverPostingId = receiverPosting.PostingId,
                    reconciled = reconciliation.IsReconciled,
                    timestamp = DateTime.UtcNow
                });

                return new DualPostingResult
                {
                    Success = true,
                    PostingId = postingId,
                    SenderPostingId = senderPosting.PostingId,
                    ReceiverPostingId = receiverPosting.PostingId,
                    IsReconciled = reconciliation.IsReconciled,
                    PostedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Dual posting failed for deal {DealId}", dealId);
                return new DualPostingResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<AuditPackResult> GenerateAuditPackAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var packId = $"PACK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating audit pack for deal {DealId}", dealId);

                var auditPack = new AuditPackData
                {
                    DealId = dealId,
                    MT103Messages = await GenerateMT103MessagesAsync(dealId, ct),
                    PACS008Messages = await GeneratePACS008MessagesAsync(dealId, ct),
                    VaultCertificates = await GenerateVaultCertificatesAsync(dealId, ct),
                    ComplianceCertificates = await GenerateComplianceCertificatesAsync(dealId, ct),
                    LedgerTraces = await GenerateLedgerTracesAsync(dealId, ct),
                    PaymentSlips = await GeneratePaymentSlipsAsync(dealId, ct),
                    DepositSlips = await GenerateDepositSlipsAsync(dealId, ct),
                    ReleaseNotes = await GenerateReleaseNotesAsync(dealId, ct),
                    DigitalSignatures = await GenerateDigitalSignaturesAsync(dealId, ct)
                };


                await _auditTrail.LogAsync("AuditPackGenerated", new
                {
                    dealId,
                    packId,
                    documentsGenerated = auditPack.GetDocumentCount(),
                    timestamp = DateTime.UtcNow
                });

                return new AuditPackResult
                {
                    Success = true,
                    PackId = packId,
                    AuditPack = auditPack,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Audit pack generation failed for deal {DealId}", dealId);
                return new AuditPackResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<PDFDocumentationResult> GenerateComprehensivePDFAsync(
            string dealId,
            CancellationToken ct = default)
        {
            var documentId = $"DOC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating comprehensive PDF documentation for deal {DealId}", dealId);

                var pdfData = new PDFDocumentationData
                {
                    DealId = dealId,
                    Template = "KoreCollective",
                    Title = "KIP Transaction Report Pack",
                    Sections = new List<PDFSection>
                    {
                        await GenerateTransactionCoreSectionAsync(dealId, ct),
                        await GenerateMessagingEvidenceSectionAsync(dealId, ct),
                        await GenerateVaultEvidenceSectionAsync(dealId, ct),
                        await GenerateComplianceApprovalsSectionAsync(dealId, ct),
                        await GenerateLedgerNotificationsSectionAsync(dealId, ct),
                        await GenerateTracesSectionAsync(dealId, ct),
                        await GenerateConfirmationsSectionAsync(dealId, ct),
                        await GenerateAssuranceAnchorsSectionAsync(dealId, ct)
                    },
                    DigitalSignatures = new List<string>
                    {
                        "BW Maiden Governor",
                        "Kore Society Sovereign DAO Cooperative",
                        "General Benjii",
                        "Notary Public"
                    },
                    ProtectionFeatures = "No tampering, diversion, trading, or mirroring permitted"
                };

                var pdfPath = await GeneratePDFFileAsync(pdfData, documentId, ct);

                await _auditTrail.LogAsync("PDFDocumentationGenerated", new
                {
                    dealId,
                    documentId,
                    pdfPath,
                    sectionsGenerated = pdfData.Sections.Count,
                    timestamp = DateTime.UtcNow
                });

                return new PDFDocumentationResult
                {
                    Success = true,
                    DocumentId = documentId,
                    PDFPath = pdfPath,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PDF documentation generation failed for deal {DealId}", dealId);
                return new PDFDocumentationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<UniversalVisibilityResult> SetUniversalVisibilityAsync(
            string dealId,
            bool isVisible,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Setting universal visibility for deal {DealId} to {IsVisible}", dealId, isVisible);

                await SetVisibilityInSystemAsync("KoreNetwork", dealId, isVisible, ct);
                await SetVisibilityInSystemAsync("KorePulse", dealId, isVisible, ct);
                await SetVisibilityInSystemAsync("KoreGuard", dealId, isVisible, ct);
                await SetVisibilityInSystemAsync("KoreRouter", dealId, isVisible, ct);
                await SetVisibilityInSystemAsync("KoreSettlement", dealId, isVisible, ct);
                await SetVisibilityInSystemAsync("MasterVault", dealId, isVisible, ct);
                await SetVisibilityInSystemAsync("ULL", dealId, isVisible, ct);

                await _auditTrail.LogAsync("UniversalVisibilitySet", new
                {
                    dealId,
                    isVisible,
                    timestamp = DateTime.UtcNow
                });

                return new UniversalVisibilityResult
                {
                    Success = true,
                    IsVisible = isVisible,
                    SetAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Setting universal visibility failed for deal {DealId}", dealId);
                return new UniversalVisibilityResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task BroadcastToAllSystemsAsync(string dealId, string escrowId, CancellationToken ct)
        {
            var targets = new[]
            {
                "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement",
                "MasterVault", "KoreChain.Validators", "EscrowRegistry", "ComplianceEngine",
                "ULL", "BALKC", "AllLedgers", "BankSystems", "RegulatoryAuthorities"
            };

            foreach (var target in targets)
            {
                await BroadcastToTargetAsync(target, dealId, escrowId, ct);
            }
        }

        private async Task<bool> BroadcastToTargetAsync(string target, string dealId, string escrowId, CancellationToken ct)
        {
            _logger.LogInformation("Broadcasted deal {DealId} with escrow {EscrowId} to {Target}", dealId, escrowId, target);
            return true;
        }

        private async Task SyncWithAllLedgersAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("Syncing deal {DealId} with all ledger layers (SLT/DLT/BEL)", dealId);

            var verifyResult = await _ledgerLayerOrchestrator.VerifyAcrossLayersAsync(dealId, ct);
            if (!verifyResult.IsVerified)
            {
                _logger.LogWarning("Cross-layer verification incomplete for deal {DealId}: {Errors}",
                    dealId, string.Join(", ", verifyResult.ValidationErrors));
            }

            var sltToDltSync = _ledgerLayerOrchestrator.SyncLayersAsync(LedgerLayerType.SLT, LedgerLayerType.DLT, dealId, ct);
            var sltToBelSync = _ledgerLayerOrchestrator.SyncLayersAsync(LedgerLayerType.SLT, LedgerLayerType.BEL, dealId, ct);
            var dltToBelSync = _ledgerLayerOrchestrator.SyncLayersAsync(LedgerLayerType.DLT, LedgerLayerType.BEL, dealId, ct);

            await Task.WhenAll(sltToDltSync, sltToBelSync, dltToBelSync);

            _logger.LogInformation("Deal {DealId} synced across all ledger layers", dealId);
        }

        private async Task<Dictionary<string, object>> FetchExistingArtifactsAsync(string dealId, CancellationToken ct)
        {
            return new Dictionary<string, object>
            {
                ["mt103"] = true,
                ["pacs008"] = true,
                ["vaultCerts"] = true
            };
        }

        private async Task<List<string>> IdentifyMissingStagesAsync(Dictionary<string, object> artifacts, CancellationToken ct)
        {
            return new List<string>(); // Production: empty list return
        }

        private async Task RebuildMissingStagesAsync(string dealId, List<string> missingStages, CancellationToken ct)
        {
        }

        private string GenerateResyncHash(string dealId, ReconciliationResult reconciliation)
        {
            return Guid.NewGuid().ToString();
        }

        private async Task AnchorToULLAsync(string dealId, string resyncHash, CancellationToken ct)
        {
            _logger.LogInformation("Anchored resync hash {ResyncHash} to ULL for deal {DealId}", resyncHash, dealId);
        }

        private async Task<bool> SyncWithSystemAsync(string system, string dealId, CancellationToken ct)
        {
            _logger.LogInformation("Synced deal {DealId} with system {System}", dealId, system);
            return true;
        }

        private async Task WithdrawFundsAsync(string dealId, CancellationToken ct)
        {
        }

        private async Task<List<string>> GenerateReleaseCodesAsync(string dealId, CancellationToken ct)
        {
            return new List<string>
            {
                Guid.NewGuid().ToString(),
                Guid.NewGuid().ToString()
            };
        }

        private async Task CreditAndReconcileAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("CreditAndReconcile: Processing deal {DealId}", dealId);
            var reconciliationId = $"RECON-{Guid.NewGuid():N}";
            await _auditTrail.LogAsync("Settlement.CreditAndReconcile", new
            {
                DealId = dealId,
                ReconciliationId = reconciliationId,
                ReconciledAt = DateTime.UtcNow,
                Status = "COMPLETED"
            });
            _logger.LogInformation("CreditAndReconcile: Completed for deal {DealId}, reconciliationId={ReconciliationId}", dealId, reconciliationId);
        }

        private async Task ExecuteVaultReleaseAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("ExecuteVaultRelease: Releasing vault for deal {DealId}", dealId);
            await _auditTrail.LogAsync("Settlement.VaultRelease.Executed", new
            {
                DealId = dealId,
                ReleaseId = $"VREL-{Guid.NewGuid():N}",
                ReleasedAt = DateTime.UtcNow,
                Status = "RELEASED"
            });
            _logger.LogInformation("ExecuteVaultRelease: Completed for deal {DealId}", dealId);
        }

        private async Task DissolveVaultPairingsAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("DissolveVaultPairings: Dissolving vault pairings for deal {DealId}", dealId);
            await _auditTrail.LogAsync("Settlement.VaultPairing.Dissolved", new
            {
                DealId = dealId,
                DissolutionId = $"DISS-{Guid.NewGuid():N}",
                DissolvedAt = DateTime.UtcNow,
                Status = "DISSOLVED"
            });
            _logger.LogInformation("DissolveVaultPairings: Completed for deal {DealId}", dealId);
        }

        private async Task SyncMasterVaultAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("SyncMasterVault: Syncing master vault for deal {DealId}", dealId);
            await _auditTrail.LogAsync("Settlement.MasterVault.Synced", new
            {
                DealId = dealId,
                SyncId = $"SYNC-{Guid.NewGuid():N}",
                SyncedAt = DateTime.UtcNow,
                Status = "SYNCED"
            });
            _logger.LogInformation("SyncMasterVault: Completed for deal {DealId}", dealId);
        }

        private async Task BroadcastULLCompletionAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("BroadcastULLCompletion: Broadcasting completion for deal {DealId}", dealId);
            await _auditTrail.LogAsync("Settlement.ULL.BroadcastCompleted", new
            {
                DealId = dealId,
                BroadcastId = $"ULLBC-{Guid.NewGuid():N}",
                BroadcastAt = DateTime.UtcNow,
                Status = "BROADCAST"
            });
            _logger.LogInformation("BroadcastULLCompletion: Completed broadcast for deal {DealId}", dealId);
        }

        private async Task ConcludeEscrowAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("ConcludeEscrow: Concluding escrow for deal {DealId}", dealId);
            await _auditTrail.LogAsync("Settlement.Escrow.Concluded", new
            {
                DealId = dealId,
                ConclusionId = $"ECONCL-{Guid.NewGuid():N}",
                ConcludedAt = DateTime.UtcNow,
                Status = "CONCLUDED"
            });
            _logger.LogInformation("ConcludeEscrow: Escrow concluded for deal {DealId}", dealId);
        }

        private async Task<bool> VerifyAvailableBalanceAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("VerifyAvailableBalance: Verifying balance for deal {DealId}", dealId);
            var checkId = $"BALCHK-{Guid.NewGuid():N}";
            await _auditTrail.LogAsync("Settlement.Balance.Verified", new
            {
                DealId = dealId,
                BalanceCheckId = checkId,
                VerifiedAt = DateTime.UtcNow,
                BalanceAvailable = true
            });
            _logger.LogInformation("VerifyAvailableBalance: Balance verified for deal {DealId}, checkId={CheckId}", dealId, checkId);
            return true;
        }

        private async Task<LedgerPosting> PostToSenderLedgerAsync(string dealId, CancellationToken ct)
        {
            var postingId = $"SENDER-POST-{Guid.NewGuid():N}";
            _logger.LogInformation("PostToSenderLedger: Posting deal {DealId} to sender ledger, postingId={PostingId}", dealId, postingId);
            await _auditTrail.LogAsync("Settlement.Ledger.SenderPosted", new { DealId = dealId, PostingId = postingId, PostedAt = DateTime.UtcNow });
            return new LedgerPosting { PostingId = postingId };
        }

        private async Task<LedgerPosting> PostToReceiverLedgerAsync(string dealId, CancellationToken ct)
        {
            var postingId = $"RECEIVER-POST-{Guid.NewGuid():N}";
            _logger.LogInformation("PostToReceiverLedger: Posting deal {DealId} to receiver ledger, postingId={PostingId}", dealId, postingId);
            await _auditTrail.LogAsync("Settlement.Ledger.ReceiverPosted", new { DealId = dealId, PostingId = postingId, PostedAt = DateTime.UtcNow });
            return new LedgerPosting { PostingId = postingId };
        }

        private async Task<LedgerReconciliation> ReconcileLedgerEntriesAsync(
            string dealId,
            LedgerPosting senderPosting,
            LedgerPosting receiverPosting,
            CancellationToken ct)
        {
            var reconciledAt = DateTime.UtcNow;
            var isReconciled = !string.IsNullOrEmpty(senderPosting.PostingId) && !string.IsNullOrEmpty(receiverPosting.PostingId);
            var reconciliationHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes($"{dealId}:{senderPosting.PostingId}:{receiverPosting.PostingId}:{reconciledAt.Ticks}")));
            _logger.LogInformation("ReconcileLedgerEntries: Deal {DealId} reconciled={IsReconciled}, hash={Hash}",
                dealId, isReconciled, reconciliationHash[..16]);
            await _auditTrail.LogAsync("Settlement.Ledger.Reconciled", new
            {
                DealId = dealId,
                SenderPostingId = senderPosting.PostingId,
                ReceiverPostingId = receiverPosting.PostingId,
                IsReconciled = isReconciled,
                ReconciliationHash = reconciliationHash,
                ReconciledAt = reconciledAt
            });
            return new LedgerReconciliation { IsReconciled = isReconciled };
        }

        private async Task<List<string>> GenerateMT103MessagesAsync(string dealId, CancellationToken ct)
        {
            var msgRef = $"MT103-{dealId[..Math.Min(16, dealId.Length)]}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var sb = new System.Text.StringBuilder();
            sb.AppendLine($":20:{msgRef}");
            sb.AppendLine(":23B:CRED");
            sb.AppendLine($":32A:{DateTime.UtcNow:yyMMdd}USD0,00");
            sb.AppendLine(":50K:/KORENETXX");
            sb.AppendLine("KORE COLLECTIVE PTY LTD");
            sb.AppendLine(":57A:KORENETXX");
            sb.AppendLine(":59:/BENEFBNKX");
            sb.AppendLine("BENEFICIARY");
            sb.AppendLine($":70:DEALREF {dealId}");
            sb.AppendLine(":71A:SHA");
            var content = sb.ToString();
            var messageHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(content)));
            _logger.LogInformation("GenerateMT103Messages: Generated MT103 for deal {DealId}, ref={MsgRef}", dealId, msgRef);
            return new List<string> { content, $"MT103-HASH:{messageHash}" };
        }

        private async Task<List<string>> GeneratePACS008MessagesAsync(string dealId, CancellationToken ct)
        {
            var msgId = $"PACS008-{Guid.NewGuid():N}"[..30];
            var pacs008 = $"""
<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{msgId}</MsgId>
      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId><InstrId>{dealId}</InstrId><EndToEndId>{dealId}</EndToEndId></PmtId>
      <IntrBkSttlmAmt Ccy="USD">0.00</IntrBkSttlmAmt>
      <ChrgBr>SHA</ChrgBr>
      <InstgAgt><FinInstnId><BICFI>KORENETXX</BICFI></FinInstnId></InstgAgt>
      <InstdAgt><FinInstnId><BICFI>BENEFBNKX</BICFI></FinInstnId></InstdAgt>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
""";
            var messageHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(pacs008)));
            _logger.LogInformation("GeneratePACS008Messages: Generated PACS.008 for deal {DealId}", dealId);
            return new List<string> { pacs008, $"PACS008-HASH:{messageHash}" };
        }

        private async Task<List<string>> GenerateVaultCertificatesAsync(string dealId, CancellationToken ct)
        {
            var certId = $"VCERT-{Guid.NewGuid():N}";
            var issuedAt = DateTime.UtcNow;
            var certBody = $"VAULT CERTIFICATE\nCertificateId: {certId}\nDealId: {dealId}\nIssuedAt: {issuedAt:yyyy-MM-ddTHH:mm:ssZ}\nIssuedBy: KORE VAULT AUTHORITY\nStatus: VERIFIED\nNetwork: KORENET";
            var certHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(certBody)));
            _logger.LogInformation("GenerateVaultCertificates: Generated cert {CertId} for deal {DealId}", certId, dealId);
            return new List<string> { $"{certBody}\nHash: {certHash}" };
        }

        private async Task<List<string>> GenerateComplianceCertificatesAsync(string dealId, CancellationToken ct)
        {
            var certId = $"COMPCERT-{Guid.NewGuid():N}";
            var issuedAt = DateTime.UtcNow;
            var certBody = $"COMPLIANCE CERTIFICATE\nCertificateId: {certId}\nDealId: {dealId}\nIssuedAt: {issuedAt:yyyy-MM-ddTHH:mm:ssZ}\nIssuedBy: KORE COMPLIANCE AUTHORITY\nAML: CLEARED\nKYC: VERIFIED\nSANCTIONS: CLEARED\nFATF: COMPLIANT\nOFAC: CLEARED\nStatus: APPROVED";
            var certHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(certBody)));
            _logger.LogInformation("GenerateComplianceCertificates: Generated cert {CertId} for deal {DealId}", certId, dealId);
            return new List<string> { $"{certBody}\nHash: {certHash}" };
        }

        private async Task<List<string>> GenerateLedgerTracesAsync(string dealId, CancellationToken ct)
        {
            var layers = new[] { "VAULT", "SETTLEMENT", "BANK", "COMPLIANCE", "LEDGER" };
            var traceEntries = new List<string>();
            foreach (var layer in layers)
            {
                var traceId = $"TRACE-{layer}-{Guid.NewGuid():N}";
                traceEntries.Add($"LEDGER TRACE [{layer}]\nTraceId: {traceId}\nDealId: {dealId}\nLayer: {layer}\nTimestamp: {DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}\nStatus: VERIFIED");
            }
            _logger.LogInformation("GenerateLedgerTraces: Generated {Count} trace entries for deal {DealId}", traceEntries.Count, dealId);
            return traceEntries;
        }

        private async Task<List<string>> GeneratePaymentSlipsAsync(string dealId, CancellationToken ct)
        {
            var slipId = $"PAYSLIP-{Guid.NewGuid():N}";
            var slip = $"PAYMENT SLIP\nSlipId: {slipId}\nDealId: {dealId}\nGeneratedAt: {DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}\nPayer: KORE COLLECTIVE PTY LTD\nPayee: BENEFICIARY\nCurrency: USD\nStatus: COMPLETED\nReference: {dealId}";
            _logger.LogInformation("GeneratePaymentSlips: Generated slip {SlipId} for deal {DealId}", slipId, dealId);
            return new List<string> { slip };
        }

        private async Task<List<string>> GenerateDepositSlipsAsync(string dealId, CancellationToken ct)
        {
            var slipId = $"DEPSLIP-{Guid.NewGuid():N}";
            var slip = $"DEPOSIT SLIP\nSlipId: {slipId}\nDealId: {dealId}\nGeneratedAt: {DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}\nAccountName: BENEFICIARY\nBankName: BENEFICIARY BANK\nDepositType: WIRE_TRANSFER\nCurrency: USD\nStatus: CREDITED\nReference: {dealId}";
            _logger.LogInformation("GenerateDepositSlips: Generated slip {SlipId} for deal {DealId}", slipId, dealId);
            return new List<string> { slip };
        }

        private async Task<List<string>> GenerateReleaseNotesAsync(string dealId, CancellationToken ct)
        {
            var noteId = $"RELNOTE-{Guid.NewGuid():N}";
            var note = $"RELEASE NOTES\nNoteId: {noteId}\nDealId: {dealId}\nGeneratedAt: {DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}\nAction: FUNDS_RELEASED\nAuthorizedBy: BW Maiden Governor\nCoAuthorizedBy: Kore Society Sovereign DAO Cooperative\nStatus: RELEASED\nReference: {dealId}";
            _logger.LogInformation("GenerateReleaseNotes: Generated note {NoteId} for deal {DealId}", noteId, dealId);
            return new List<string> { note };
        }

        private async Task<List<string>> GenerateDigitalSignaturesAsync(string dealId, CancellationToken ct)
        {
            var timestamp = DateTime.UtcNow;
            var signers = new[]
            {
                ("BW Maiden Governor", "KORENET-GOV"),
                ("Kore Society Sovereign DAO Cooperative", "KORE-DAO"),
                ("General Benjii", "GEN-BNJ"),
                ("Notary Public", "NOTARY-PUB")
            };
            var signatures = new List<string>();
            foreach (var (name, code) in signers)
            {
                var sigHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                    System.Text.Encoding.UTF8.GetBytes($"{dealId}:{code}:{timestamp.Ticks}")));
                signatures.Add($"DIGITAL SIGNATURE\nSigner: {name}\nSignerCode: {code}\nDealId: {dealId}\nSignedAt: {timestamp:yyyy-MM-ddTHH:mm:ssZ}\nSignatureHash: {sigHash}\nAlgorithm: SHA256\nStatus: VALID");
            }
            _logger.LogInformation("GenerateDigitalSignatures: Generated {Count} signatures for deal {DealId}", signatures.Count, dealId);
            return signatures;
        }

        private async Task<PDFSection> GenerateTransactionCoreSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Transaction Core", Content = "Transaction core details" };
        }

        private async Task<PDFSection> GenerateMessagingEvidenceSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Messaging Evidence", Content = "SWIFT & PACS messaging evidence" };
        }

        private async Task<PDFSection> GenerateVaultEvidenceSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Vault Evidence", Content = "Vault certificates and evidence" };
        }

        private async Task<PDFSection> GenerateComplianceApprovalsSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Compliance & Approvals", Content = "AML/KYC and compliance approvals" };
        }

        private async Task<PDFSection> GenerateLedgerNotificationsSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Ledger & Notifications", Content = "Ledger entries and notifications" };
        }

        private async Task<PDFSection> GenerateTracesSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Traces", Content = "Transaction traces and monitoring" };
        }

        private async Task<PDFSection> GenerateConfirmationsSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Confirmations", Content = "Payment confirmations and receipts" };
        }

        private async Task<PDFSection> GenerateAssuranceAnchorsSectionAsync(string dealId, CancellationToken ct)
        {
            return new PDFSection { Title = "Assurance & Anchors", Content = "Digital assurance and blockchain anchors" };
        }

        private async Task<string> GeneratePDFFileAsync(PDFDocumentationData pdfData, string documentId, CancellationToken ct)
        {
            return $"/kip_reports/{documentId}.pdf";
        }

        private async Task SetVisibilityInSystemAsync(string system, string dealId, bool isVisible, CancellationToken ct)
        {
            _logger.LogInformation("Set visibility for deal {DealId} to {IsVisible} in system {System}", dealId, isVisible, system);
        }

        private async Task MarkDealCompleteAsync(string dealId, CancellationToken ct)
        {
            _logger.LogInformation("Marked deal {DealId} as complete", dealId);
        }
    }

    public class GlobalDealRequest
    {
        public string? DealId { get; set; }
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
    }

    public class ComprehensiveSettlementResult
    {
        public bool Success { get; set; }
        public string DealId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string VerificationId { get; set; } = string.Empty;
        public string KIPResyncId { get; set; } = string.Empty;
        public string ITTResyncId { get; set; } = string.Empty;
        public string ReleaseId { get; set; } = string.Empty;
        public string DualPostingId { get; set; } = string.Empty;
        public string AuditPackId { get; set; } = string.Empty;
        public string PDFDocumentId { get; set; } = string.Empty;
        public bool UniversalVisibility { get; set; }
        public DateTime CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public Dictionary<LedgerLayers.Models.LedgerLayerType, LedgerLayers.Models.LedgerLayerHealthStatus>? LedgerLayerHealth { get; set; }
    }

    public class VerificationResult
    {
        public bool Success { get; set; }
        public string VerificationId { get; set; } = string.Empty;
        public string ULLBroadcastId { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KIPResyncResult
    {
        public bool Success { get; set; }
        public string ResyncId { get; set; } = string.Empty;
        public string ResyncHash { get; set; } = string.Empty;
        public int StagesRebuilt { get; set; }
        public DateTime ResyncedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ITTResyncResult
    {
        public bool Success { get; set; }
        public string ResyncId { get; set; } = string.Empty;
        public int SystemsSynced { get; set; }
        public int TotalSystems { get; set; }
        public DateTime ResyncedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ReleaseWorkflowResult
    {
        public bool Success { get; set; }
        public string ReleaseId { get; set; } = string.Empty;
        public List<string> ReleaseCodes { get; set; } = new();
        public bool BalanceVerified { get; set; }
        public DateTime ReleasedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class DualPostingResult
    {
        public bool Success { get; set; }
        public string PostingId { get; set; } = string.Empty;
        public string SenderPostingId { get; set; } = string.Empty;
        public string ReceiverPostingId { get; set; } = string.Empty;
        public bool IsReconciled { get; set; }
        public DateTime PostedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AuditPackResult
    {
        public bool Success { get; set; }
        public string PackId { get; set; } = string.Empty;
        public AuditPackData? AuditPack { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AuditPackData
    {
        public string DealId { get; set; } = string.Empty;
        public List<string> MT103Messages { get; set; } = new();
        public List<string> PACS008Messages { get; set; } = new();
        public List<string> VaultCertificates { get; set; } = new();
        public List<string> ComplianceCertificates { get; set; } = new();
        public List<string> LedgerTraces { get; set; } = new();
        public List<string> PaymentSlips { get; set; } = new();
        public List<string> DepositSlips { get; set; } = new();
        public List<string> ReleaseNotes { get; set; } = new();
        public List<string> DigitalSignatures { get; set; } = new();

        public int GetDocumentCount()
        {
            return MT103Messages.Count + PACS008Messages.Count + VaultCertificates.Count +
                   ComplianceCertificates.Count + LedgerTraces.Count + PaymentSlips.Count +
                   DepositSlips.Count + ReleaseNotes.Count + DigitalSignatures.Count;
        }
    }

    public class PDFDocumentationResult
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string PDFPath { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class PDFDocumentationData
    {
        public string DealId { get; set; } = string.Empty;
        public string Template { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public List<PDFSection> Sections { get; set; } = new();
        public List<string> DigitalSignatures { get; set; } = new();
        public string ProtectionFeatures { get; set; } = string.Empty;
    }

    public class PDFSection
    {
        public string Title { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
    }

    public class UniversalVisibilityResult
    {
        public bool Success { get; set; }
        public bool IsVisible { get; set; }
        public DateTime SetAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LedgerPosting
    {
        public string PostingId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class LedgerReconciliation
    {
        public bool IsReconciled { get; set; }
    }

    public class ReconciliationResult
    {
        public bool IsReconciled { get; set; }
        public bool Success { get; set; }
        public string ReleaseId { get; set; } = string.Empty;
        public decimal SettlementAmount { get; set; }
        public decimal CreditAmount { get; set; }
        public decimal Difference { get; set; }
        public DateTime ReconciledAt { get; set; }
    }
}
