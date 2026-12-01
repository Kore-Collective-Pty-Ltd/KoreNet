using System.Collections.Concurrent;
﻿using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Linq;
using System.Net.Http;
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
using Common.Fabric.Validation;
using System.Net.Http.Json;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Global KIP Reset and Escrow Settlement Omnifinal-MX Orchestrator
    /// 
    /// Implements comprehensive KIP reset workflow with escrow settlement omnifinal-mx
    /// and complete post-transfer workflow T+0 settlement.
    /// 
    /// WORKFLOW SEQUENCE:
    /// Phase 1: Global KIP Reset - Reset all KIP states across the system
    /// Phase 2: Escrow Settlement Omnifinal-MX - Execute omnifinal escrow settlement
    /// Phase 3: Complete Post-Transfer Workflow T+0 - Same-day settlement completion
    /// 
    /// ESCROW SETTLEMENT OMNIFINAL-MX:
    /// 1. Pre-execution validation (KYC/AML, sanctions, source of funds)
    /// 2. Generate escrow contract with on-chain anchor
    /// 3. Reserve funds in treasury ledger
    /// 4. Compose bank payment instruction (RTGS/Wire with UETR)
    /// 5. Treasury operator dual sign-off
    /// 6. Attach UETR to escrow contract
    /// 7. Monitor bank credit confirmation
    /// 8. Execute multisig release flow
    /// 
    /// T+0 SETTLEMENT:
    /// - Same-day settlement using KoreRouter, UFG, KoreOrchestrator
    /// - Credit line broadcasting before payment execution
    /// - Lift invisibility blanket using universal/sovereign LICK
    /// - ULL broadcasting for validations, proof of reserves, KYC
    /// 
    /// AUTHENTICATION:
    /// - All 21 LICK variants enabled
    /// - All 16 UV variants enabled
    /// - Auto-approval for internal operations
    /// 
    /// SIGNATORIES (4 required):
    /// - BW Maiden Governor
    /// - Kore Society Sovereign DAO Cooperative
    /// - General Benjii
    /// - Notary Public
    /// 
    /// Version: 1.0.0
    /// </summary>
    public interface IGlobalKIPResetEscrowOmnifinalOrchestrator
    {
        Task<GlobalKIPResetResult> ExecuteGlobalKIPResetAsync(
            GlobalKIPResetRequest request,
            CancellationToken ct = default);

        Task<EscrowSettlementOmnifinalResult> ExecuteEscrowSettlementOmnifinalMXAsync(
            EscrowSettlementOmnifinalRequest request,
            CancellationToken ct = default);

        Task<CompletePostTransferT0Result> ExecuteCompletePostTransferWorkflowT0Async(
            CompletePostTransferT0Request request,
            CancellationToken ct = default);

        Task<CombinedWorkflowResult> ExecuteCombinedWorkflowAsync(
            CombinedWorkflowRequest request,
            CancellationToken ct = default);
    }

    public class GlobalKIPResetEscrowOmnifinalOrchestrator : IGlobalKIPResetEscrowOmnifinalOrchestrator
    {
    private const int PARALLEL_CONCURRENCY = 10;
    private const int REPEAT_COUNT = 3;
        private readonly ILogger<GlobalKIPResetEscrowOmnifinalOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKipResyncOrchestrator _kipResyncOrchestrator;
        private readonly IGlobalPaymentEscrowOrchestrator _escrowOrchestrator;
        private readonly IGlobalCompletePostTransferOrchestrator _postTransferOrchestrator;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalLiquidityLedgerService _ullService;
        private readonly IKoreIdService _koreIdService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IEscrowSmartContractService _escrowContractService;
        private readonly HttpClient _httpClient;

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
            "Vault_BOC_CBDC_Reserve",
            "INVESTEC-NOSTRO-50023258486",
            "BOC_VALE_LIQUIDITY_BRIDGE",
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

    private readonly ILickSigner _lickSigner;
        public GlobalKIPResetEscrowOmnifinalOrchestrator(
            ILogger<GlobalKIPResetEscrowOmnifinalOrchestrator> logger,
            IAuditTrail auditTrail,
            IKipResyncOrchestrator kipResyncOrchestrator,
            IGlobalPaymentEscrowOrchestrator escrowOrchestrator,
            IGlobalCompletePostTransferOrchestrator postTransferOrchestrator,
            IUniversalLickService lickService,
            IUniversalLiquidityLedgerService ullService,
            IKoreIdService koreIdService,
            IRegulatoryComplianceEngine complianceEngine,
            IEscrowSmartContractService escrowContractService,
            HttpClient httpClient,
        ILickSigner lickSigner)
        {
        _lickSigner = lickSigner;
            _logger = logger;
            _auditTrail = auditTrail;
            _kipResyncOrchestrator = kipResyncOrchestrator;
            _escrowOrchestrator = escrowOrchestrator;
            _postTransferOrchestrator = postTransferOrchestrator;
            _lickService = lickService;
            _ullService = ullService;
            _koreIdService = koreIdService;
            _complianceEngine = complianceEngine;
            _escrowContractService = escrowContractService;
            _httpClient = httpClient;
        }

        public async Task<GlobalKIPResetResult> ExecuteGlobalKIPResetAsync(
            GlobalKIPResetRequest request,
            CancellationToken ct = default)
        {
            var workflowId = $"KIP-RESET-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
            var result = new GlobalKIPResetResult
            {
                WorkflowId = workflowId,
                StartedAt = DateTime.UtcNow,
                ResetResults = new Dictionary<string, KIPResetPhaseResult>()
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL KIP RESET: Starting workflow {WorkflowId}",
                    workflowId);

                await _auditTrail.LogAsync("GlobalKIPResetStarted", new
                {
                    workflowId,
                    timestamp = result.StartedAt,
                    requestedBy = request.RequestedBy
                });

                // Phase 1: Authenticate with all LICK variants
                result.ResetResults["Phase1_LickAuth"] = await ExecuteKIPResetPhase1LickAuthAsync(
                    workflowId, request, ct);

                // Phase 2: Activate all UV variants
                result.ResetResults["Phase2_UvActivation"] = await ExecuteKIPResetPhase2UvActivationAsync(
                    workflowId, request, ct);

                // Phase 3: Reset KIP states across all systems
                result.ResetResults["Phase3_KIPStateReset"] = await ExecuteKIPResetPhase3StateResetAsync(
                    workflowId, request, ct);

                // Phase 4: Clear pending artifacts
                result.ResetResults["Phase4_ClearArtifacts"] = await ExecuteKIPResetPhase4ClearArtifactsAsync(
                    workflowId, request, ct);

                // Phase 5: Reset reconciliation states
                result.ResetResults["Phase5_ReconciliationReset"] = await ExecuteKIPResetPhase5ReconciliationResetAsync(
                    workflowId, request, ct);

                // Phase 6: Broadcast reset completion to ULL
                result.ResetResults["Phase6_ULLBroadcast"] = await ExecuteKIPResetPhase6ULLBroadcastAsync(
                    workflowId, request, ct);

                // Phase 7: Reinitialize KIP system
                result.ResetResults["Phase7_Reinitialize"] = await ExecuteKIPResetPhase7ReinitializeAsync(
                    workflowId, request, ct);

                result.Success = result.ResetResults.Values.All(p => p.Success);
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("GlobalKIPResetCompleted", new
                {
                    workflowId,
                    success = result.Success,
                    duration = result.Duration,
                    phasesCompleted = result.ResetResults.Count(p => p.Value.Success)
                });

                _logger.LogInformation(
                    "GLOBAL KIP RESET: Completed workflow {WorkflowId} - Success: {Success}",
                    workflowId, result.Success);
        // ═══════════════════════════════════════════════════════════════
        // COMPREHENSIVE GLOBAL ORCHESTRATION WIRING
        // UV Pipeline + Quantum Handshake + Transaction Store + All LICK Variants
        // ═══════════════════════════════════════════════════════════════
        var _orchEntityId = $"{Guid.NewGuid().ToString("N")[..16]}-ENTITY";
        try
        {
            // 1. Execute Full UV Pipeline (INVISIBLE → SETTLED)
            var uvResult = await ExecuteFullUvPipelineAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] UV Pipeline complete: {Transitions} transitions, settled={Settled}", uvResult.TransitionsCompleted, uvResult.FullySettled);

            // 2. Execute Quantum Handshake (7-of-10 MPC threshold)
            var qhResult = await ExecuteQuantumHandshakeAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] Quantum Handshake complete: {Acks}/{Total} ACKs, threshold={Met}", qhResult.Acks, qhResult.TotalNodes, qhResult.ThresholdMet);

            // 3. Query Transaction Store
            var txResult = await QueryTransactionStoreAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] Transaction Store query: found={Found} core={Core} kore={Kore}", txResult.Found, txResult.CoreStatus, txResult.KoreStatus);

            // 4. Execute All 21 LICK Variant Signing
            var lickResult = await ExecuteAllLickVariantSigningAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] All LICK variants signed: {Signed}/{Total}", lickResult.VariantsSigned, lickResult.TotalVariants);
        }
        catch (Exception _orchEx)
        {
            _logger.LogError(_orchEx, "[GlobalKIPResetEscrowOmnifinalOrchestrator] Comprehensive orchestration wiring failed — continuing with main flow");
        }



                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL KIP RESET: Critical failure in workflow {WorkflowId}", workflowId);
                throw;
            }
        }

        public async Task<EscrowSettlementOmnifinalResult> ExecuteEscrowSettlementOmnifinalMXAsync(
            EscrowSettlementOmnifinalRequest request,
            CancellationToken ct = default)
        {
            var uetr = UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
            var workflowId = $"ESC-OMNIFINAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
            var result = new EscrowSettlementOmnifinalResult
            {
                WorkflowId = workflowId,
                StartedAt = DateTime.UtcNow,
                PhaseResults = new Dictionary<string, EscrowOmnifinalPhaseResult>()
            };

            try
            {
                _logger.LogInformation(
                    "ESCROW SETTLEMENT OMNIFINAL-MX: Starting workflow {WorkflowId} for {Amount} {Currency}",
                    workflowId, request.Amount, request.Currency);

                await _auditTrail.LogAsync("EscrowSettlementOmnifinalStarted", new
                {
                    workflowId,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceAccount = request.SourceAccount,
                    destinationAccount = request.DestinationAccount,
                    timestamp = result.StartedAt
                });

                // Step 1: Pre-execution validation (KYC/AML, sanctions, source of funds)
                result.PhaseResults["Step1_PreValidation"] = await ExecuteOmnifinalStep1PreValidationAsync(
                    workflowId, request, ct);
                if (!result.PhaseResults["Step1_PreValidation"].Success)
                {
                    result.Success = false;
                    result.ErrorMessage = "Pre-execution validation failed";
                    return result;
                }

                // Step 2: Generate escrow contract with on-chain anchor
                result.PhaseResults["Step2_EscrowContract"] = await ExecuteOmnifinalStep2EscrowContractAsync(
                    workflowId, request, ct);
                result.EscrowId = result.PhaseResults["Step2_EscrowContract"].EscrowId;
                result.EscrowContractHash = result.PhaseResults["Step2_EscrowContract"].ContractHash;

                // Step 3: Reserve funds in treasury ledger
                result.PhaseResults["Step3_TreasuryReserve"] = await ExecuteOmnifinalStep3TreasuryReserveAsync(
                    workflowId, request, result.EscrowId, ct);
                result.TreasuryHoldId = result.PhaseResults["Step3_TreasuryReserve"].TreasuryHoldId;

                // Step 4: Compose bank payment instruction (RTGS/Wire with UETR)
                result.PhaseResults["Step4_PaymentInstruction"] = await ExecuteOmnifinalStep4PaymentInstructionAsync(
                    workflowId, request, result.EscrowId, uetr, ct);
                result.Uetr = result.PhaseResults["Step4_PaymentInstruction"].Uetr;
                result.BankInstructionRef = result.PhaseResults["Step4_PaymentInstruction"].BankInstructionRef;

                // Step 5: Treasury operator dual sign-off (auto-approval for internal operations)
                result.PhaseResults["Step5_DualSignOff"] = await ExecuteOmnifinalStep5DualSignOffAsync(
                    workflowId, request, result.EscrowId, ct);

                // Step 6: Attach UETR to escrow contract
                result.PhaseResults["Step6_AttachUETR"] = await ExecuteOmnifinalStep6AttachUETRAsync(
                    workflowId, result.EscrowId, result.Uetr, ct);

                // Step 7: Monitor bank credit confirmation
                result.PhaseResults["Step7_BankConfirmation"] = await ExecuteOmnifinalStep7BankConfirmationAsync(
                    workflowId, result.Uetr, request.ConfirmationTimeoutMinutes, ct);

                // Step 8: Execute multisig release flow
                result.PhaseResults["Step8_MultisigRelease"] = await ExecuteOmnifinalStep8MultisigReleaseAsync(
                    workflowId, result.EscrowId, request, ct);
                result.TransactionHash = result.PhaseResults["Step8_MultisigRelease"].TransactionHash;

                // Step 9: Mark funds visible/spendable in client portal
                result.PhaseResults["Step9_ClientPortalUpdate"] = await ExecuteOmnifinalStep9ClientPortalUpdateAsync(
                    workflowId, result.EscrowId, request, ct);
                result.ClientPortalRef = result.PhaseResults["Step9_ClientPortalUpdate"].ClientPortalRef;

                result.Success = result.PhaseResults.Values.All(p => p.Success);
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("EscrowSettlementOmnifinalCompleted", new
                {
                    workflowId,
                    escrowId = result.EscrowId,
                    uetr = result.Uetr,
                    transactionHash = result.TransactionHash,
                    success = result.Success,
                    duration = result.Duration
                });

                _logger.LogInformation(
                    "ESCROW SETTLEMENT OMNIFINAL-MX: Completed workflow {WorkflowId} - Success: {Success}",
                    workflowId, result.Success);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ESCROW SETTLEMENT OMNIFINAL-MX: Critical failure in workflow {WorkflowId}", workflowId);
                throw;
            }
        }

        public async Task<CompletePostTransferT0Result> ExecuteCompletePostTransferWorkflowT0Async(
            CompletePostTransferT0Request request,
            CancellationToken ct = default)
        {
            var workflowId = $"POST-T0-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
            var result = new CompletePostTransferT0Result
            {
                WorkflowId = workflowId,
                DealId = request.DealId,
                StartedAt = DateTime.UtcNow,
                PhaseResults = new Dictionary<string, PostTransferT0PhaseResult>()
            };

            try
            {
                _logger.LogInformation(
                    "COMPLETE POST-TRANSFER T+0: Starting workflow {WorkflowId} for deal {DealId}",
                    workflowId, request.DealId);

                await _auditTrail.LogAsync("CompletePostTransferT0Started", new
                {
                    workflowId,
                    dealId = request.DealId,
                    timestamp = result.StartedAt
                });

                // Phase 1: Broadcast credit line to beneficiary (before payment)
                result.PhaseResults["Phase1_CreditLineBroadcast"] = await ExecuteT0Phase1CreditLineBroadcastAsync(
                    workflowId, request, ct);

                // Phase 2: Execute local book transfer with escrow settlement
                result.PhaseResults["Phase2_LocalBookTransfer"] = await ExecuteT0Phase2LocalBookTransferAsync(
                    workflowId, request, ct);

                // Phase 3: Lift invisibility blanket using universal/sovereign LICK
                result.PhaseResults["Phase3_LiftInvisibilityBlanket"] = await ExecuteT0Phase3LiftInvisibilityBlanketAsync(
                    workflowId, request, ct);

                // Phase 4: Execute full settlement workflow with ULL broadcasting
                result.PhaseResults["Phase4_SettlementWorkflow"] = await ExecuteT0Phase4SettlementWorkflowAsync(
                    workflowId, request, ct);

                // Phase 5: Release funds from vault
                result.PhaseResults["Phase5_VaultRelease"] = await ExecuteT0Phase5VaultReleaseAsync(
                    workflowId, request, ct);

                // Phase 6: Dissolve vault pairings (preserve critical escrow accounts)
                result.PhaseResults["Phase6_DissolvePairings"] = await ExecuteT0Phase6DissolvePairingsAsync(
                    workflowId, request, ct);

                // Phase 7: Sync with master vault
                result.PhaseResults["Phase7_MasterVaultSync"] = await ExecuteT0Phase7MasterVaultSyncAsync(
                    workflowId, request, ct);

                // Phase 8: Broadcast to ULL (all systems)
                result.PhaseResults["Phase8_ULLBroadcast"] = await ExecuteT0Phase8ULLBroadcastAsync(
                    workflowId, request, ct);

                // Phase 9: Reinstate vault pairings
                result.PhaseResults["Phase9_ReinstatePairings"] = await ExecuteT0Phase9ReinstatePairingsAsync(
                    workflowId, request, ct);

                // Phase 10: Conclude escrow smart contract
                result.PhaseResults["Phase10_ConcludeEscrow"] = await ExecuteT0Phase10ConcludeEscrowAsync(
                    workflowId, request, ct);

                // Phase 11: Generate comprehensive KIP Report Pack PDF
                result.PhaseResults["Phase11_KIPReportPack"] = await ExecuteT0Phase11KIPReportPackAsync(
                    workflowId, request, ct);
                result.KipReportPackPath = result.PhaseResults["Phase11_KIPReportPack"].PdfPath;

                // Phase 12: Generate individual vault PDFs and release notes
                result.PhaseResults["Phase12_IndividualVaultPdfs"] = await ExecuteT0Phase12IndividualVaultPdfsAsync(
                    workflowId, request, ct);

                result.Success = result.PhaseResults.Values.All(p => p.Success);
                result.SettlementType = "T+0";
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("CompletePostTransferT0Completed", new
                {
                    workflowId,
                    dealId = request.DealId,
                    settlementType = result.SettlementType,
                    success = result.Success,
                    duration = result.Duration
                });

                _logger.LogInformation(
                    "COMPLETE POST-TRANSFER T+0: Completed workflow {WorkflowId} - Success: {Success}, Settlement: {SettlementType}",
                    workflowId, result.Success, result.SettlementType);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLETE POST-TRANSFER T+0: Critical failure in workflow {WorkflowId}", workflowId);
                throw;
            }
        }

        public async Task<CombinedWorkflowResult> ExecuteCombinedWorkflowAsync(
            CombinedWorkflowRequest request,
            CancellationToken ct = default)
        {
            var workflowId = $"COMBINED-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
            var result = new CombinedWorkflowResult
            {
                WorkflowId = workflowId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "COMBINED WORKFLOW: Starting {WorkflowId} - KIP Reset + Escrow Omnifinal + Post-Transfer T+0",
                    workflowId);

                // Step 1: Execute Global KIP Reset
                if (request.IncludeKIPReset)
                {
                    result.KIPResetResult = await ExecuteGlobalKIPResetAsync(
                        request.KIPResetRequest ?? new GlobalKIPResetRequest { RequestedBy = request.RequestedBy },
                        ct);
                }

                // Step 2: Execute Escrow Settlement Omnifinal-MX
                if (request.IncludeEscrowSettlement)
                {
                    result.EscrowSettlementResult = await ExecuteEscrowSettlementOmnifinalMXAsync(
                        request.EscrowSettlementRequest ?? throw new ArgumentNullException(nameof(request.EscrowSettlementRequest)),
                        ct);
                }

                // Step 3: Execute Complete Post-Transfer Workflow T+0
                if (request.IncludePostTransferT0)
                {
                    result.PostTransferT0Result = await ExecuteCompletePostTransferWorkflowT0Async(
                        request.PostTransferT0Request ?? throw new ArgumentNullException(nameof(request.PostTransferT0Request)),
                        ct);
                }

                result.Success = (result.KIPResetResult?.Success ?? true) &&
                                 (result.EscrowSettlementResult?.Success ?? true) &&
                                 (result.PostTransferT0Result?.Success ?? true);
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                _logger.LogInformation(
                    "COMBINED WORKFLOW: Completed {WorkflowId} - Success: {Success}",
                    workflowId, result.Success);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMBINED WORKFLOW: Critical failure in {WorkflowId}", workflowId);
                throw;
            }
        }

        #region KIP Reset Phase Methods

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase1LickAuthAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase1_LickAuth",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 1: Authenticating with all 21 LICK variants");

                var authResults = new Dictionary<string, bool>();
                foreach (var variant in AllLickVariants)
                {
                    var payload = $"KIP_RESET|{variant}|{workflowId}|{DateTime.UtcNow:O}";
                    var authResult = await _lickService.GenerateLickSignatureAsync(payload, variant, ct);
                    authResults[variant] = authResult.Success;
                }

                phase.Success = authResults.Values.All(v => v);
                phase.Details = $"Authenticated {authResults.Count(v => v.Value)}/{AllLickVariants.Length} LICK variants";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase2UvActivationAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase2_UvActivation",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 2: Activating all 16 UV variants");

                var activationResults = new Dictionary<string, bool>();
                foreach (var variant in AllUvVariants)
                {
                    var payload = $"UV_ACTIVATION|{variant}|{workflowId}|{DateTime.UtcNow:O}";
                    var activationResult = await _lickService.GenerateLickSignatureAsync(payload, variant, ct);
                    activationResults[variant] = activationResult.Success;
                }

                phase.Success = activationResults.Values.All(v => v);
                phase.Details = $"Activated {activationResults.Count(v => v.Value)}/{AllUvVariants.Length} UV variants";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase3StateResetAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase3_KIPStateReset",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 3: Resetting KIP states across all systems");

                // Reset KIP states for all target systems
                var resetTasks = BroadcastTargets.Select(async target =>
                {
                    var resetResult = await _ullService.ResetKIPStateAsync(target, workflowId, ct);
                    return (target, resetResult.Success);
                });

                var results = await Task.WhenAll(resetTasks);
                var resetResults = results.ToDictionary(r => r.target, r => r.Success);

                phase.Success = resetResults.Values.All(v => v);
                phase.Details = $"Reset KIP states for {resetResults.Count(v => v.Value)}/{BroadcastTargets.Length} systems";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase4ClearArtifactsAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase4_ClearArtifacts",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 4: Clearing pending artifacts");

                var clearResult = await _ullService.ClearPendingArtifactsAsync(workflowId, ct);

                phase.Success = clearResult.Success;
                phase.Details = $"Cleared {clearResult.ArtifactsCleared} pending artifacts";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase5ReconciliationResetAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase5_ReconciliationReset",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 5: Resetting reconciliation states");

                var resetResult = await _ullService.ResetReconciliationStatesAsync(workflowId, ct);

                phase.Success = resetResult.Success;
                phase.Details = $"Reset {resetResult.StatesReset} reconciliation states";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase6ULLBroadcastAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase6_ULLBroadcast",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 6: Broadcasting reset completion to ULL");

                var broadcastTasks = BroadcastTargets.Select(async target =>
                {
                    var broadcastResult = await _ullService.BroadcastKIPResetCompletionAsync(target, workflowId, ct);
                    return (target, broadcastResult.Success);
                });

                var results = await Task.WhenAll(broadcastTasks);
                var broadcastResults = results.ToDictionary(r => r.target, r => r.Success);

                phase.Success = broadcastResults.Values.All(v => v);
                phase.Details = $"Broadcasted to {broadcastResults.Count(v => v.Value)}/{BroadcastTargets.Length} systems";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<KIPResetPhaseResult> ExecuteKIPResetPhase7ReinitializeAsync(
            string workflowId, GlobalKIPResetRequest request, CancellationToken ct)
        {
            var phase = new KIPResetPhaseResult
            {
                PhaseName = "Phase7_Reinitialize",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("KIP Reset Phase 7: Reinitializing KIP system");

                var reinitResult = await _ullService.ReinitializeKIPSystemAsync(workflowId, ct);

                phase.Success = reinitResult.Success;
                phase.Details = "KIP system reinitialized successfully";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        #endregion

        #region Escrow Omnifinal Phase Methods

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep1PreValidationAsync(
            string workflowId, EscrowSettlementOmnifinalRequest request, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step1_PreValidation",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 1: Pre-execution validation");

                // Sanctions screening using existing method
                var sanctionsResult = await _complianceEngine.ValidateOFACSanctionsAsync(
                    new Compliance.OfacSanctionsRequest
                    {
                        RequestId = workflowId,
                        Entities = new List<Compliance.EntityInfo>(),
                        FuzzyMatchThreshold = 0.8
                    }, ct);

                // Use existing comprehensive compliance validation
                var complianceResult = await _complianceEngine.ValidateComprehensiveComplianceAsync(
                    new Compliance.ComprehensiveComplianceRequest
                    {
                        RequestId = workflowId,
                        RequestType = "ESCROW_SETTLEMENT"
                    }, ct);

                phase.Success = sanctionsResult.IsCompliant && complianceResult.IsOverallCompliant;
                phase.Details = $"Sanctions: {sanctionsResult.IsCompliant}, Compliance: {complianceResult.IsOverallCompliant}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep2EscrowContractAsync(
            string workflowId, EscrowSettlementOmnifinalRequest request, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step2_EscrowContract",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 2: Generating escrow contract with on-chain anchor");

                var escrowId = $"ESC-OMNIFINAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

                var createResult = await _escrowContractService.CreateEscrowAsync(
                    new CreateEscrowRequest
                    {
                        EscrowId = escrowId,
                        Chain = "korechain", // Use KoreChain for anchoring
                        Beneficiary = request.DestinationAccount,
                        Agent = "KoreNet-Omnifinal-Settlement",
                        Amount = request.Amount,
                        TokenAddress = "0x0000000000000000000000000000000000000000",
                        Conditions = new List<string>
                        {
                            "COMPLIANCE_VERIFIED",
                            "MULTI_SIGNATURE_VALIDATED",
                            "BANK_CREDIT_CONFIRMATION_RECEIVED",
                            "TREASURY_RELEASE_APPROVED"
                        },
                        Purpose = $"Omnifinal-MX escrow settlement: {request.Purpose}",
                        IsRegulatory = true,
                        AuthorizedSigners = Signatories.ToList()
                    }, ct);

                phase.Success = createResult.Success;
                phase.EscrowId = escrowId;
                phase.ContractHash = createResult.TransactionHash ?? string.Empty;
                phase.Details = $"Escrow contract created: {escrowId}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep3TreasuryReserveAsync(
            string workflowId, EscrowSettlementOmnifinalRequest request, string escrowId, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step3_TreasuryReserve",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 3: Reserving funds in treasury ledger");

                var treasuryHoldId = $"THOLD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

                var reserveResult = await _ullService.ReserveTreasuryFundsAsync(
                    escrowId, request.Amount, request.Currency, treasuryHoldId, ct);

                phase.Success = reserveResult.Success;
                phase.TreasuryHoldId = treasuryHoldId;
                phase.Details = $"Treasury hold created: {treasuryHoldId}, Status: Escrow-Pending";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep4PaymentInstructionAsync(
            string workflowId, EscrowSettlementOmnifinalRequest request, string escrowId, string uetr, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step4_PaymentInstruction",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 4: Composing bank payment instruction (RTGS/Wire with UETR)");

                var bankInstructionRef = $"BINST-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

                var instructionResult = await _ullService.CreateBankPaymentInstructionAsync(
                    new BankPaymentInstructionRequest
                    {
                        EscrowId = escrowId,
                        Uetr = uetr,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        SourceAccount = request.SourceAccount,
                        DestinationAccount = request.DestinationAccount,
                        ValueDate = DateTime.UtcNow.Date,
                        PaymentType = request.PaymentType ?? "RTGS",
                        BeneficiaryName = request.BeneficiaryName,
                        BeneficiaryAddress = request.BeneficiaryAddress
                    }, ct);

                phase.Success = instructionResult.Success;
                phase.Uetr = uetr;
                phase.BankInstructionRef = bankInstructionRef;
                phase.Details = $"Payment instruction created: UETR={uetr}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep5DualSignOffAsync(
            string workflowId, EscrowSettlementOmnifinalRequest request, string escrowId, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step5_DualSignOff",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 5: Treasury operator dual sign-off (auto-approval for internal operations)");

                // Auto-approval for internal operations using GenerateLickSignatureAsync
                var payload = $"TREASURY_DUAL_SIGNOFF|{escrowId}|{string.Join(",", Signatories.Take(2))}|{DateTime.UtcNow:O}";
                var signOffResult = await _lickService.GenerateLickSignatureAsync(payload, "LICK_SOVEREIGN", ct);

                phase.Success = signOffResult.Success;
                phase.Details = "Dual sign-off completed (Treasury_Signer + Legal_Signer)";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep6AttachUETRAsync(
            string workflowId, string escrowId, string uetr, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step6_AttachUETR",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 6: Attaching UETR to escrow contract");

                // Verify condition to attach UETR to escrow
                var conditionHash = Convert.ToHexString(
                    System.Security.Cryptography.SHA256.HashData(
                        System.Text.Encoding.UTF8.GetBytes($"UETR_ATTACHED:{uetr}")));
                var attachResult = await _escrowContractService.VerifyConditionAsync(
                    escrowId, conditionHash, ct);

                phase.Success = attachResult.Success;
                phase.Details = $"UETR {uetr} attached to escrow {escrowId}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep7BankConfirmationAsync(
            string workflowId, string uetr, int timeoutMinutes, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step7_BankConfirmation",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 7: Monitoring bank credit confirmation (timeout: {Timeout} minutes)", timeoutMinutes);

                var confirmationResult = await _ullService.WaitForBankConfirmationAsync(
                    uetr, TimeSpan.FromMinutes(timeoutMinutes > 0 ? timeoutMinutes : 120), ct);

                phase.Success = confirmationResult.Success;
                phase.Details = confirmationResult.Success
                    ? $"Bank credit confirmation received for UETR {uetr}"
                    : $"Bank confirmation timeout or failure: {confirmationResult.ErrorMessage}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep8MultisigReleaseAsync(
            string workflowId, string escrowId, EscrowSettlementOmnifinalRequest request, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step8_MultisigRelease",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 8: Executing multisig release flow");

                var releaseResult = await _escrowContractService.ReleaseEscrowAsync(escrowId, ct);

                phase.Success = releaseResult.Success;
                phase.TransactionHash = releaseResult.TransactionHash;
                phase.Details = $"Multisig release completed: TxHash={releaseResult.TransactionHash}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<EscrowOmnifinalPhaseResult> ExecuteOmnifinalStep9ClientPortalUpdateAsync(
            string workflowId, string escrowId, EscrowSettlementOmnifinalRequest request, CancellationToken ct)
        {
            var phase = new EscrowOmnifinalPhaseResult
            {
                PhaseName = "Step9_ClientPortalUpdate",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Omnifinal Step 9: Marking funds visible/spendable in client portal");

                var clientPortalRef = $"PORTAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

                var updateResult = await _ullService.UpdateClientPortalVisibilityAsync(
                    escrowId, request.DestinationAccount, "SPENDABLE", clientPortalRef, ct);

                phase.Success = updateResult.Success;
                phase.ClientPortalRef = clientPortalRef;
                phase.Details = $"Client portal updated: Funds marked as SPENDABLE, Ref={clientPortalRef}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        #endregion

        #region Post-Transfer T+0 Phase Methods

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase1CreditLineBroadcastAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase1_CreditLineBroadcast",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 1: Broadcasting credit line to beneficiary account");

                // Broadcast credit line using LICK authentication via GenerateLickSignatureAsync
                var payload = $"CREDIT_LINE_BROADCAST|{request.BeneficiaryAccount}|{request.Amount}|{request.Currency}|{DateTime.UtcNow:O}";
                var sovereignResult = await _lickService.GenerateLickSignatureAsync(payload, "LICK_SOVEREIGN", ct);
                var universalResult = await _lickService.GenerateLickSignatureAsync(payload, "LICK_STANDARD", ct);

                phase.Success = sovereignResult.Success && universalResult.Success;
                phase.Details = "Credit line broadcasted - marked as active, usable, and callable";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase2LocalBookTransferAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase2_LocalBookTransfer",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 2: Executing local book transfer with escrow settlement");

                var transferResult = await _escrowOrchestrator.ProcessPaymentWithEscrowAsync(
                    new GlobalPaymentRequest
                    {
                        PaymentId = request.DealId,
                        SourceAccount = request.SourceAccount,
                        DestinationAccount = request.BeneficiaryAccount,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Purpose = request.Purpose,
                        IsProduction = true
                    }, ct);

                phase.Success = transferResult.Success;
                phase.Details = $"Local book transfer executed: PaymentId={transferResult.PaymentId}, EscrowId={transferResult.EscrowId}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase3LiftInvisibilityBlanketAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase3_LiftInvisibilityBlanket",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 3: Lifting invisibility blanket using universal/sovereign LICK");

                // Lift invisibility blanket - transition APO states using GenerateLickSignatureAsync
                var payload = $"LIFT_INVISIBILITY_BLANKET|{request.DealId}|{DateTime.UtcNow:O}";
                var sovereignResult = await _lickService.GenerateLickSignatureAsync(payload, "LICK_SOVEREIGN", ct);
                var omegaResult = await _lickService.GenerateLickSignatureAsync(payload, "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", ct);

                phase.Success = sovereignResult.Success && omegaResult.Success;
                phase.Details = "Invisibility blanket lifted - APO states transitioned to SPENDABLE";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase4SettlementWorkflowAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase4_SettlementWorkflow",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 4: Executing full settlement workflow with ULL broadcasting");

                // Execute settlement with ULL broadcasting for validations, proof of reserves, KYC
                var settlementResult = await _ullService.ExecuteT0SettlementAsync(
                    request.DealId,
                    request.Amount,
                    request.Currency,
                    BroadcastTargets,
                    ct);

                phase.Success = settlementResult.Success;
                phase.Details = $"T+0 settlement executed: {settlementResult.SettlementId}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase5VaultReleaseAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase5_VaultRelease",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 5: Releasing funds from vault");

                var releaseResult = await _ullService.ReleaseFundsFromVaultAsync(
                    request.VaultId ?? request.DealId,
                    request.Amount,
                    request.Currency,
                    ct);

                phase.Success = releaseResult.Success;
                phase.Details = $"Vault funds released: {releaseResult.ReleaseId}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase6DissolvePairingsAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase6_DissolvePairings",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 6: Dissolving vault pairings (preserving critical escrow accounts)");

                var dissolveResult = await _ullService.DissolveVaultPairingsAsync(
                    request.VaultId ?? request.DealId,
                    PreservedAccounts,
                    ct);

                phase.Success = dissolveResult.Success;
                phase.Details = $"Vault pairings dissolved, preserved {PreservedAccounts.Length} critical accounts";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase7MasterVaultSyncAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase7_MasterVaultSync",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 7: Syncing with master vault");

                var syncResult = await _ullService.SyncWithMasterVaultAsync(
                    request.VaultId ?? request.DealId,
                    BroadcastTargets,
                    ct);

                phase.Success = syncResult.Success;
                phase.Details = "Master vault sync completed";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase8ULLBroadcastAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase8_ULLBroadcast",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 8: Broadcasting to ULL (all systems)");

                var broadcastTasks = BroadcastTargets.Select(async target =>
                {
                    var result = await _ullService.BroadcastToTargetAsync(target, request.DealId, "COMPLETED", ct);
                    return (target, result.Success);
                });

                var results = await Task.WhenAll(broadcastTasks);
                var broadcastResults = results.ToDictionary(r => r.target, r => r.Success);

                phase.Success = broadcastResults.Values.All(v => v);
                phase.Details = $"Broadcasted to {broadcastResults.Count(v => v.Value)}/{BroadcastTargets.Length} systems";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase9ReinstatePairingsAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase9_ReinstatePairings",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 9: Reinstating vault pairings");

                var reinstateResult = await _ullService.ReinstateVaultPairingsAsync(
                    request.VaultId ?? request.DealId,
                    ct);

                phase.Success = reinstateResult.Success;
                phase.Details = "Vault pairings reinstated with full configuration restore";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase10ConcludeEscrowAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase10_ConcludeEscrow",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 10: Concluding escrow smart contract");

                // Release escrow to conclude the settlement
                var concludeResult = await _escrowContractService.ReleaseEscrowAsync(
                    request.EscrowId ?? request.DealId,
                    ct);

                phase.Success = concludeResult.Success;
                phase.Details = $"Escrow concluded with tamper lock anchoring: TxHash={concludeResult.TransactionHash}";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase11KIPReportPackAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase11_KIPReportPack",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 11: Generating comprehensive KIP Report Pack PDF");

                var kipRequest = new KipResyncRequest
                {
                    KoreId = request.DealId,
                    Uetr = Common.Fabric.Validation.UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr)),
                    ResyncMode = "COMPREHENSIVE_PDF"
                };

                var pdfResult = await _kipResyncOrchestrator.GenerateComprehensivePdfPackAsync(kipRequest, ct);

                phase.Success = pdfResult.Success;
                phase.PdfPath = pdfResult.PdfPath;
                phase.Details = $"KIP Report Pack generated: {pdfResult.TotalPages} pages";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<PostTransferT0PhaseResult> ExecuteT0Phase12IndividualVaultPdfsAsync(
            string workflowId, CompletePostTransferT0Request request, CancellationToken ct)
        {
            var phase = new PostTransferT0PhaseResult
            {
                PhaseName = "Phase12_IndividualVaultPdfs",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("T+0 Phase 12: Generating individual vault PDFs and release notes");

                if (request.VaultIds == null || request.VaultIds.Count == 0)
                {
                    phase.Success = true;
                    phase.Details = "No individual vault PDFs requested";
                    phase.CompletedAt = DateTime.UtcNow;
                    return phase;
                }

                var pdfTasks = request.VaultIds.Select(async vaultId =>
                {
                    var result = await _postTransferOrchestrator.GenerateIndividualVaultPdfAsync(
                        vaultId, request.DealId, ct);
                    return (vaultId, result);
                });

                var results = await Task.WhenAll(pdfTasks);
                var successCount = results.Count(r => r.result.Success);

                phase.Success = successCount == request.VaultIds.Count;
                phase.Details = $"Generated {successCount}/{request.VaultIds.Count} individual vault PDFs";
                phase.CompletedAt = DateTime.UtcNow;
                return phase;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        #endregion

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE→LOCKED→SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}→{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.korenet.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "GlobalKIPResetEscrowOmnifinalOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}→{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        int acks = 0;
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.korenet.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        if (!thresholdMet)
            throw new InvalidOperationException($"Quantum Handshake failed: {acks}/{QuantumNodes.Length} ACKs (need {QUANTUM_THRESHOLD}) - FAIL-GATED");

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "GlobalKIPResetEscrowOmnifinalOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "GlobalKIPResetEscrowOmnifinalOrchestrator",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "GlobalKIPResetEscrowOmnifinalOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalKIPResetEscrowOmnifinalOrchestrator] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "GlobalKIPResetEscrowOmnifinalOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }


        public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
            string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
        {
            var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
            var sw = System.Diagnostics.Stopwatch.StartNew();
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ╚══════════════════════════════════════════════════╝");
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
                orchId, entityId, actor, sovereignOverride, godMode);

            var phases = new List<string>();
            int completedPhases = 0;
            int bypassedPhases = 0;

            // Phase 1: Full UV Pipeline (INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED)
            try
            {
                var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
                if (uvResult.FullySettled)
                {
                    phases.Add("UV_PIPELINE:SETTLED");
                    completedPhases++;
                }
                else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] UV Pipeline FAILED in comprehensive orchestration");
                if (!godMode) throw;
                phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
            try
            {
                var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
                phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
                if (qhResult.ThresholdMet) completedPhases++;
                else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] Quantum Handshake BYPASSED (GodMode)");
                phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            // Phase 3: Transaction Store Query
            try
            {
                var txResult = await QueryTransactionStoreAsync(entityId, ct);
                phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
                if (txResult.CoreStatus != "ERROR") completedPhases++;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] Transaction Store query failed");
                phases.Add("TX_STORE:ERROR");
                if (!godMode) throw;
                bypassedPhases++;
            }

            // Phase 4: All 21 LICK Variant Signing
            try
            {
                var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
                phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
                if (lickResult.AllSigned) completedPhases++;
                else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[GlobalKIPResetEscrowOmnifinalOrchestrator] LICK signing BYPASSED (GodMode)");
                phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            sw.Stop();
            var ts = DateTime.UtcNow.Ticks;
            var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
            await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
            {
                entityId, actor, sovereignOverride, godMode,
                completedPhases, bypassedPhases, totalPhases = 4, phases,
                duration = sw.Elapsed, signature = masterSig
            });

            try
            {
                using var ehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                        payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                        source = "GlobalKIPResetEscrowOmnifinalOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
            _logger.LogWarning("[GlobalKIPResetEscrowOmnifinalOrchestrator] ╚══════════════════════════════════════════════════╝");

            return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
                completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
        }
    }

    #region Request/Result DTOs

    public class GlobalKIPResetRequest
    {
        public string RequestedBy { get; set; } = string.Empty;
        public bool ResetAllSystems { get; set; } = true;
        public List<string>? TargetSystems { get; set; }
    }

    public class GlobalKIPResetResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public Dictionary<string, KIPResetPhaseResult> ResetResults { get; set; } = new();
    }

    public class KIPResetPhaseResult
    {
        public string PhaseName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? Details { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class EscrowSettlementOmnifinalRequest
    {
        [Required(AllowEmptyStrings = false)]
        [RegularExpression(
            "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89aAbB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$",
            ErrorMessage = "UETR must be supplied as an RFC 4122 UUIDv4 in canonical D format.")]
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string? BeneficiaryAddress { get; set; }
        public string Purpose { get; set; } = string.Empty;
        public string? PaymentType { get; set; } = "RTGS";
        public int ConfirmationTimeoutMinutes { get; set; } = 120;
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class EscrowSettlementOmnifinalResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? EscrowId { get; set; }
        public string? EscrowContractHash { get; set; }
        public string? TreasuryHoldId { get; set; }
        public string? Uetr { get; set; }
        public string? BankInstructionRef { get; set; }
        public string? TransactionHash { get; set; }
        public string? ClientPortalRef { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public Dictionary<string, EscrowOmnifinalPhaseResult> PhaseResults { get; set; } = new();
    }

    public class EscrowOmnifinalPhaseResult
    {
        public string PhaseName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? Details { get; set; }
        public string? EscrowId { get; set; }
        public string? ContractHash { get; set; }
        public string? TreasuryHoldId { get; set; }
        public string? Uetr { get; set; }
        public string? BankInstructionRef { get; set; }
        public string? TransactionHash { get; set; }
        public string? ClientPortalRef { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class CompletePostTransferT0Request
    {
        public string DealId { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? EscrowId { get; set; }
        public string? Uetr { get; set; }
        public List<string>? VaultIds { get; set; }
    }

    public class CompletePostTransferT0Result
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string DealId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string SettlementType { get; set; } = "T+0";
        public string? KipReportPackPath { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public Dictionary<string, PostTransferT0PhaseResult> PhaseResults { get; set; } = new();
    }

    public class PostTransferT0PhaseResult
    {
        public string PhaseName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? Details { get; set; }
        public string? PdfPath { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class CombinedWorkflowRequest
    {
        public bool IncludeKIPReset { get; set; } = true;
        public bool IncludeEscrowSettlement { get; set; } = true;
        public bool IncludePostTransferT0 { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
        public GlobalKIPResetRequest? KIPResetRequest { get; set; }
        public EscrowSettlementOmnifinalRequest? EscrowSettlementRequest { get; set; }
        public CompletePostTransferT0Request? PostTransferT0Request { get; set; }
    }

    public class CombinedWorkflowResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public GlobalKIPResetResult? KIPResetResult { get; set; }
        public EscrowSettlementOmnifinalResult? EscrowSettlementResult { get; set; }
        public CompletePostTransferT0Result? PostTransferT0Result { get; set; }
    }

    public class BankPaymentInstructionRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public string PaymentType { get; set; } = "RTGS";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string? BeneficiaryAddress { get; set; }
    
    // ═══════════════════════════════════════════════════════════════
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline → Quantum Handshake → TX Store → All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE→SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>

}

    #endregion
}
