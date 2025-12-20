using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Services;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// Post-Certificate Execution Service Interface
    /// Orchestrates local bank posting actions after Global Final Release Certificate issuance.
    /// Version: 7.7.7
    /// </summary>
    public interface IPostCertificateExecutionService
    {
        Task<PostCertificateExecutionResult> ExecutePostCertificateWorkflowAsync(
            PostCertificateExecutionRequest request,
            CancellationToken ct = default);

        Task<PostCertificateExecutionResult> ProcessCertificateIssuedEventAsync(
            GlobalFinalReleaseCompletedEvent evt,
            CancellationToken ct = default);

        Task<CertificateValidationResult> ValidateCertificateForPostingAsync(
            string certificateId,
            CancellationToken ct = default);

        Task<PostingExecutionStatusResponse> GetExecutionStatusAsync(
            string executionId,
            CancellationToken ct = default);

        Task<bool> AcknowledgePostingAsync(
            PostingAcknowledgementRequest request,
            CancellationToken ct = default);

        Task<bool> ConfirmPostingAsync(
            PostingConfirmationRequest request,
            CancellationToken ct = default);

        Task<bool> MarkPostingFailedAsync(
            PostingFailureRequest request,
            CancellationToken ct = default);

        Task<bool> ForceExecutePostingAsync(
            SentinelExecuteLocalPostingAction action,
            CancellationToken ct = default);

        Task CheckAndEscalateOverdueExecutionsAsync(CancellationToken ct = default);
    }

    /// <summary>
    /// Post-Certificate Execution Service Implementation
    /// Implements the Post-Certificate Execution Layer (PCEL) that activates immediately
    /// after a Global Final Release Certificate is issued.
    /// </summary>
    public class PostCertificateExecutionService : IPostCertificateExecutionService
    {
        private readonly ILogger<PostCertificateExecutionService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ISystemClearanceCertificateService _certificateService;
        private readonly IPostingInstructionGenerator _instructionGenerator;
        private readonly ILocalPostingExecutionTracker _executionTracker;
        private readonly IUniversalLickService _lickService;
        private readonly IOmniviewVisibilityService _omniviewService;

        private static readonly ConcurrentDictionary<string, PostingInstructionEntity> _instructions = new();
        private static readonly ConcurrentDictionary<string, LocalPostingExecutionEntity> _executions = new();

        private const string OPS_MESSAGE_TEMPLATE = @"
================================================================================
                    GLOBAL FINAL RELEASE - LOCAL POSTING REQUIRED
================================================================================

ATTENTION: Treasury Operations Team

Funds have completed Global Final Release and must now be posted to the 
beneficiary account immediately. Release any suspense, mirror, or treasury 
holding entries.

--------------------------------------------------------------------------------
INSTRUCTION DETAILS
--------------------------------------------------------------------------------
Instruction ID:      {0}
Certificate ID:      {1}
Global Operation ID: {2}
UETR:               {3}

--------------------------------------------------------------------------------
BENEFICIARY DETAILS
--------------------------------------------------------------------------------
Beneficiary Name:    {4}
Beneficiary Bank:    {5}
Beneficiary Account: {6}
Amount:              {7} {8}
Value Date:          {9}

--------------------------------------------------------------------------------
EXECUTION INSTRUCTIONS
--------------------------------------------------------------------------------
Instruction Type:    {10}
Execution Path:      {11}
Execution Flag:      {12}

--------------------------------------------------------------------------------
REQUIRED ACTIONS
--------------------------------------------------------------------------------
1. Release any suspense entries related to this transaction
2. Post credit to beneficiary account
3. Close any mirror entries
4. Confirm posting completion via Sentinel or callback

SLA DEADLINE: {13} UTC ({14} minutes from dispatch)

================================================================================
                    KORE COLLECTIVE PTY LTD - TREASURY OPERATIONS
================================================================================";

        public PostCertificateExecutionService(
            ILogger<PostCertificateExecutionService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ISystemClearanceCertificateService certificateService,
            IPostingInstructionGenerator instructionGenerator,
            ILocalPostingExecutionTracker executionTracker,
            IUniversalLickService lickService,
            IOmniviewVisibilityService omniviewService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _certificateService = certificateService;
            _instructionGenerator = instructionGenerator;
            _executionTracker = executionTracker;
            _lickService = lickService;
            _omniviewService = omniviewService;
        }

        public async Task<PostCertificateExecutionResult> ExecutePostCertificateWorkflowAsync(
            PostCertificateExecutionRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("PCEL");
            _logger.LogInformation(
                "PCEL: Starting post-certificate execution workflow for certificate {CertificateId}, TraceId: {TraceId}",
                SanitizeForLog(request.CertificateId), traceId);

            var result = new PostCertificateExecutionResult
            {
                CertificateId = request.CertificateId,
                TraceId = traceId,
                ExecutedAt = DateTime.UtcNow
            };

            try
            {
                // Step 1: Validate certificate
                var validationResult = await ValidateCertificateForPostingAsync(request.CertificateId, ct);
                if (!validationResult.IsValid && !request.ForcePosting)
                {
                    result.Success = false;
                    result.ErrorCode = "CERTIFICATE_VALIDATION_FAILED";
                    result.ErrorMessage = string.Join("; ", validationResult.ValidationErrors);
                    _logger.LogWarning(
                        "PCEL: Certificate validation failed for {CertificateId}: {Errors}",
                        SanitizeForLog(request.CertificateId), result.ErrorMessage);
                    return result;
                }

                // Step 2: Get certificate details
                var certificate = await _certificateService.GetCertificateAsync(request.CertificateId, ct);
                if (certificate == null)
                {
                    result.Success = false;
                    result.ErrorCode = "CERTIFICATE_NOT_FOUND";
                    result.ErrorMessage = $"Certificate not found: {request.CertificateId}";
                    return result;
                }

                // Step 3: Generate posting instruction
                var instruction = await _instructionGenerator.GeneratePostingInstructionAsync(
                    certificate, request.SlaMinutes, ct);
                
                _instructions[instruction.InstructionId] = instruction;
                result.InstructionId = instruction.InstructionId;

                await _auditTrail.LogAsync("PCEL.InstructionGenerated", new
                {
                    instruction.InstructionId,
                    instruction.CertificateId,
                    instruction.GlobalOperationId,
                    instruction.InstructionType,
                    instruction.ExecutionPath,
                    instruction.ExecutionFlag,
                    traceId
                });

                // Step 4: Create execution tracker
                var execution = await _executionTracker.CreateExecutionAsync(
                    instruction, request.SlaMinutes, ct);
                
                _executions[execution.ExecutionId] = execution;
                result.ExecutionId = execution.ExecutionId;
                result.State = LocalPostingExecutionState.PENDING;

                // Step 5: Dispatch to ops
                var dispatchTargets = new List<DispatchTarget>
                {
                    DispatchTarget.TREASURY_OPS_QUEUE,
                    DispatchTarget.SENTINEL_OPERATOR_CONSOLE
                };

                if (request.NotifyBank)
                {
                    dispatchTargets.Add(DispatchTarget.BANK_API);
                }

                await DispatchPostingInstructionAsync(instruction, execution, dispatchTargets, ct);
                result.DispatchedTo = dispatchTargets.Select(t => t.ToString()).ToList();

                // Step 6: Publish events
                await PublishLocalPostingRequiredEventAsync(instruction, dispatchTargets, ct);

                result.Success = true;

                await _auditTrail.LogAsync("PCEL.WorkflowCompleted", new
                {
                    result.CertificateId,
                    result.InstructionId,
                    result.ExecutionId,
                    result.State,
                    result.DispatchedTo,
                    traceId
                });

                _logger.LogInformation(
                    "PCEL: Post-certificate execution workflow completed for {CertificateId}, ExecutionId: {ExecutionId}",
                    SanitizeForLog(request.CertificateId), result.ExecutionId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "PCEL: Post-certificate execution workflow failed for {CertificateId}",
                    SanitizeForLog(request.CertificateId));

                result.Success = false;
                result.ErrorCode = "WORKFLOW_FAILED";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("PCEL.WorkflowFailed", new
                {
                    request.CertificateId,
                    Error = ex.Message,
                    traceId
                });

                return result;
            }
        }

        public async Task<PostCertificateExecutionResult> ProcessCertificateIssuedEventAsync(
            GlobalFinalReleaseCompletedEvent evt,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "PCEL: Processing GlobalFinalReleaseCompleted event for certificate {CertificateId}",
                SanitizeForLog(evt.CertificateId));

            var request = new PostCertificateExecutionRequest
            {
                CertificateId = evt.CertificateId,
                ForcePosting = false,
                NotifyBank = true,
                SlaMinutes = 30,
                CorrelationId = evt.EventId
            };

            return await ExecutePostCertificateWorkflowAsync(request, ct);
        }

        public async Task<CertificateValidationResult> ValidateCertificateForPostingAsync(
            string certificateId,
            CancellationToken ct = default)
        {
            var result = new CertificateValidationResult
            {
                CertificateId = certificateId,
                ValidatedAt = DateTime.UtcNow
            };

            try
            {
                var certificate = await _certificateService.GetCertificateAsync(certificateId, ct);
                if (certificate == null)
                {
                    result.IsValid = false;
                    result.ValidationErrors.Add("Certificate not found");
                    return result;
                }

                // Validate LICK status
                result.LickAuthenticated = !string.IsNullOrEmpty(certificate.LickSignature) &&
                                          !string.IsNullOrEmpty(certificate.SystemSignature);
                if (!result.LickAuthenticated)
                {
                    result.ValidationErrors.Add("LICK authentication not verified");
                }

                // Validate UV status (fund state visible)
                result.UvVerified = certificate.FundStateVisible;
                if (!result.UvVerified)
                {
                    result.ValidationErrors.Add("UV verification failed - funds not visible");
                }

                // Validate OmniVision status (fund state available)
                result.OmniVisionVerified = certificate.FundStateAvailable;
                if (!result.OmniVisionVerified)
                {
                    result.ValidationErrors.Add("OmniVision verification failed - funds not available");
                }

                // Validate Reconciliation status (fund state spendable + posting status)
                result.ReconciliationComplete = certificate.FundStateSpendable &&
                                               certificate.PostingStatus == "POSTED_REALTIME";
                if (!result.ReconciliationComplete)
                {
                    result.ValidationErrors.Add("Reconciliation not complete");
                }

                // Check if certificate is invalidated
                if (certificate.Invalidated)
                {
                    result.ValidationErrors.Add("Certificate has been invalidated");
                }

                result.IsValid = result.LickAuthenticated &&
                                result.UvVerified &&
                                result.OmniVisionVerified &&
                                result.ReconciliationComplete &&
                                !certificate.Invalidated;

                await _auditTrail.LogAsync("PCEL.CertificateValidated", new
                {
                    certificateId,
                    result.IsValid,
                    result.LickAuthenticated,
                    result.UvVerified,
                    result.OmniVisionVerified,
                    result.ReconciliationComplete,
                    ValidationErrors = result.ValidationErrors
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PCEL: Certificate validation failed for {CertificateId}",
                    SanitizeForLog(certificateId));
                result.IsValid = false;
                result.ValidationErrors.Add($"Validation error: {ex.Message}");
                return result;
            }
        }

        public async Task<PostingExecutionStatusResponse> GetExecutionStatusAsync(
            string executionId,
            CancellationToken ct = default)
        {
            var response = new PostingExecutionStatusResponse
            {
                ExecutionId = executionId
            };

            if (!_executions.TryGetValue(executionId, out var execution))
            {
                response.StateDescription = "Execution not found";
                return response;
            }

            response.InstructionId = execution.InstructionId;
            response.CertificateId = execution.CertificateId;
            response.State = Enum.Parse<LocalPostingExecutionState>(execution.State);
            response.StateDescription = GetStateDescription(response.State);
            response.CreatedAt = execution.CreatedAt;
            response.AcknowledgedAt = execution.AcknowledgedAt;
            response.PostedAt = execution.PostedAt;
            response.SlaDeadline = execution.SlaDeadline;
            response.SlaBreached = execution.SlaDeadline.HasValue && 
                                   DateTime.UtcNow > execution.SlaDeadline.Value &&
                                   response.State != LocalPostingExecutionState.POSTED;
            response.EscalationLevel = Enum.Parse<EscalationLevel>(execution.EscalationLevel);
            response.CustomerVisibilityReleased = execution.CustomerVisibilityReleased;

            if (_instructions.TryGetValue(execution.InstructionId, out var instruction))
            {
                response.Instruction = instruction;
            }

            return response;
        }

        public async Task<bool> AcknowledgePostingAsync(
            PostingAcknowledgementRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "PCEL: Acknowledging posting for execution {ExecutionId} by {AcknowledgedBy}",
                SanitizeForLog(request.ExecutionId), SanitizeForLog(request.AcknowledgedBy));

            if (!_executions.TryGetValue(request.ExecutionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found: {ExecutionId}",
                    SanitizeForLog(request.ExecutionId));
                return false;
            }

            execution.State = LocalPostingExecutionState.ACKNOWLEDGED.ToString();
            execution.AcknowledgedAt = DateTime.UtcNow;
            execution.AcknowledgedBy = request.AcknowledgedBy;
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.PostingAcknowledged", new
            {
                request.ExecutionId,
                execution.InstructionId,
                execution.CertificateId,
                request.AcknowledgedBy,
                execution.AcknowledgedAt
            });

            return true;
        }

        public async Task<bool> ConfirmPostingAsync(
            PostingConfirmationRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "PCEL: Confirming posting for execution {ExecutionId} by {PostedBy}",
                SanitizeForLog(request.ExecutionId), SanitizeForLog(request.PostedBy));

            if (!_executions.TryGetValue(request.ExecutionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found: {ExecutionId}",
                    SanitizeForLog(request.ExecutionId));
                return false;
            }

            execution.State = LocalPostingExecutionState.POSTED.ToString();
            execution.PostedAt = DateTime.UtcNow;
            execution.PostedBy = request.PostedBy;
            execution.BankReference = request.BankReference;
            execution.JournalId = request.JournalId;
            execution.PostingConfirmationHash = ComputeConfirmationHash(execution);
            execution.UpdatedAt = DateTime.UtcNow;

            // Release customer visibility
            execution.CustomerVisibilityReleased = true;
            execution.CustomerVisibilityReleasedAt = DateTime.UtcNow;
            execution.LedgerFlagsUpdated = true;
            execution.LedgerFlagsUpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.PostingConfirmed", new
            {
                request.ExecutionId,
                execution.InstructionId,
                execution.CertificateId,
                request.PostedBy,
                request.BankReference,
                request.JournalId,
                execution.PostingConfirmationHash,
                execution.PostedAt,
                execution.CustomerVisibilityReleased
            });

            // Publish confirmation event
            await PublishLocalPostingConfirmedEventAsync(execution, ct);

            _logger.LogInformation(
                "PCEL: Posting confirmed for execution {ExecutionId}, customer visibility released",
                SanitizeForLog(request.ExecutionId));

            return true;
        }

        public async Task<bool> MarkPostingFailedAsync(
            PostingFailureRequest request,
            CancellationToken ct = default)
        {
            _logger.LogWarning(
                "PCEL: Marking posting as failed for execution {ExecutionId}: {Reason}",
                SanitizeForLog(request.ExecutionId), SanitizeForLog(request.FailureReason));

            if (!_executions.TryGetValue(request.ExecutionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found: {ExecutionId}",
                    SanitizeForLog(request.ExecutionId));
                return false;
            }

            if (request.Retry && execution.RetryCount < execution.MaxRetries)
            {
                execution.RetryCount++;
                execution.State = LocalPostingExecutionState.PENDING.ToString();
                execution.UpdatedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("PCEL.PostingRetry", new
                {
                    request.ExecutionId,
                    execution.InstructionId,
                    execution.RetryCount,
                    execution.MaxRetries,
                    request.FailureReason
                });

                return true;
            }

            execution.State = LocalPostingExecutionState.FAILED.ToString();
            execution.FailedAt = DateTime.UtcNow;
            execution.FailureReason = request.FailureReason;
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.PostingFailed", new
            {
                request.ExecutionId,
                execution.InstructionId,
                execution.CertificateId,
                request.FailureReason,
                execution.FailedAt
            });

            return true;
        }

        public async Task<bool> ForceExecutePostingAsync(
            SentinelExecuteLocalPostingAction action,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "PCEL: Force executing posting via Sentinel action {ActionId} for execution {ExecutionId}",
                SanitizeForLog(action.ActionId), SanitizeForLog(action.ExecutionId));

            await _auditTrail.LogAsync("PCEL.SentinelForceExecute", new
            {
                action.ActionId,
                action.ActionType,
                action.ExecutionId,
                action.InstructionId,
                action.CertificateId,
                action.ForcePost,
                action.AuthorizedBy
            });

            if (!_executions.TryGetValue(action.ExecutionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for force execute: {ExecutionId}",
                    SanitizeForLog(action.ExecutionId));
                return false;
            }

            if (action.ForcePost)
            {
                // Force post - mark as posted by Sentinel
                execution.State = LocalPostingExecutionState.POSTED.ToString();
                execution.PostedAt = DateTime.UtcNow;
                execution.PostedBy = $"SENTINEL:{action.AuthorizedBy}";
                execution.PostingConfirmationHash = ComputeConfirmationHash(execution);
                execution.CustomerVisibilityReleased = true;
                execution.CustomerVisibilityReleasedAt = DateTime.UtcNow;
                execution.LedgerFlagsUpdated = true;
                execution.LedgerFlagsUpdatedAt = DateTime.UtcNow;
                execution.UpdatedAt = DateTime.UtcNow;

                await PublishLocalPostingConfirmedEventAsync(execution, ct);

                _logger.LogInformation(
                    "PCEL: Sentinel force-posted execution {ExecutionId}",
                    SanitizeForLog(action.ExecutionId));
            }
            else
            {
                // Re-dispatch instruction
                if (_instructions.TryGetValue(execution.InstructionId, out var instruction))
                {
                    var dispatchTargets = new List<DispatchTarget>
                    {
                        DispatchTarget.TREASURY_OPS_QUEUE,
                        DispatchTarget.SENTINEL_OPERATOR_CONSOLE
                    };

                    await DispatchPostingInstructionAsync(instruction, execution, dispatchTargets, ct);
                }
            }

            return true;
        }

        public async Task CheckAndEscalateOverdueExecutionsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("PCEL: Checking for overdue executions to escalate");

            var now = DateTime.UtcNow;
            var overdueExecutions = _executions.Values
                .Where(e => e.State == LocalPostingExecutionState.PENDING.ToString() ||
                           e.State == LocalPostingExecutionState.ACKNOWLEDGED.ToString())
                .Where(e => e.SlaDeadline.HasValue && now > e.SlaDeadline.Value)
                .ToList();

            foreach (var execution in overdueExecutions)
            {
                var overdueBy = now - execution.SlaDeadline!.Value;
                var newEscalationLevel = DetermineEscalationLevel(overdueBy, execution.EscalationLevel);

                if (newEscalationLevel.ToString() != execution.EscalationLevel)
                {
                    execution.EscalationLevel = newEscalationLevel.ToString();
                    execution.EscalatedAt = now;
                    execution.EscalationNote = GenerateEscalationNote(execution, overdueBy, newEscalationLevel);
                    execution.State = LocalPostingExecutionState.ESCALATED.ToString();
                    execution.UpdatedAt = now;

                    await _auditTrail.LogAsync("PCEL.ExecutionEscalated", new
                    {
                        execution.ExecutionId,
                        execution.InstructionId,
                        execution.CertificateId,
                        newEscalationLevel,
                        overdueBy = overdueBy.TotalMinutes,
                        execution.EscalationNote
                    });

                    await PublishEscalationEventAsync(execution, newEscalationLevel, overdueBy, ct);

                    _logger.LogWarning(
                        "PCEL: Escalated execution {ExecutionId} to level {Level}, overdue by {Minutes} minutes",
                        SanitizeForLog(execution.ExecutionId), newEscalationLevel, overdueBy.TotalMinutes);
                }
            }
        }

        #region Private Methods

        private async Task DispatchPostingInstructionAsync(
            PostingInstructionEntity instruction,
            LocalPostingExecutionEntity execution,
            List<DispatchTarget> targets,
            CancellationToken ct)
        {
            var opsMessage = BuildOpsMessage(instruction, execution);
            instruction.OpsMessage = opsMessage;
            instruction.DispatchTargetsJson = JsonSerializer.Serialize(targets);
            instruction.DispatchedAt = DateTime.UtcNow;

            var dispatchMessage = new TreasuryOpsDispatchMessage
            {
                InstructionId = instruction.InstructionId,
                CertificateId = instruction.CertificateId,
                Priority = "HIGH",
                Subject = $"[GAPA RELEASE] Local Posting Required - {instruction.InstructionId}",
                Body = opsMessage,
                Instruction = instruction,
                RequiredActions = new List<string>
                {
                    "Release suspense entries",
                    "Post credit to beneficiary account",
                    "Close mirror entries",
                    "Confirm posting completion"
                },
                SlaMinutes = execution.SlaMinutes,
                SlaDeadline = execution.SlaDeadline ?? DateTime.UtcNow.AddMinutes(execution.SlaMinutes)
            };

            foreach (var target in targets)
            {
                var topic = target switch
                {
                    DispatchTarget.TREASURY_OPS_QUEUE => "treasury.ops.posting",
                    DispatchTarget.SENTINEL_OPERATOR_CONSOLE => "sentinel.ops.posting",
                    DispatchTarget.BANK_API => "bank.api.posting",
                    DispatchTarget.SECURE_EMAIL => "secure.email.posting",
                    DispatchTarget.SWIFT_MT199 => "swift.mt199.posting",
                    _ => "treasury.ops.posting"
                };

                await _messageBus.PublishAsync(topic, dispatchMessage);

                _logger.LogInformation(
                    "PCEL: Dispatched posting instruction {InstructionId} to {Target}",
                    SanitizeForLog(instruction.InstructionId), target);
            }

            await _auditTrail.LogAsync("PCEL.InstructionDispatched", new
            {
                instruction.InstructionId,
                instruction.CertificateId,
                targets,
                instruction.DispatchedAt
            });
        }

        private string BuildOpsMessage(PostingInstructionEntity instruction, LocalPostingExecutionEntity execution)
        {
            return string.Format(OPS_MESSAGE_TEMPLATE,
                instruction.InstructionId,
                instruction.CertificateId,
                instruction.GlobalOperationId,
                instruction.Uetr ?? "N/A",
                instruction.BeneficiaryName,
                instruction.BeneficiaryBank,
                instruction.BeneficiaryAccount,
                instruction.Amount.ToString("N2"),
                instruction.Currency,
                instruction.ValueDate.ToString("yyyy-MM-dd"),
                instruction.InstructionType,
                instruction.ExecutionPath,
                instruction.ExecutionFlag,
                execution.SlaDeadline?.ToString("yyyy-MM-dd HH:mm:ss") ?? "N/A",
                execution.SlaMinutes);
        }

        private async Task PublishLocalPostingRequiredEventAsync(
            PostingInstructionEntity instruction,
            List<DispatchTarget> targets,
            CancellationToken ct)
        {
            var evt = new LocalPostingRequiredEvent
            {
                InstructionId = instruction.InstructionId,
                CertificateId = instruction.CertificateId,
                GlobalOperationId = instruction.GlobalOperationId,
                Instruction = instruction,
                DispatchTargets = targets
            };

            await _messageBus.PublishAsync("pcel.local.posting.required", evt);
        }

        private async Task PublishLocalPostingConfirmedEventAsync(
            LocalPostingExecutionEntity execution,
            CancellationToken ct)
        {
            var evt = new LocalPostingConfirmedEvent
            {
                ExecutionId = execution.ExecutionId,
                InstructionId = execution.InstructionId,
                CertificateId = execution.CertificateId,
                GlobalOperationId = execution.GlobalOperationId,
                BankReference = execution.BankReference,
                JournalId = execution.JournalId,
                PostingConfirmationHash = execution.PostingConfirmationHash,
                PostedAt = execution.PostedAt ?? DateTime.UtcNow,
                PostedBy = execution.PostedBy ?? "SYSTEM"
            };

            await _messageBus.PublishAsync("pcel.local.posting.confirmed", evt);
        }

        private async Task PublishEscalationEventAsync(
            LocalPostingExecutionEntity execution,
            EscalationLevel level,
            TimeSpan overdueBy,
            CancellationToken ct)
        {
            var evt = new PostingEscalationEvent
            {
                ExecutionId = execution.ExecutionId,
                InstructionId = execution.InstructionId,
                CertificateId = execution.CertificateId,
                EscalationLevel = level,
                EscalationNote = execution.EscalationNote ?? "",
                SlaMinutes = execution.SlaMinutes,
                SlaDeadline = execution.SlaDeadline ?? DateTime.UtcNow,
                OverdueBy = overdueBy
            };

            await _messageBus.PublishAsync("pcel.posting.escalation", evt);
        }

        private EscalationLevel DetermineEscalationLevel(TimeSpan overdueBy, string currentLevel)
        {
            var current = Enum.Parse<EscalationLevel>(currentLevel);
            var overdueMinutes = overdueBy.TotalMinutes;

            if (overdueMinutes > 120 && current < EscalationLevel.TREASURY_SUPERVISOR)
                return EscalationLevel.TREASURY_SUPERVISOR;
            if (overdueMinutes > 90 && current < EscalationLevel.COMPLIANCE_SUPERVISOR)
                return EscalationLevel.COMPLIANCE_SUPERVISOR;
            if (overdueMinutes > 60 && current < EscalationLevel.SENTINEL_PRIORITY_QUEUE)
                return EscalationLevel.SENTINEL_PRIORITY_QUEUE;
            if (overdueMinutes > 30 && current < EscalationLevel.SENIOR_OPS)
                return EscalationLevel.SENIOR_OPS;

            return current;
        }

        private string GenerateEscalationNote(
            LocalPostingExecutionEntity execution,
            TimeSpan overdueBy,
            EscalationLevel level)
        {
            return $@"ESCALATION NOTICE - Level: {level}

Posting execution {execution.ExecutionId} has exceeded SLA deadline.
Certificate ID: {execution.CertificateId}
Instruction ID: {execution.InstructionId}
SLA Deadline: {execution.SlaDeadline:yyyy-MM-dd HH:mm:ss} UTC
Overdue By: {overdueBy.TotalMinutes:F0} minutes

IMMEDIATE ACTION REQUIRED:
- Review posting instruction
- Execute local bank posting
- Confirm completion via Sentinel

This escalation was automatically generated by the Post-Certificate Execution Layer (PCEL).";
        }

        private string ComputeConfirmationHash(LocalPostingExecutionEntity execution)
        {
            var data = $"{execution.ExecutionId}|{execution.InstructionId}|{execution.PostedAt:O}|{execution.PostedBy}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private string GetStateDescription(LocalPostingExecutionState state)
        {
            return state switch
            {
                LocalPostingExecutionState.PENDING => "Awaiting acknowledgement from Treasury Ops",
                LocalPostingExecutionState.ACKNOWLEDGED => "Acknowledged by Treasury Ops, awaiting posting",
                LocalPostingExecutionState.POSTED => "Posted to beneficiary account, customer visibility released",
                LocalPostingExecutionState.FAILED => "Posting failed, manual intervention required",
                LocalPostingExecutionState.ESCALATED => "SLA breached, escalated to supervisors",
                _ => "Unknown state"
            };
        }

        private string GenerateTraceId(string prefix)
        {
            return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        }

        private string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return string.Empty;

            return input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ")
                .Replace("\"", "'");
        }

        #endregion
    }
}
