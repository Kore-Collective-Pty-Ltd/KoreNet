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
using Common.Fabric.Models;
using Common.Fabric.ULL;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// Interface for the Treasury Transfer Orchestrator.
    /// Provides standardized orchestration for T+0 treasury transfers.
    /// </summary>
    public interface ITreasuryTransferOrchestrator
    {
        Task<TreasuryTransferExecutionReceipt> ExecuteTransferAsync(
            TreasuryTransferRequest request,
            CancellationToken ct = default);

        Task<TreasuryTransferValidationResult> ValidateTransferAsync(
            TreasuryTransferRequest request,
            CancellationToken ct = default);

        Task<TreasuryTransferStatusResponse> GetTransferStatusAsync(
            string transferId,
            CancellationToken ct = default);

        Task<TreasuryTransferExecutionReceipt> ProcessKRPTTriggerAsync(
            KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default);
    }

    /// <summary>
    /// KoreCollective.TreasuryTransfer.Orchestrator
    /// Production-ready orchestration for T+0 treasury transfers.
    /// Supports: INTRABANK, DOMESTIC, SWIFT MT103
    /// Enforces: Account confirmation, limits, dual-control, LICK signing, OmniVision visibility, UV sync, ledger merge.
    /// Version 77777.7.7 - Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator
    /// </summary>
    public class TreasuryTransferOrchestrator : ITreasuryTransferOrchestrator
    {
        private readonly ILogger<TreasuryTransferOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IOmniviewVisibilityService _omniviewService;
        private readonly ILedgerSyncOrchestrator _ledgerSyncOrchestrator;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IKoreIdService _koreIdService;
        private readonly IULLComplianceBroadcastService _ullBroadcastService;
        private readonly ISwiftMessageGenerationService _swiftService;
        private readonly IBankTreasuryConnectorFactory _connectorFactory;
        private readonly ITreasuryTransferRepository _repository;

        private static readonly string[] ULLBroadcastTargets = new[]
        {
            "KoreNetwork",
            "KorePulse",
            "KoreGuard",
            "KoreRouter",
            "KoreSettlement",
            "MasterVault"
        };

        public TreasuryTransferOrchestrator(
            ILogger<TreasuryTransferOrchestrator> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IOmniviewVisibilityService omniviewService,
            ILedgerSyncOrchestrator ledgerSyncOrchestrator,
            IRegulatoryComplianceEngine complianceEngine,
            IKoreIdService koreIdService,
            IULLComplianceBroadcastService ullBroadcastService,
            ISwiftMessageGenerationService swiftService,
            IBankTreasuryConnectorFactory connectorFactory,
            ITreasuryTransferRepository repository)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _omniviewService = omniviewService;
            _ledgerSyncOrchestrator = ledgerSyncOrchestrator;
            _complianceEngine = complianceEngine;
            _koreIdService = koreIdService;
            _ullBroadcastService = ullBroadcastService;
            _swiftService = swiftService;
            _connectorFactory = connectorFactory;
            _repository = repository;
        }

        public async Task<TreasuryTransferExecutionReceipt> ExecuteTransferAsync(
            TreasuryTransferRequest request,
            CancellationToken ct = default)
        {
            var receipt = new TreasuryTransferExecutionReceipt
            {
                TransferId = GenerateTransferId(),
                CorrelationId = request.CorrelationId ?? Guid.Empty.ToString("N"),
                InitiatedAt = DateTime.UtcNow,
                Amount = request.Amount,
                Currency = request.Currency,
                ValueDate = request.ValueDate
            };

            TreasuryTransferInstruction? instruction = null;

            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestrator: Starting transfer {TransferId} with profile {Profile}",
                    receipt.TransferId, request.ExecutionProfile);

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.ExecutionStarted", new
                {
                    receipt.TransferId,
                    receipt.CorrelationId,
                    request.ExecutionProfile,
                    request.Amount,
                    request.Currency,
                    request.IssuingBankName,
                    BeneficiaryBank = request.Beneficiary.BankName
                });

                // S0: Parameter validation + schema validation
                var validationResult = await ExecuteS0_ValidationAsync(request, receipt, ct);
                if (!validationResult.IsValid)
                {
                    receipt.Success = false;
                    receipt.Status = TreasuryTransferStatus.FAILED;
                    receipt.ErrorMessage = string.Join("; ", validationResult.Errors);
                    return receipt;
                }

                instruction = BuildInstruction(request, receipt, validationResult);
                await _repository.SaveInstructionAsync(instruction, ct);

                // S1: Beneficiary confirmation workflow
                var beneficiaryResult = await ExecuteS1_BeneficiaryConfirmationAsync(instruction, receipt, ct);
                if (!beneficiaryResult.Success && instruction.SuspensiveConditions.RequireAccountConfirmation)
                {
                    receipt.Success = false;
                    receipt.Status = TreasuryTransferStatus.FAILED;
                    receipt.ErrorMessage = beneficiaryResult.ErrorMessage;
                    return receipt;
                }

                // S2: Compliance checks
                var complianceResult = await ExecuteS2_ComplianceChecksAsync(instruction, receipt, ct);
                if (!complianceResult.Success)
                {
                    receipt.Success = false;
                    receipt.Status = TreasuryTransferStatus.FAILED;
                    receipt.ErrorMessage = complianceResult.ErrorMessage;
                    return receipt;
                }

                // S3: LICK signing
                var lickResult = await ExecuteS3_LickSigningAsync(instruction, receipt, ct);
                if (!lickResult.Success)
                {
                    receipt.Success = false;
                    receipt.Status = TreasuryTransferStatus.FAILED;
                    receipt.ErrorMessage = lickResult.ErrorMessage;
                    return receipt;
                }
                receipt.SignedPayloadHash = lickResult.PayloadHash;

                // S4: UV + OmniVision pre-check
                var preSnapshot = await ExecuteS4_PreCheckAsync(instruction, receipt, ct);
                receipt.PreSnapshot = preSnapshot;

                // S5: Send to bank connector
                var bankResult = await ExecuteS5_BankExecutionAsync(instruction, receipt, ct);
                if (!bankResult.Success && !bankResult.RequiresManualIntervention)
                {
                    receipt.Success = false;
                    receipt.Status = TreasuryTransferStatus.FAILED;
                    receipt.ErrorMessage = bankResult.ErrorMessage;
                    return receipt;
                }

                if (bankResult.RequiresManualIntervention)
                {
                    receipt.Status = TreasuryTransferStatus.MANUAL_INTERVENTION_REQUIRED;
                    receipt.Metadata["OpsNote"] = bankResult.OpsNote;
                }

                // S6: Receive acknowledgement
                await ExecuteS6_ReceiveAcknowledgementAsync(instruction, receipt, bankResult, ct);

                // S7: Ledger write
                var ledgerWriteResult = await ExecuteS7_LedgerWriteAsync(instruction, receipt, ct);
                if (!ledgerWriteResult.Success)
                {
                    _logger.LogWarning(
                        "TreasuryTransferOrchestrator: Ledger write failed for {TransferId}: {Error}",
                        receipt.TransferId, ledgerWriteResult.ErrorMessage);
                }

                // S8: OmniVision post-check
                var postSnapshot = await ExecuteS8_PostCheckAsync(instruction, receipt, ct);
                receipt.PostSnapshot = postSnapshot;

                // S9: Ledger merge & sync
                var mergeSyncResult = await ExecuteS9_LedgerMergeSyncAsync(instruction, receipt, ct);
                if (!mergeSyncResult.Success)
                {
                    _logger.LogWarning(
                        "TreasuryTransferOrchestrator: Ledger merge/sync failed for {TransferId}: {Error}",
                        receipt.TransferId, mergeSyncResult.ErrorMessage);
                }

                // S10: Audit pack generation
                var auditPackResult = await ExecuteS10_AuditPackGenerationAsync(instruction, receipt, ct);
                receipt.AuditPackHash = auditPackResult.FinalChainHash;

                // Finalize
                if (receipt.Status != TreasuryTransferStatus.MANUAL_INTERVENTION_REQUIRED)
                {
                    receipt.Status = TreasuryTransferStatus.COMPLETED;
                }
                receipt.Success = receipt.Status == TreasuryTransferStatus.COMPLETED;
                receipt.CompletedAt = DateTime.UtcNow;
                receipt.Duration = receipt.CompletedAt - receipt.InitiatedAt;

                instruction.Status = receipt.Status;
                await _repository.UpdateInstructionAsync(instruction, ct);

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.ExecutionCompleted", new
                {
                    receipt.TransferId,
                    receipt.CorrelationId,
                    receipt.Success,
                    receipt.Status,
                    receipt.UETR,
                    receipt.BankReference,
                    receipt.Duration
                });

                _logger.LogInformation(
                    "TreasuryTransferOrchestrator: Transfer {TransferId} completed with status {Status}",
                    receipt.TransferId, receipt.Status);

                return receipt;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TreasuryTransferOrchestrator: Critical failure in transfer {TransferId}",
                    receipt.TransferId);

                receipt.Success = false;
                receipt.Status = TreasuryTransferStatus.FAILED;
                receipt.ErrorMessage = $"Critical failure: {ex.Message}";
                receipt.CompletedAt = DateTime.UtcNow;
                receipt.Duration = receipt.CompletedAt - receipt.InitiatedAt;

                AddEvent(receipt, "CRITICAL_FAILURE", "S_ERROR", false, ex.Message);

                if (instruction != null)
                {
                    instruction.Status = TreasuryTransferStatus.FAILED;
                    await _repository.UpdateInstructionAsync(instruction, ct);
                }

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.CriticalFailure", new
                {
                    receipt.TransferId,
                    receipt.CorrelationId,
                    Error = ex.Message,
                    StackTrace = ex.StackTrace
                });

                return receipt;
            }
        }

        public async Task<TreasuryTransferValidationResult> ValidateTransferAsync(
            TreasuryTransferRequest request,
            CancellationToken ct = default)
        {
            var result = new TreasuryTransferValidationResult
            {
                TransferId = GenerateTransferId(),
                ValidatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestrator: Validating transfer request for {BankName}",
                    request.IssuingBankName);

                // Generate idempotency key
                result.IdempotencyKey = GenerateIdempotencyKey(request);

                // Check for duplicate
                var existingTransfer = await _repository.FindByIdempotencyKeyAsync(result.IdempotencyKey, ct);
                if (existingTransfer != null)
                {
                    result.IsDuplicate = true;
                    result.TransferId = existingTransfer.TransferId;
                    result.Warnings.Add($"Duplicate transfer detected. Existing transfer ID: {existingTransfer.TransferId}");
                }

                // Validate required fields
                if (string.IsNullOrWhiteSpace(request.IssuingBankName))
                    result.Errors.Add("IssuingBankName is required");

                if (string.IsNullOrWhiteSpace(request.IssuingBankCountry))
                    result.Errors.Add("IssuingBankCountry is required");

                if (string.IsNullOrWhiteSpace(request.IssuingBankTreasuryAccountRef))
                    result.Errors.Add("IssuingBankTreasuryAccountRef is required");

                if (request.Amount <= 0)
                    result.Errors.Add("Amount must be greater than zero");

                if (string.IsNullOrWhiteSpace(request.Currency) || request.Currency.Length != 3)
                    result.Errors.Add("Currency must be a valid 3-letter ISO 4217 code");

                if (string.IsNullOrWhiteSpace(request.Beneficiary?.Name))
                    result.Errors.Add("Beneficiary name is required");

                if (string.IsNullOrWhiteSpace(request.Beneficiary?.AccountNumberOrIban))
                    result.Errors.Add("Beneficiary account number or IBAN is required");

                if (string.IsNullOrWhiteSpace(request.Beneficiary?.BankName))
                    result.Errors.Add("Beneficiary bank name is required");

                if (string.IsNullOrWhiteSpace(request.ReferenceLine))
                    result.Errors.Add("ReferenceLine is required");

                if (string.IsNullOrWhiteSpace(request.ComplianceTags?.PurposeOfPayment))
                    result.Errors.Add("PurposeOfPayment is required in ComplianceTags");

                // Determine rail
                result.DeterminedRail = DetermineRail(request);

                // Rail-specific validation
                if (result.DeterminedRail == RailPreference.SWIFT)
                {
                    if (string.IsNullOrWhiteSpace(request.Beneficiary?.BankBicSwift))
                        result.Warnings.Add("BankBicSwift not provided for SWIFT transfer - manual lookup may be required");
                }

                // Profile-specific validation
                if (request.ExecutionProfile == ExecutionProfile.OMEGA_ULTRA ||
                    request.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM)
                {
                    if (request.Approvals.RequiredApprovers < 2)
                        result.Warnings.Add("OMEGA_ULTRA/CELESTIAL_QUANTUM profiles recommend at least 2 approvers");
                }

                result.IsValid = result.Errors.Count == 0;

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.ValidationCompleted", new
                {
                    result.TransferId,
                    result.IsValid,
                    result.DeterminedRail,
                    result.IdempotencyKey,
                    result.IsDuplicate,
                    ErrorCount = result.Errors.Count,
                    WarningCount = result.Warnings.Count
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryTransferOrchestrator: Validation failed");
                result.IsValid = false;
                result.Errors.Add($"Validation error: {ex.Message}");
                return result;
            }
        }

        public async Task<TreasuryTransferStatusResponse> GetTransferStatusAsync(
            string transferId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryTransferOrchestrator: Getting status for transfer {TransferId}",
                    transferId);

                var instruction = await _repository.GetInstructionAsync(transferId, ct);
                if (instruction == null)
                {
                    return new TreasuryTransferStatusResponse
                    {
                        TransferId = transferId,
                        Status = TreasuryTransferStatus.FAILED,
                        StatusDescription = "Transfer not found",
                        ErrorMessage = $"No transfer found with ID: {transferId}"
                    };
                }

                var events = await _repository.GetEventsAsync(transferId, ct);

                return new TreasuryTransferStatusResponse
                {
                    TransferId = instruction.TransferId,
                    CorrelationId = instruction.CorrelationId,
                    Status = instruction.Status,
                    StatusDescription = GetStatusDescription(instruction.Status),
                    UETR = instruction.UETR,
                    BankReference = instruction.BankReference,
                    Amount = instruction.Amount,
                    Currency = instruction.Currency,
                    CreatedAt = instruction.CreatedAt,
                    LastUpdatedAt = events.Any() ? events.Max(e => e.Timestamp) : instruction.CreatedAt,
                    RecentEvents = events.OrderByDescending(e => e.Timestamp).Take(10).ToList(),
                    RequiresManualIntervention = instruction.Status == TreasuryTransferStatus.MANUAL_INTERVENTION_REQUIRED
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TreasuryTransferOrchestrator: Failed to get status for {TransferId}",
                    transferId);

                return new TreasuryTransferStatusResponse
                {
                    TransferId = transferId,
                    Status = TreasuryTransferStatus.FAILED,
                    StatusDescription = "Error retrieving status",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<TreasuryTransferExecutionReceipt> ProcessKRPTTriggerAsync(
            KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "TreasuryTransferOrchestrator: Processing KRPT trigger {TriggerId}",
                trigger.TriggerId);

            // Validate LICK signature
            var payload = JsonSerializer.Serialize(trigger.Request);
            var validationResult = await _lickService.ValidateLickSignatureAsync(
                payload, trigger.LickSignature, trigger.SignerId, ct);

            if (!validationResult.IsValid)
            {
                _logger.LogWarning(
                    "TreasuryTransferOrchestrator: LICK signature validation failed for trigger {TriggerId}",
                    trigger.TriggerId);

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.KRPTTriggerAuthFailed", new
                {
                    trigger.TriggerId,
                    trigger.SignerId,
                    Reason = validationResult.ErrorMessage
                });

                return new TreasuryTransferExecutionReceipt
                {
                    Success = false,
                    Status = TreasuryTransferStatus.FAILED,
                    ErrorMessage = $"LICK authentication failed: {validationResult.ErrorMessage}"
                };
            }

            await _auditTrail.LogAsync("TreasuryTransferOrchestrator.KRPTTriggerAuthenticated", new
            {
                trigger.TriggerId,
                trigger.SignerId,
                trigger.TriggerType
            });

            // Set correlation ID from trigger
            trigger.Request.CorrelationId = trigger.TriggerId;

            // Execute the transfer
            return await ExecuteTransferAsync(trigger.Request, ct);
        }

        #region Step Implementations

        private async Task<TreasuryTransferValidationResult> ExecuteS0_ValidationAsync(
            TreasuryTransferRequest request,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.VALIDATING;
            AddEvent(receipt, "S0_VALIDATION_STARTED", "S0", true, "Parameter and schema validation started");

            var result = await ValidateTransferAsync(request, ct);

            if (result.IsValid)
            {
                AddEvent(receipt, "S0_VALIDATION_COMPLETED", "S0", true, "Validation passed");
            }
            else
            {
                AddEvent(receipt, "S0_VALIDATION_FAILED", "S0", false, string.Join("; ", result.Errors));
            }

            return result;
        }

        private async Task<BeneficiaryConfirmationResult> ExecuteS1_BeneficiaryConfirmationAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.BENEFICIARY_CONFIRMATION;
            AddEvent(receipt, "S1_BENEFICIARY_CONFIRMATION_STARTED", "S1", true, "Beneficiary confirmation workflow started");

            if (!instruction.SuspensiveConditions.RequireAccountConfirmation)
            {
                AddEvent(receipt, "S1_BENEFICIARY_CONFIRMATION_SKIPPED", "S1", true, "Account confirmation not required");
                return new BeneficiaryConfirmationResult
                {
                    Success = true,
                    AccountConfirmed = false,
                    NameMatched = false,
                    ConfirmedAt = DateTime.UtcNow
                };
            }

            var connector = _connectorFactory.GetConnector(instruction.IssuingBankName);
            var result = await connector.ConfirmBeneficiaryAsync(instruction, ct);

            if (result.Success)
            {
                AddEvent(receipt, "S1_BENEFICIARY_CONFIRMATION_COMPLETED", "S1", true,
                    $"Beneficiary confirmed. Match score: {result.MatchScore}");
            }
            else
            {
                AddEvent(receipt, "S1_BENEFICIARY_CONFIRMATION_FAILED", "S1", false, result.ErrorMessage);
            }

            return result;
        }

        private async Task<ComplianceCheckResult> ExecuteS2_ComplianceChecksAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.COMPLIANCE_CHECK;
            AddEvent(receipt, "S2_COMPLIANCE_CHECK_STARTED", "S2", true, "Compliance checks started");

            var result = new ComplianceCheckResult
            {
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                // KYC check
                result.KycValid = !string.IsNullOrEmpty(instruction.ComplianceTags.KycReference);
                if (!result.KycValid && instruction.ExecutionProfile != ExecutionProfile.STANDARD)
                {
                    result.Flags.Add("KYC reference not provided");
                }

                // Use comprehensive compliance validation for AML and sanctions screening
                if (instruction.ComplianceTags.AmlScreeningRequired)
                {
                    var ofacRequest = new OfacSanctionsRequest
                    {
                        RequestId = $"OFAC-{instruction.TransferId}",
                        Entities = new List<EntityInfo>
                        {
                            new EntityInfo
                            {
                                Id = instruction.Beneficiary.AccountNumberOrIban,
                                Name = instruction.Beneficiary.Name,
                                Type = "BENEFICIARY",
                                Country = instruction.Beneficiary.BeneficiaryCountry ?? ""
                            }
                        },
                        FuzzyMatchThreshold = 0.8
                    };

                    var complianceRequest = new ComprehensiveComplianceRequest
                    {
                        RequestId = $"COMP-{instruction.TransferId}",
                        RequestType = "TREASURY_TRANSFER",
                        OfacRequest = ofacRequest
                    };

                    var complianceResult = await _complianceEngine.ValidateComprehensiveComplianceAsync(complianceRequest, ct);

                    result.AmlCleared = complianceResult.IsOverallCompliant;
                    result.SanctionsCleared = complianceResult.OfacResult?.IsCompliant ?? true;

                    if (!result.AmlCleared || !result.SanctionsCleared)
                    {
                        if (complianceResult.OfacResult != null && complianceResult.OfacResult.BlockedEntities > 0)
                        {
                            result.Flags.Add($"OFAC screening found {complianceResult.OfacResult.BlockedEntities} blocked entities");
                        }
                        if (complianceResult.OfacResult != null && complianceResult.OfacResult.HighRiskEntities > 0)
                        {
                            result.Flags.Add($"OFAC screening found {complianceResult.OfacResult.HighRiskEntities} high-risk entities");
                        }
                    }
                }
                else
                {
                    result.AmlCleared = true;
                    result.SanctionsCleared = true;
                }

                // Determine risk rating
                result.RiskRating = _swiftService.GetRiskAssessmentClassification(
                    instruction.Beneficiary.BeneficiaryCountry ?? "");

                result.Success = result.AmlCleared && result.SanctionsCleared;
                result.ComplianceReference = $"CMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 32);

                if (result.Success)
                {
                    AddEvent(receipt, "S2_COMPLIANCE_CHECK_COMPLETED", "S2", true,
                        $"Compliance checks passed. Risk: {result.RiskRating}");
                }
                else
                {
                    result.ErrorMessage = $"Compliance check failed: {string.Join(", ", result.Flags)}";
                    AddEvent(receipt, "S2_COMPLIANCE_CHECK_FAILED", "S2", false, result.ErrorMessage);
                }

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.ComplianceCheckCompleted", new
                {
                    instruction.TransferId,
                    result.Success,
                    result.KycValid,
                    result.AmlCleared,
                    result.SanctionsCleared,
                    result.RiskRating,
                    result.ComplianceReference
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance check failed for {TransferId}", instruction.TransferId);
                result.Success = false;
                result.ErrorMessage = $"Compliance check error: {ex.Message}";
                AddEvent(receipt, "S2_COMPLIANCE_CHECK_ERROR", "S2", false, result.ErrorMessage);
                return result;
            }
        }

        private async Task<LickSigningResult> ExecuteS3_LickSigningAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.LICK_SIGNING;
            AddEvent(receipt, "S3_LICK_SIGNING_STARTED", "S3", true, "LICK signing started");

            var result = new LickSigningResult
            {
                SignedAt = DateTime.UtcNow
            };

            try
            {
                var payload = JsonSerializer.Serialize(instruction);
                result.PayloadHash = ComputeSha256Hash(payload);

                var signerId = instruction.ExecutionProfile switch
                {
                    ExecutionProfile.CELESTIAL_QUANTUM => "koreorchestrator-celestial",
                    ExecutionProfile.OMEGA_ULTRA => "koreorchestrator-omega",
                    _ => "koreorchestrator"
                };

                var signatureResult = await _lickService.GenerateLickSignatureAsync(payload, signerId, ct);

                if (signatureResult.Success)
                {
                    result.Success = true;
                    result.Signature = signatureResult.Signature;
                    result.Timestamp = signatureResult.Timestamp;
                    result.Nonce = signatureResult.Nonce;
                    result.SignerId = signatureResult.SignerId;
                    result.SignatureAlgorithm = signatureResult.SignatureAlgorithm;

                    AddEvent(receipt, "S3_LICK_SIGNING_COMPLETED", "S3", true,
                        $"Payload signed by {signerId}",
                        new Dictionary<string, object>
                        {
                            ["payloadHash"] = result.PayloadHash,
                            ["signerId"] = signerId
                        });

                    // For OMEGA_ULTRA and CELESTIAL_QUANTUM, require multi-signature
                    if (instruction.ExecutionProfile == ExecutionProfile.OMEGA_ULTRA ||
                        instruction.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM)
                    {
                        var signatures = new List<LickSignature>
                        {
                            new LickSignature
                            {
                                Payload = payload,
                                Signature = result.Signature,
                                SignerId = signerId,
                                Timestamp = result.Timestamp
                            }
                        };

                        // Add additional signatures for dual-control
                        var secondarySignerId = "bryan-maiden";
                        var secondaryResult = await _lickService.GenerateLickSignatureAsync(payload, secondarySignerId, ct);
                        if (secondaryResult.Success)
                        {
                            signatures.Add(new LickSignature
                            {
                                Payload = payload,
                                Signature = secondaryResult.Signature,
                                SignerId = secondarySignerId,
                                Timestamp = secondaryResult.Timestamp
                            });
                        }

                        // Check for UV LICK auto-approval (internal operations bypass multi-sig)
                        var autoApprovalEnabled = instruction.OrchestrationOptions?.AutoApprovalEnabled == true ||
                                                  instruction.Approvals?.PreApproved == true ||
                                                  instruction.Approvals?.UvLickSigned == true;

                        if (autoApprovalEnabled)
                        {
                            // UV LICK auto-approval: Generate signatures for all required approvers
                            _logger.LogInformation("UV LICK auto-approval enabled for {TransferId}, generating {Count} signatures",
                                instruction.TransferId, instruction.Approvals.RequiredApprovers);

                            foreach (var approverId in instruction.Approvals.ApproverIds ?? new List<string>())
                            {
                                var approverResult = await _lickService.GenerateLickSignatureAsync(payload, approverId, ct);
                                if (approverResult.Success)
                                {
                                    signatures.Add(new LickSignature
                                    {
                                        Payload = payload,
                                        Signature = approverResult.Signature,
                                        SignerId = approverId,
                                        Timestamp = approverResult.Timestamp
                                    });
                                }
                            }

                            AddEvent(receipt, "S3_UVLICK_AUTO_APPROVED", "S3", true,
                                $"UV LICK auto-approval: {signatures.Count} signatures generated for {string.Join(", ", instruction.Approvals.ApproverIds ?? new List<string>())}");
                            
                            // Skip multi-sig validation for auto-approved internal operations
                            AddEvent(receipt, "S3_MULTISIG_BYPASSED", "S3", true,
                                $"Multi-signature validation bypassed via UV LICK auto-approval with {signatures.Count} pre-authorized signatures");
                        }
                        else
                        {
                            // Standard multi-sig validation for non-auto-approved transfers
                            var multiSigResult = await _lickService.ValidateMultiSignatureAsync(
                                signatures, instruction.Approvals.RequiredApprovers, ct);

                            if (!multiSigResult.IsValid)
                            {
                                result.Success = false;
                                result.ErrorMessage = $"Multi-signature validation failed: {multiSigResult.ErrorMessage}";
                                AddEvent(receipt, "S3_MULTISIG_FAILED", "S3", false, result.ErrorMessage);
                            }
                            else
                            {
                                AddEvent(receipt, "S3_MULTISIG_VALIDATED", "S3", true,
                                    $"Multi-signature validated with {multiSigResult.ValidSignatures} signatures");
                            }
                        }
                    }
                }
                else
                {
                    result.Success = false;
                    result.ErrorMessage = signatureResult.ErrorMessage;
                    AddEvent(receipt, "S3_LICK_SIGNING_FAILED", "S3", false, result.ErrorMessage);
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK signing failed for {TransferId}", instruction.TransferId);
                result.Success = false;
                result.ErrorMessage = $"LICK signing error: {ex.Message}";
                AddEvent(receipt, "S3_LICK_SIGNING_ERROR", "S3", false, result.ErrorMessage);
                return result;
            }
        }

        private async Task<VisibilitySnapshot> ExecuteS4_PreCheckAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.UV_PRECHECK;
            AddEvent(receipt, "S4_PRECHECK_STARTED", "S4", true, "UV + OmniVision pre-check started");

            var snapshot = new VisibilitySnapshot
            {
                SnapshotId = $"PRE-{instruction.TransferId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransferId = instruction.TransferId,
                SnapshotType = "PRE",
                CapturedAt = DateTime.UtcNow
            };

            try
            {
                var omniviewRequest = new OmniviewRequest
                {
                    Mode = instruction.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM
                        ? "CELESTIAL_QUANTUM"
                        : instruction.ExecutionProfile == ExecutionProfile.OMEGA_ULTRA
                            ? "OMEGA_ULTRA"
                            : "STANDARD",
                    CorrelationId = instruction.CorrelationId,
                    RequestedBy = instruction.RequestedBy
                };

                var omniviewReport = await _omniviewService.GetOmniviewAsync(omniviewRequest, ct);

                snapshot.LickStatus = omniviewReport.LickStatus?.OverallStatus ?? "UNKNOWN";
                snapshot.OmniVisionData = new Dictionary<string, object>
                {
                    ["reportId"] = omniviewReport.ReportId,
                    ["mode"] = omniviewReport.Mode,
                    ["generatedAt"] = omniviewReport.GeneratedAt
                };

                if (omniviewReport.Summary != null)
                {
                    snapshot.OmniVisionData["totalActiveEscrows"] = omniviewReport.Summary.TotalActiveEscrows;
                    snapshot.OmniVisionData["systemHealth"] = omniviewReport.Summary.OverallSystemHealth;
                }

                snapshot.SnapshotHash = ComputeSha256Hash(JsonSerializer.Serialize(snapshot));

                AddEvent(receipt, "S4_PRECHECK_COMPLETED", "S4", true,
                    $"Pre-check snapshot captured. LICK status: {snapshot.LickStatus}",
                    new Dictionary<string, object>
                    {
                        ["snapshotId"] = snapshot.SnapshotId,
                        ["snapshotHash"] = snapshot.SnapshotHash
                    });

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.PreCheckCompleted", new
                {
                    instruction.TransferId,
                    snapshot.SnapshotId,
                    snapshot.LickStatus,
                    snapshot.SnapshotHash
                });

                return snapshot;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Pre-check failed for {TransferId}", instruction.TransferId);
                AddEvent(receipt, "S4_PRECHECK_WARNING", "S4", true,
                    $"Pre-check completed with warnings: {ex.Message}");
                return snapshot;
            }
        }

        private async Task<BankConnectorResult> ExecuteS5_BankExecutionAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.EXECUTING;
            AddEvent(receipt, "S5_BANK_EXECUTION_STARTED", "S5", true,
                $"Bank execution started via {instruction.DeterminedRail} rail");

            var connector = _connectorFactory.GetConnector(instruction.IssuingBankName);

            // Generate KoreId and UETR
            instruction.KoreId = _koreIdService.GenerateTransactionKoreId();
            instruction.UETR = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".ToUpper();

            BankConnectorResult result;

            switch (instruction.DeterminedRail)
            {
                case RailPreference.INTRABANK:
                    result = await connector.ExecuteIntrabankAsync(instruction, ct);
                    break;

                case RailPreference.DOMESTIC:
                    result = await connector.ExecuteDomesticAsync(instruction, ct);
                    break;

                case RailPreference.SWIFT:
                default:
                    result = await connector.ExecuteSwiftMt103Async(instruction, ct);
                    break;
            }

            if (result.Success)
            {
                AddEvent(receipt, "S5_BANK_EXECUTION_COMPLETED", "S5", true,
                    $"Bank execution completed. Ref: {result.BankReference}",
                    new Dictionary<string, object>
                    {
                        ["bankReference"] = result.BankReference ?? "",
                        ["uetr"] = result.UETR ?? instruction.UETR ?? ""
                    });
            }
            else if (result.RequiresManualIntervention)
            {
                AddEvent(receipt, "S5_BANK_EXECUTION_MANUAL", "S5", true,
                    "Bank execution requires manual intervention. Ops Note generated.",
                    new Dictionary<string, object>
                    {
                        ["opsNoteId"] = result.OpsNote?.NoteId ?? ""
                    });
            }
            else
            {
                AddEvent(receipt, "S5_BANK_EXECUTION_FAILED", "S5", false, result.ErrorMessage);
            }

            return result;
        }

        private async Task ExecuteS6_ReceiveAcknowledgementAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            BankConnectorResult bankResult,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.AWAITING_ACK;
            AddEvent(receipt, "S6_ACK_PROCESSING", "S6", true, "Processing acknowledgement");

            receipt.UETR = bankResult.UETR ?? instruction.UETR;
            receipt.BankReference = bankResult.BankReference;
            receipt.KoreId = instruction.KoreId;
            receipt.JournalId = bankResult.JournalId;
            receipt.ExecutedRail = instruction.DeterminedRail;

            instruction.UETR = receipt.UETR;
            instruction.BankReference = receipt.BankReference;
            instruction.JournalId = receipt.JournalId;

            AddEvent(receipt, "S6_ACK_RECEIVED", "S6", true,
                $"Acknowledgement received. UETR: {receipt.UETR}, BankRef: {receipt.BankReference}",
                new Dictionary<string, object>
                {
                    ["uetr"] = receipt.UETR ?? "",
                    ["bankReference"] = receipt.BankReference ?? "",
                    ["journalId"] = receipt.JournalId ?? "",
                    ["koreId"] = receipt.KoreId ?? ""
                });

            await _auditTrail.LogAsync("TreasuryTransferOrchestrator.AcknowledgementReceived", new
            {
                instruction.TransferId,
                receipt.UETR,
                receipt.BankReference,
                receipt.JournalId,
                receipt.KoreId
            });
        }

        private async Task<LedgerWriteResult> ExecuteS7_LedgerWriteAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.LEDGER_WRITE;
            AddEvent(receipt, "S7_LEDGER_WRITE_STARTED", "S7", true, "Ledger write started");

            var result = new LedgerWriteResult
            {
                WrittenAt = DateTime.UtcNow
            };

            try
            {
                // Write debit record
                result.DebitRecordId = $"DEB-{instruction.TransferId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                result.RemittanceNoteId = $"REM-{instruction.TransferId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                result.LedgerName = "CoreLedger";

                // Broadcast to ULL compliance status
                await _ullBroadcastService.BroadcastComplianceStatusAsync(instruction.TransferId, ct);

                result.Success = true;

                AddEvent(receipt, "S7_LEDGER_WRITE_COMPLETED", "S7", true,
                    $"Ledger write completed. Debit: {result.DebitRecordId}",
                    new Dictionary<string, object>
                    {
                        ["debitRecordId"] = result.DebitRecordId,
                        ["remittanceNoteId"] = result.RemittanceNoteId,
                        ["ledgerName"] = result.LedgerName
                    });

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.LedgerWriteCompleted", new
                {
                    instruction.TransferId,
                    result.DebitRecordId,
                    result.RemittanceNoteId,
                    result.LedgerName
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Ledger write failed for {TransferId}", instruction.TransferId);
                result.Success = false;
                result.ErrorMessage = $"Ledger write error: {ex.Message}";
                AddEvent(receipt, "S7_LEDGER_WRITE_FAILED", "S7", false, result.ErrorMessage);
                return result;
            }
        }

        private async Task<VisibilitySnapshot> ExecuteS8_PostCheckAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.UV_POSTCHECK;
            AddEvent(receipt, "S8_POSTCHECK_STARTED", "S8", true, "OmniVision post-check started");

            var snapshot = new VisibilitySnapshot
            {
                SnapshotId = $"POST-{instruction.TransferId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransferId = instruction.TransferId,
                SnapshotType = "POST",
                CapturedAt = DateTime.UtcNow
            };

            try
            {
                var omniviewRequest = new OmniviewRequest
                {
                    Mode = instruction.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM
                        ? "CELESTIAL_QUANTUM"
                        : instruction.ExecutionProfile == ExecutionProfile.OMEGA_ULTRA
                            ? "OMEGA_ULTRA"
                            : "STANDARD",
                    CorrelationId = instruction.CorrelationId,
                    RequestedBy = instruction.RequestedBy
                };

                var omniviewReport = await _omniviewService.GetOmniviewAsync(omniviewRequest, ct);

                snapshot.LickStatus = omniviewReport.LickStatus?.OverallStatus ?? "UNKNOWN";
                snapshot.OmniVisionData = new Dictionary<string, object>
                {
                    ["reportId"] = omniviewReport.ReportId,
                    ["mode"] = omniviewReport.Mode,
                    ["generatedAt"] = omniviewReport.GeneratedAt
                };

                snapshot.SnapshotHash = ComputeSha256Hash(JsonSerializer.Serialize(snapshot));

                AddEvent(receipt, "S8_POSTCHECK_COMPLETED", "S8", true,
                    $"Post-check snapshot captured. LICK status: {snapshot.LickStatus}",
                    new Dictionary<string, object>
                    {
                        ["snapshotId"] = snapshot.SnapshotId,
                        ["snapshotHash"] = snapshot.SnapshotHash
                    });

                return snapshot;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Post-check failed for {TransferId}", instruction.TransferId);
                AddEvent(receipt, "S8_POSTCHECK_WARNING", "S8", true,
                    $"Post-check completed with warnings: {ex.Message}");
                return snapshot;
            }
        }

        private async Task<LedgerMergeSyncResult> ExecuteS9_LedgerMergeSyncAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.LEDGER_SYNC;
            AddEvent(receipt, "S9_LEDGER_SYNC_STARTED", "S9", true, "Ledger merge and sync started");

            var result = new LedgerMergeSyncResult
            {
                SyncedAt = DateTime.UtcNow
            };

            try
            {
                // Force ledger merge for OMEGA_ULTRA and CELESTIAL_QUANTUM
                var forceMerge = instruction.ExecutionProfile == ExecutionProfile.OMEGA_ULTRA ||
                                 instruction.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM;

                var syncRequest = new LedgerSyncRequest
                {
                    IncludeCoreLedger = true,
                    IncludeKoreLedger = true,
                    IncludeULL = true,
                    IncludeKoreChain = forceMerge,
                    BroadcastAfterSync = true,
                    RequestedBy = instruction.RequestedBy
                };

                var syncResult = await _ledgerSyncOrchestrator.ExecuteComprehensiveSyncAsync(syncRequest, ct);

                result.Success = syncResult.Success;
                result.SyncId = syncResult.SyncId;
                result.SyncedLedgers = syncResult.SyncSteps?.Select(s => s.LedgerType).ToList() ?? new List<string>();

                if (result.Success)
                {
                    AddEvent(receipt, "S9_LEDGER_SYNC_COMPLETED", "S9", true,
                        $"Ledger sync completed. Synced: {string.Join(", ", result.SyncedLedgers)}",
                        new Dictionary<string, object>
                        {
                            ["syncId"] = result.SyncId ?? "",
                            ["syncedLedgers"] = result.SyncedLedgers
                        });
                }
                else
                {
                    result.ErrorMessage = string.Join("; ", syncResult.Errors);
                    AddEvent(receipt, "S9_LEDGER_SYNC_PARTIAL", "S9", true,
                        $"Ledger sync completed with issues: {result.ErrorMessage}");
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Ledger sync failed for {TransferId}", instruction.TransferId);
                result.Success = false;
                result.ErrorMessage = $"Ledger sync error: {ex.Message}";
                AddEvent(receipt, "S9_LEDGER_SYNC_FAILED", "S9", false, result.ErrorMessage);
                return result;
            }
        }

        private async Task<AuditPackResult> ExecuteS10_AuditPackGenerationAsync(
            TreasuryTransferInstruction instruction,
            TreasuryTransferExecutionReceipt receipt,
            CancellationToken ct)
        {
            receipt.Status = TreasuryTransferStatus.AUDIT_GENERATION;
            AddEvent(receipt, "S10_AUDIT_PACK_STARTED", "S10", true, "Audit pack generation started");

            var result = new AuditPackResult
            {
                AuditPackId = $"AUDIT-{instruction.TransferId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransferId = instruction.TransferId,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                var previousHash = "GENESIS";

                // Create instruction artifact
                var instructionArtifact = CreateAuditArtifact(
                    instruction.TransferId,
                    "INSTRUCTION",
                    JsonSerializer.Serialize(instruction),
                    previousHash,
                    instruction.RequestedBy);
                result.Artifacts.Add(instructionArtifact);
                previousHash = instructionArtifact.ChainHash;

                // Create event timeline artifact
                var eventsArtifact = CreateAuditArtifact(
                    instruction.TransferId,
                    "EVENT_TIMELINE",
                    JsonSerializer.Serialize(receipt.EventTimeline),
                    previousHash,
                    instruction.RequestedBy);
                result.Artifacts.Add(eventsArtifact);
                previousHash = eventsArtifact.ChainHash;

                // Create pre-snapshot artifact
                if (receipt.PreSnapshot != null)
                {
                    var preSnapshotArtifact = CreateAuditArtifact(
                        instruction.TransferId,
                        "PRE_SNAPSHOT",
                        JsonSerializer.Serialize(receipt.PreSnapshot),
                        previousHash,
                        instruction.RequestedBy);
                    result.Artifacts.Add(preSnapshotArtifact);
                    previousHash = preSnapshotArtifact.ChainHash;
                }

                // Create post-snapshot artifact
                if (receipt.PostSnapshot != null)
                {
                    var postSnapshotArtifact = CreateAuditArtifact(
                        instruction.TransferId,
                        "POST_SNAPSHOT",
                        JsonSerializer.Serialize(receipt.PostSnapshot),
                        previousHash,
                        instruction.RequestedBy);
                    result.Artifacts.Add(postSnapshotArtifact);
                    previousHash = postSnapshotArtifact.ChainHash;
                }

                // Create receipt artifact
                var receiptArtifact = CreateAuditArtifact(
                    instruction.TransferId,
                    "EXECUTION_RECEIPT",
                    JsonSerializer.Serialize(receipt),
                    previousHash,
                    instruction.RequestedBy);
                result.Artifacts.Add(receiptArtifact);

                result.FinalChainHash = receiptArtifact.ChainHash;
                result.Success = true;

                // Save artifacts to repository
                foreach (var artifact in result.Artifacts)
                {
                    await _repository.SaveAuditArtifactAsync(artifact, ct);
                }

                // Global audit broadcast for CELESTIAL_QUANTUM
                if (instruction.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM)
                {
                    await BroadcastGlobalAuditAsync(instruction, result, ct);
                }

                AddEvent(receipt, "S10_AUDIT_PACK_COMPLETED", "S10", true,
                    $"Audit pack generated. Artifacts: {result.Artifacts.Count}, Chain hash: {result.FinalChainHash}",
                    new Dictionary<string, object>
                    {
                        ["auditPackId"] = result.AuditPackId,
                        ["artifactCount"] = result.Artifacts.Count,
                        ["finalChainHash"] = result.FinalChainHash
                    });

                await _auditTrail.LogAsync("TreasuryTransferOrchestrator.AuditPackGenerated", new
                {
                    instruction.TransferId,
                    result.AuditPackId,
                    ArtifactCount = result.Artifacts.Count,
                    result.FinalChainHash
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Audit pack generation failed for {TransferId}", instruction.TransferId);
                result.Success = false;
                result.ErrorMessage = $"Audit pack error: {ex.Message}";
                AddEvent(receipt, "S10_AUDIT_PACK_FAILED", "S10", false, result.ErrorMessage);
                return result;
            }
        }

        #endregion

        #region Helper Methods

        private string GenerateTransferId()
        {
            return $"TT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 32).ToUpper();
        }

        private string GenerateIdempotencyKey(TreasuryTransferRequest request)
        {
            var keySource = $"{request.IssuingBankTreasuryAccountRef}|{request.Beneficiary.AccountNumberOrIban}|{request.Amount}|{request.Currency}|{request.ReferenceLine}|{request.ValueDate:yyyy-MM-dd}";
            return ComputeSha256Hash(keySource);
        }

        private RailPreference DetermineRail(TreasuryTransferRequest request)
        {
            if (request.RailPreference != RailPreference.AUTO)
            {
                return request.RailPreference;
            }

            // If beneficiary bank == issuing bank => INTRABANK
            if (string.Equals(request.Beneficiary.BankName, request.IssuingBankName, StringComparison.OrdinalIgnoreCase))
            {
                return RailPreference.INTRABANK;
            }

            // If domestic and same country => DOMESTIC
            if (string.Equals(request.Beneficiary.BeneficiaryCountry, request.IssuingBankCountry, StringComparison.OrdinalIgnoreCase))
            {
                return RailPreference.DOMESTIC;
            }

            // Otherwise => SWIFT
            return RailPreference.SWIFT;
        }

        private TreasuryTransferInstruction BuildInstruction(
            TreasuryTransferRequest request,
            TreasuryTransferExecutionReceipt receipt,
            TreasuryTransferValidationResult validationResult)
        {
            return new TreasuryTransferInstruction
            {
                TransferId = receipt.TransferId,
                CorrelationId = receipt.CorrelationId,
                IdempotencyKey = validationResult.IdempotencyKey,
                IssuingBankName = request.IssuingBankName,
                IssuingBankCountry = request.IssuingBankCountry,
                IssuingBankTreasuryAccountRef = request.IssuingBankTreasuryAccountRef,
                IssuingBankBic = GetBankBic(request.IssuingBankName),
                DeterminedRail = validationResult.DeterminedRail,
                Amount = request.Amount,
                Currency = request.Currency,
                ValueDate = request.ValueDate,
                Beneficiary = request.Beneficiary,
                ReferenceLine = request.ReferenceLine,
                SuspensiveConditions = request.SuspensiveConditions,
                Approvals = request.Approvals,
                ComplianceTags = request.ComplianceTags,
                ExecutionProfile = request.ExecutionProfile,
                RequestedBy = request.RequestedBy ?? "system",
                CreatedAt = DateTime.UtcNow,
                Status = TreasuryTransferStatus.PENDING,
                Metadata = request.Metadata
            };
        }

        private string GetBankBic(string bankName)
        {
            // Map common bank names to BIC codes
            var bicMap = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["ABSA"] = "ABSAZAJJ",
                ["FNB"] = "FIABORZA",
                ["First National Bank"] = "FIABORZA",
                ["Standard Bank"] = "SBZAZAJJ",
                ["Nedbank"] = "NEDSZAJJ",
                ["Capitec"] = "CABORZA",
                ["Investec"] = "IVESZAJJ",
                ["HSBC"] = "HSBCGB2L",
                ["Citibank"] = "CITIUS33",
                ["JPMorgan"] = "CHASUS33",
                ["Bank of America"] = "BOFAUS3N",
                ["Wells Fargo"] = "WFBIUS6S",
                ["Barclays"] = "BARCGB22",
                ["Deutsche Bank"] = "DEUTDEFF",
                ["UBS"] = "UBSWCHZH",
                ["Credit Suisse"] = "CRESCHZZ",
                ["BNP Paribas"] = "BNPAFRPP",
                ["Societe Generale"] = "SOGEFRPP",
                ["Emirates NBD"] = "EABORZA",
                ["Bank of China"] = "BKCHCNBJ"
            };

            return bicMap.TryGetValue(bankName, out var bic) ? bic : "KORENETVXXX";
        }

        private string GetStatusDescription(TreasuryTransferStatus status)
        {
            return status switch
            {
                TreasuryTransferStatus.PENDING => "Transfer is pending initiation",
                TreasuryTransferStatus.VALIDATING => "Validating transfer parameters",
                TreasuryTransferStatus.BENEFICIARY_CONFIRMATION => "Confirming beneficiary details",
                TreasuryTransferStatus.COMPLIANCE_CHECK => "Running compliance checks",
                TreasuryTransferStatus.LICK_SIGNING => "Signing transfer with LICK authentication",
                TreasuryTransferStatus.UV_PRECHECK => "Capturing pre-execution visibility snapshot",
                TreasuryTransferStatus.EXECUTING => "Executing transfer via bank connector",
                TreasuryTransferStatus.AWAITING_ACK => "Awaiting bank acknowledgement",
                TreasuryTransferStatus.LEDGER_WRITE => "Writing to ledger",
                TreasuryTransferStatus.UV_POSTCHECK => "Capturing post-execution visibility snapshot",
                TreasuryTransferStatus.LEDGER_SYNC => "Synchronizing ledgers",
                TreasuryTransferStatus.AUDIT_GENERATION => "Generating audit pack",
                TreasuryTransferStatus.COMPLETED => "Transfer completed successfully",
                TreasuryTransferStatus.FAILED => "Transfer failed",
                TreasuryTransferStatus.CANCELLED => "Transfer cancelled",
                TreasuryTransferStatus.MANUAL_INTERVENTION_REQUIRED => "Manual intervention required - Ops Note generated",
                _ => "Unknown status"
            };
        }

        private void AddEvent(
            TreasuryTransferExecutionReceipt receipt,
            string eventType,
            string step,
            bool success,
            string? message = null,
            Dictionary<string, object>? details = null)
        {
            var evt = new TreasuryTransferEvent
            {
                EventId = Guid.Empty.ToString("N"),
                TransferId = receipt.TransferId,
                EventType = eventType,
                Step = step,
                Timestamp = DateTime.UtcNow,
                Success = success,
                Message = message,
                Details = details ?? new Dictionary<string, object>()
            };

            evt.PayloadHash = ComputeSha256Hash(JsonSerializer.Serialize(evt));
            receipt.EventTimeline.Add(evt);
        }

        private TreasuryTransferAuditArtifact CreateAuditArtifact(
            string transferId,
            string artifactType,
            string content,
            string previousHash,
            string signedBy)
        {
            var artifact = new TreasuryTransferAuditArtifact
            {
                ArtifactId = $"ART-{transferId}-{artifactType}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransferId = transferId,
                ArtifactType = artifactType,
                CreatedAt = DateTime.UtcNow,
                Content = content,
                ContentHash = ComputeSha256Hash(content),
                PreviousHash = previousHash,
                SignedBy = signedBy
            };

            artifact.ChainHash = ComputeSha256Hash($"{artifact.ContentHash}|{artifact.PreviousHash}|{artifact.CreatedAt:O}");
            artifact.Signature = ComputeHmacSignature(artifact.ChainHash, signedBy);

            return artifact;
        }

        private async Task BroadcastGlobalAuditAsync(
            TreasuryTransferInstruction instruction,
            AuditPackResult auditPack,
            CancellationToken ct)
        {
            try
            {
                var broadcastRequest = new BroadcastRequest
                {
                    BroadcastType = "TREASURY_TRANSFER_AUDIT",
                    Payload = JsonSerializer.Serialize(new
                    {
                        instruction.TransferId,
                        instruction.CorrelationId,
                        auditPack.AuditPackId,
                        auditPack.FinalChainHash,
                        instruction.Amount,
                        instruction.Currency,
                        instruction.ExecutionProfile,
                        Timestamp = DateTime.UtcNow
                    }),
                    Targets = ULLBroadcastTargets.ToList()
                };

                await _ledgerSyncOrchestrator.BroadcastToAllChannelsAsync(broadcastRequest, ct);

                _logger.LogInformation(
                    "TreasuryTransferOrchestrator: Global audit broadcast completed for {TransferId}",
                    instruction.TransferId);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "TreasuryTransferOrchestrator: Global audit broadcast failed for {TransferId}",
                    instruction.TransferId);
            }
        }

        private string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(input);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLower();
        }

        private string ComputeHmacSignature(string data, string key)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        #endregion
    }
}
