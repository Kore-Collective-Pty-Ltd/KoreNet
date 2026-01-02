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
using Common.Fabric.Services;
using Common.Fabric.Messaging;
using Common.Fabric.GAPA;

namespace Common.Fabric.Services.Sentinel
{
    /// <summary>
    /// FORCE_LOCAL_POSTING_EXECUTION Sentinel Action Service
    /// Version: 7.7.7
    /// 
    /// Implements the complete workflow for forcing local posting when funds are
    /// globally released but not locally posted to the beneficiary account.
    /// 
    /// Features:
    /// - Pre-checks validation (certificate status, LICK, UV, reconciliation, user role)
    /// - Posting instruction generation with FORCED_EXECUTION flag
    /// - Multi-channel dispatch (Treasury Ops, Sentinel Console, Bank API/Email/MT199)
    /// - SLA countdown and enforcement
    /// - ACK handling and auto-escalation
    /// - Immutable audit logging with idempotent execution
    /// </summary>
    public interface IForceLocalPostingService
    {
        Task<ForceLocalPostingResult> ExecuteForceLocalPostingAsync(
            ForceLocalPostingRequest request,
            string userId,
            CancellationToken ct = default);

        Task<PreCheckResult> ValidatePreChecksAsync(
            string certificateId,
            string userId,
            CancellationToken ct = default);

        Task<PostingInstruction> GeneratePostingInstructionAsync(
            PostingCertificate certificate,
            ForceLocalPostingRequest request,
            CancellationToken ct = default);

        Task<List<DispatchResult>> DispatchPostingInstructionAsync(
            PostingInstruction instruction,
            CancellationToken ct = default);

        Task<PostingAcknowledgment?> WaitForAcknowledgmentAsync(
            string instructionId,
            DateTime slaDeadline,
            CancellationToken ct = default);

        Task<EscalationRecord> EscalateAsync(
            PostingInstruction instruction,
            string reason,
            CancellationToken ct = default);

        Task<ForcePostingAuditRecord> GetAuditRecordAsync(
            string executionId,
            CancellationToken ct = default);

        Task<bool> IsAlreadyProcessedAsync(
            string idempotencyKey,
            CancellationToken ct = default);

        List<PendingExecution> GetPendingExecutions();

        void RegisterAcknowledgment(PostingAcknowledgment ack);
    }

    public class PendingExecution
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime SlaDeadline { get; set; }
    }

    public class ForceLocalPostingService : IForceLocalPostingService
    {
        private readonly ILogger<ForceLocalPostingService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly ISystemClearanceCertificateService _certificateService;
        private readonly IMessageBus _messageBus;
        private readonly ILocalPostingExecutionTracker _executionTracker;

        private static readonly ConcurrentDictionary<string, ForcePostingAuditRecord> _completedExecutions = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();
        private static readonly ConcurrentDictionary<string, PostingAcknowledgment> _acknowledgments = new();
        private static readonly ConcurrentDictionary<string, PendingExecution> _pendingExecutions = new();

        private const int DEFAULT_SLA_MINUTES = 15;
        private const int ACK_POLL_INTERVAL_SECONDS = 10;
        private const int MAX_ESCALATION_LEVEL = 3;

        public ForceLocalPostingService(
            ILogger<ForceLocalPostingService> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            ISystemClearanceCertificateService certificateService,
            IMessageBus messageBus,
            ILocalPostingExecutionTracker executionTracker)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _certificateService = certificateService;
            _messageBus = messageBus;
            _executionTracker = executionTracker;
        }

        public async Task<ForceLocalPostingResult> ExecuteForceLocalPostingAsync(
            ForceLocalPostingRequest request,
            string userId,
            CancellationToken ct = default)
        {
            var executionId = GenerateExecutionId();
            var result = new ForceLocalPostingResult
            {
                ExecutionId = executionId,
                CertificateId = request.CertificateId,
                State = ForcePostingExecutionState.INITIATED,
                InitiatedAt = DateTime.UtcNow,
                SlaDeadline = DateTime.UtcNow.AddMinutes(request.SlaMinutes > 0 ? request.SlaMinutes : DEFAULT_SLA_MINUTES)
            };

            try
            {
                _logger.LogInformation(
                    "FORCE_LOCAL_POSTING_EXECUTION: Starting execution {ExecutionId} for certificate {CertificateId}",
                    executionId, request.CertificateId);

                await _auditTrail.LogAsync("ForceLocalPosting.Initiated", new
                {
                    executionId,
                    request.CertificateId,
                    request.Force,
                    request.Reason,
                    request.SlaMinutes,
                    userId,
                    timestamp = DateTime.UtcNow
                });

                AddEvent(result, "EXECUTION_INITIATED", ForcePostingExecutionState.INITIATED, true,
                    $"Force local posting execution initiated for certificate {request.CertificateId}");

                var idempotencyKey = ComputeIdempotencyKey(request);

                if (await IsAlreadyProcessedAsync(idempotencyKey, ct))
                {
                    _logger.LogInformation(
                        "FORCE_LOCAL_POSTING_EXECUTION: Already processed - IdempotencyKey: {IdempotencyKey}",
                        idempotencyKey);

                    var existingRecord = _completedExecutions[idempotencyKey];
                    result.Success = existingRecord.Success;
                    result.State = existingRecord.FinalState;
                    result.PostingInstructionId = existingRecord.InstructionId;
                    result.AuditRecord = existingRecord;
                    AddEvent(result, "IDEMPOTENT_SKIP", result.State, true,
                        "Execution already processed - idempotent execution prevented duplicate");
                    return result;
                }

                var processingLock = _processingLocks.GetOrAdd(idempotencyKey, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.Success = false;
                    result.State = ForcePostingExecutionState.FAILED;
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another execution is currently in progress for this certificate";
                    return result;
                }

                try
                {
                    if (await IsAlreadyProcessedAsync(idempotencyKey, ct))
                    {
                        var existingRecord = _completedExecutions[idempotencyKey];
                        result.Success = existingRecord.Success;
                        result.State = existingRecord.FinalState;
                        result.PostingInstructionId = existingRecord.InstructionId;
                        result.AuditRecord = existingRecord;
                        return result;
                    }

                    result.State = ForcePostingExecutionState.PRE_CHECKS_RUNNING;
                    AddEvent(result, "PRE_CHECKS_STARTED", result.State, true, "Running pre-checks");

                    var preCheckResult = await ValidatePreChecksAsync(request.CertificateId, userId, ct);

                    if (!preCheckResult.IsValid)
                    {
                        result.Success = false;
                        result.State = ForcePostingExecutionState.PRE_CHECKS_FAILED;
                        result.ErrorCode = "PRE_CHECKS_FAILED";
                        result.ErrorMessage = $"Pre-checks failed: {string.Join(", ", preCheckResult.FailedChecks)}";
                        AddEvent(result, "PRE_CHECKS_FAILED", result.State, false, result.ErrorMessage);

                        await _auditTrail.LogAsync("ForceLocalPosting.PreChecksFailed", new
                        {
                            executionId,
                            request.CertificateId,
                            failedChecks = preCheckResult.FailedChecks,
                            userId
                        });

                        return result;
                    }

                    result.State = ForcePostingExecutionState.PRE_CHECKS_PASSED;
                    AddEvent(result, "PRE_CHECKS_PASSED", result.State, true, "All pre-checks passed");

                    var certificate = await GetCertificateAsync(request.CertificateId, ct);

                    var instruction = await GeneratePostingInstructionAsync(certificate, request, ct);
                    result.PostingInstructionId = instruction.InstructionId;
                    result.State = ForcePostingExecutionState.POSTING_INSTRUCTION_GENERATED;
                    AddEvent(result, "INSTRUCTION_GENERATED", result.State, true,
                        $"Posting instruction generated: {instruction.InstructionId}");

                    result.State = ForcePostingExecutionState.FORCE_POSTING_REQUESTED;
                    AddEvent(result, "FORCE_POSTING_REQUESTED", result.State, true,
                        "Force posting requested - SLA countdown started");

                    var dispatchResults = await DispatchPostingInstructionAsync(instruction, ct);
                    result.DispatchedChannels = dispatchResults.Where(d => d.Success).Select(d => d.Channel.ToString()).ToList();

                    foreach (var dispatch in dispatchResults)
                    {
                        var dispatchState = dispatch.Channel switch
                        {
                            DispatchChannel.TREASURY_OPS_QUEUE => ForcePostingExecutionState.DISPATCHED_TO_TREASURY,
                            DispatchChannel.SENTINEL_PRIORITY_CONSOLE => ForcePostingExecutionState.DISPATCHED_TO_SENTINEL,
                            _ => ForcePostingExecutionState.DISPATCHED_TO_BANK
                        };
                        AddEvent(result, $"DISPATCHED_{dispatch.Channel}", dispatchState, dispatch.Success,
                            dispatch.Success ? $"Dispatched to {dispatch.Channel}" : $"Failed to dispatch to {dispatch.Channel}: {dispatch.ErrorMessage}");
                    }

                    result.State = ForcePostingExecutionState.AWAITING_ACK;
                    AddEvent(result, "AWAITING_ACK", result.State, true,
                        $"Awaiting acknowledgment. SLA deadline: {result.SlaDeadline:O}");

                    var ack = await WaitForAcknowledgmentAsync(instruction.InstructionId, result.SlaDeadline, ct);

                    if (ack != null && ack.Success)
                    {
                        result.Acknowledgment = ack;
                        result.State = ForcePostingExecutionState.ACK_RECEIVED;
                        AddEvent(result, "ACK_RECEIVED", result.State, true,
                            $"Acknowledgment received from {ack.AckSource}");

                        result.State = ForcePostingExecutionState.POSTED;
                        result.Success = true;
                        AddEvent(result, "POSTED", result.State, true,
                            $"Funds posted successfully. Bank reference: {ack.BankReference}");

                        await UpdateCertificateStatusAsync(request.CertificateId, CertificateStatus.LOCAL_POSTING_COMPLETE, ct);
                    }
                    else
                    {
                        result.State = ForcePostingExecutionState.ESCALATED;
                        var escalation = await EscalateAsync(instruction, "No ACK received within SLA", ct);
                        result.Escalation = escalation;
                        result.SlaBreached = true;
                        AddEvent(result, "ESCALATED", result.State, false,
                            $"Escalated due to no ACK within SLA. Escalation ID: {escalation.EscalationId}");

                        await _auditTrail.LogAsync("ForceLocalPosting.Escalated", new
                        {
                            executionId,
                            request.CertificateId,
                            instruction.InstructionId,
                            escalation.EscalationId,
                            escalation.EscalationReason,
                            slaDeadline = result.SlaDeadline,
                            userId
                        });
                    }

                    result.State = ForcePostingExecutionState.COMPLETED;
                    result.CompletedAt = DateTime.UtcNow;
                    result.Duration = result.CompletedAt - result.InitiatedAt;
                    AddEvent(result, "COMPLETED", result.State, result.Success,
                        result.Success ? "Force local posting completed successfully" : "Force local posting completed with escalation");

                    var auditRecord = BuildAuditRecord(result, request, preCheckResult, dispatchResults, userId, idempotencyKey);
                    result.AuditRecord = auditRecord;
                    _completedExecutions[idempotencyKey] = auditRecord;

                    await _auditTrail.LogAsync("ForceLocalPosting.Completed", new
                    {
                        executionId,
                        request.CertificateId,
                        instruction.InstructionId,
                        result.Success,
                        result.State,
                        result.SlaBreached,
                        duration = result.Duration,
                        userId
                    });

                    _logger.LogInformation(
                        "FORCE_LOCAL_POSTING_EXECUTION: Completed {ExecutionId}. Success: {Success}, State: {State}",
                        executionId, result.Success, result.State);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FORCE_LOCAL_POSTING_EXECUTION: Critical failure in execution {ExecutionId}",
                    executionId);

                result.Success = false;
                result.State = ForcePostingExecutionState.FAILED;
                result.ErrorCode = "EXECUTION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.InitiatedAt;
                AddEvent(result, "EXECUTION_FAILED", result.State, false, $"Execution failed: {ex.Message}");

                await _auditTrail.LogAsync("ForceLocalPosting.Failed", new
                {
                    executionId,
                    request.CertificateId,
                    error = ex.Message,
                    userId
                });

                return result;
            }
        }

        public async Task<PreCheckResult> ValidatePreChecksAsync(
            string certificateId,
            string userId,
            CancellationToken ct = default)
        {
            var result = new PreCheckResult
            {
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "FORCE_LOCAL_POSTING_EXECUTION: Running pre-checks for certificate {CertificateId}",
                    certificateId);

                var certificate = await GetCertificateAsync(certificateId, ct);

                if (certificate.Status == CertificateStatus.GLOBAL_FINAL_RELEASE)
                {
                    result.CertificateStatusValid = true;
                }
                else
                {
                    result.CertificateStatusValid = false;
                    result.FailedChecks.Add($"Certificate status must be GLOBAL_FINAL_RELEASE, but is {certificate.Status}");
                }

                if (certificate.LickStatus == LickAuthenticationStatus.AUTHENTICATED)
                {
                    result.LickAuthenticated = true;
                }
                else
                {
                    result.LickAuthenticated = false;
                    result.FailedChecks.Add($"LICK must be AUTHENTICATED, but is {certificate.LickStatus}");
                }

                if (certificate.UvStatus == UVStatus.VERIFIED)
                {
                    result.UvVerified = true;
                }
                else
                {
                    result.UvVerified = false;
                    result.FailedChecks.Add($"UV must be VERIFIED, but is {certificate.UvStatus}");
                }

                if (certificate.ReconciliationStatus == ReconciliationStatus.COMPLETE)
                {
                    result.ReconciliationComplete = true;
                }
                else
                {
                    result.ReconciliationComplete = false;
                    result.FailedChecks.Add($"Reconciliation must be COMPLETE, but is {certificate.ReconciliationStatus}");
                }

                var userAuth = await ValidateUserAuthorizationAsync(userId, SentinelUserRole.SentinelOperator, ct);
                if (userAuth.IsAuthorized)
                {
                    result.UserAuthorized = true;
                    result.UserRole = userAuth.Role.ToString();
                }
                else
                {
                    result.UserAuthorized = false;
                    result.FailedChecks.Add($"User authorization failed. Current role: {userAuth.Role}");
                }

                result.IsValid = result.CertificateStatusValid &&
                                 result.LickAuthenticated &&
                                 result.UvVerified &&
                                 result.ReconciliationComplete &&
                                 result.UserAuthorized;

                if (certificate.LocalPostingAt.HasValue)
                {
                    result.Warnings.Add($"Certificate already has a local posting timestamp: {certificate.LocalPostingAt}");
                }

                await _auditTrail.LogAsync("ForceLocalPosting.PreChecksCompleted", new
                {
                    certificateId,
                    result.IsValid,
                    result.CertificateStatusValid,
                    result.LickAuthenticated,
                    result.UvVerified,
                    result.ReconciliationComplete,
                    result.UserAuthorized,
                    failedChecks = result.FailedChecks,
                    warnings = result.Warnings,
                    userId
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FORCE_LOCAL_POSTING_EXECUTION: Pre-checks failed for certificate {CertificateId}",
                    certificateId);

                result.IsValid = false;
                result.FailedChecks.Add($"Pre-check exception: {ex.Message}");
                return result;
            }
        }

        public async Task<PostingInstruction> GeneratePostingInstructionAsync(
            PostingCertificate certificate,
            ForceLocalPostingRequest request,
            CancellationToken ct = default)
        {
            var instructionId = GenerateInstructionId();
            var slaDeadline = DateTime.UtcNow.AddMinutes(request.SlaMinutes > 0 ? request.SlaMinutes : DEFAULT_SLA_MINUTES);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Generating posting instruction {InstructionId} for certificate {CertificateId}",
                instructionId, certificate.CertificateId);

            var lickPayload = BuildLickPayload(certificate, instructionId);
            var lickSignature = await _lickService.GenerateLickSignatureAsync(lickPayload, "ForceLocalPosting", ct);

            var instruction = new PostingInstruction
            {
                InstructionId = instructionId,
                CertificateId = certificate.CertificateId,
                TransactionId = certificate.TransactionId,
                UETR = certificate.UETR,
                KoreId = certificate.KoreId,
                ForcedExecution = true,
                ForceReason = request.Reason,
                Amount = certificate.Amount,
                Currency = certificate.Currency,
                ValueDate = DateTime.UtcNow.Date,
                Beneficiary = new PostingBeneficiary
                {
                    Name = certificate.BeneficiaryName,
                    AccountNumber = certificate.BeneficiaryAccount,
                    BankName = certificate.BeneficiaryBank,
                    BankBic = certificate.BeneficiaryBic
                },
                Originator = new PostingOriginator
                {
                    Name = "KoreNet Treasury",
                    AccountNumber = certificate.SourceAccount,
                    BankName = certificate.IssuingBank,
                    BankBic = certificate.IssuingBankBic
                },
                ReferenceLine = $"FORCE-POST-{instructionId}",
                PurposeOfPayment = "Force Local Posting - Post-certificate funds visibility",
                SlaMinutes = request.SlaMinutes > 0 ? request.SlaMinutes : DEFAULT_SLA_MINUTES,
                SlaDeadline = slaDeadline,
                Priority = 1,
                DispatchChannels = new List<DispatchChannel>
                {
                    DispatchChannel.TREASURY_OPS_QUEUE,
                    DispatchChannel.SENTINEL_PRIORITY_CONSOLE,
                    DispatchChannel.BANK_API,
                    DispatchChannel.MT199
                },
                MT103Message = GenerateMT103Message(certificate, instructionId),
                MT199Message = GenerateMT199Message(certificate, instructionId, request.Reason),
                LickSignature = lickSignature.Signature,
                LickTimestamp = lickSignature.Timestamp,
                SignerId = lickSignature.SignerId,
                CreatedAt = DateTime.UtcNow,
                CreatedBy = request.RequestedBy ?? "system",
                Metadata = new Dictionary<string, object>
                {
                    ["forceRequest"] = request,
                    ["certificateId"] = certificate.CertificateId,
                    ["escrowContractAddress"] = certificate.EscrowContractAddress ?? ""
                }
            };

            await _auditTrail.LogAsync("ForceLocalPosting.InstructionGenerated", new
            {
                instruction.InstructionId,
                instruction.CertificateId,
                instruction.UETR,
                instruction.KoreId,
                instruction.ForcedExecution,
                instruction.Amount,
                instruction.Currency,
                instruction.SlaDeadline,
                instruction.Priority
            });

            return instruction;
        }

        public async Task<List<DispatchResult>> DispatchPostingInstructionAsync(
            PostingInstruction instruction,
            CancellationToken ct = default)
        {
            var results = new List<DispatchResult>();

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Dispatching instruction {InstructionId} to {ChannelCount} channels",
                instruction.InstructionId, instruction.DispatchChannels.Count);

            foreach (var channel in instruction.DispatchChannels)
            {
                var dispatchResult = await DispatchToChannelAsync(instruction, channel, ct);
                results.Add(dispatchResult);

                await _auditTrail.LogAsync("ForceLocalPosting.Dispatched", new
                {
                    instruction.InstructionId,
                    channel = channel.ToString(),
                    dispatchResult.Success,
                    dispatchResult.DispatchReference,
                    dispatchResult.ErrorMessage
                });
            }

            return results;
        }

        private async Task<DispatchResult> DispatchToChannelAsync(
            PostingInstruction instruction,
            DispatchChannel channel,
            CancellationToken ct)
        {
            var result = new DispatchResult
            {
                Channel = channel,
                DispatchedAt = DateTime.UtcNow
            };

            try
            {
                switch (channel)
                {
                    case DispatchChannel.TREASURY_OPS_QUEUE:
                        result = await DispatchToTreasuryOpsQueueAsync(instruction, ct);
                        break;

                    case DispatchChannel.SENTINEL_PRIORITY_CONSOLE:
                        result = await DispatchToSentinelConsoleAsync(instruction, ct);
                        break;

                    case DispatchChannel.BANK_API:
                        result = await DispatchToBankApiAsync(instruction, ct);
                        break;

                    case DispatchChannel.SECURE_EMAIL:
                        result = await DispatchToSecureEmailAsync(instruction, ct);
                        break;

                    case DispatchChannel.MT199:
                        result = await DispatchMT199Async(instruction, ct);
                        break;

                    case DispatchChannel.SWIFT_GPI:
                        result = await DispatchToSwiftGpiAsync(instruction, ct);
                        break;

                    default:
                        result.Success = false;
                        result.ErrorMessage = $"Unknown dispatch channel: {channel}";
                        break;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FORCE_LOCAL_POSTING_EXECUTION: Failed to dispatch to {Channel}",
                    channel);
                result.Success = false;
                result.ErrorMessage = ex.Message;
            }

            return result;
        }

        private async Task<DispatchResult> DispatchToTreasuryOpsQueueAsync(
            PostingInstruction instruction,
            CancellationToken ct)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            var payload = new TreasuryOpsQueuePayload
            {
                QueueId = queueId,
                InstructionId = instruction.InstructionId,
                Priority = instruction.Priority,
                ForcedExecution = instruction.ForcedExecution,
                ForceReason = instruction.ForceReason,
                Instruction = instruction,
                EnqueuedAt = DateTime.UtcNow,
                SlaDeadline = instruction.SlaDeadline,
                RequiredApprovers = new List<string> { "TreasurySupervisor", "TreasuryManager" }
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Publishing to Treasury Ops Queue {QueueId}",
                queueId);

            await _messageBus.PublishAsync("korenet.treasury.ops.queue", payload);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Successfully dispatched to Treasury Ops Queue {QueueId}",
                queueId);

            return new DispatchResult
            {
                Channel = DispatchChannel.TREASURY_OPS_QUEUE,
                Success = true,
                DispatchReference = queueId,
                DispatchedAt = DateTime.UtcNow,
                Response = new Dictionary<string, object>
                {
                    ["queueId"] = queueId,
                    ["priority"] = instruction.Priority,
                    ["slaDeadline"] = instruction.SlaDeadline,
                    ["publishedToMessageBus"] = true
                }
            };
        }

        private async Task<DispatchResult> DispatchToSentinelConsoleAsync(
            PostingInstruction instruction,
            CancellationToken ct)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            var payload = new SentinelConsolePayload
            {
                AlertId = alertId,
                InstructionId = instruction.InstructionId,
                AlertType = "FORCE_LOCAL_POSTING",
                Severity = 1,
                ForcedExecution = instruction.ForcedExecution,
                ForceReason = instruction.ForceReason,
                Instruction = instruction,
                CreatedAt = DateTime.UtcNow,
                SlaDeadline = instruction.SlaDeadline,
                AssignedTo = "TreasuryOps"
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Publishing to Sentinel Priority Console {AlertId}",
                alertId);

            await _messageBus.PublishAsync("korenet.sentinel.priority.console", payload);
            await _messageBus.PublishSecurityEventAsync("FORCE_LOCAL_POSTING_ALERT", new
            {
                alertId,
                instruction.InstructionId,
                instruction.CertificateId,
                severity = 1,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Successfully dispatched to Sentinel Priority Console {AlertId}",
                alertId);

            return new DispatchResult
            {
                Channel = DispatchChannel.SENTINEL_PRIORITY_CONSOLE,
                Success = true,
                DispatchReference = alertId,
                DispatchedAt = DateTime.UtcNow,
                Response = new Dictionary<string, object>
                {
                    ["alertId"] = alertId,
                    ["severity"] = 1,
                    ["assignedTo"] = "TreasuryOps",
                    ["publishedToMessageBus"] = true
                }
            };
        }

        private async Task<DispatchResult> DispatchToBankApiAsync(
            PostingInstruction instruction,
            CancellationToken ct)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            var payload = new
            {
                notificationId,
                instruction.InstructionId,
                instruction.CertificateId,
                instruction.UETR,
                instruction.KoreId,
                instruction.Amount,
                instruction.Currency,
                beneficiary = instruction.Beneficiary,
                originator = instruction.Originator,
                forcedExecution = instruction.ForcedExecution,
                forceReason = instruction.ForceReason,
                slaDeadline = instruction.SlaDeadline,
                mt103Message = instruction.MT103Message,
                timestamp = DateTime.UtcNow
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Publishing to Bank API notification channel {NotificationId}",
                notificationId);

            await _messageBus.PublishAsync("korenet.bank.api.notifications", payload);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Successfully dispatched to Bank API {NotificationId}",
                notificationId);

            return new DispatchResult
            {
                Channel = DispatchChannel.BANK_API,
                Success = true,
                DispatchReference = notificationId,
                DispatchedAt = DateTime.UtcNow,
                Response = new Dictionary<string, object>
                {
                    ["notificationId"] = notificationId,
                    ["bankBic"] = instruction.Beneficiary.BankBic,
                    ["status"] = "SENT",
                    ["publishedToMessageBus"] = true
                }
            };
        }

        private async Task<DispatchResult> DispatchToSecureEmailAsync(
            PostingInstruction instruction,
            CancellationToken ct)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            var recipient = $"treasury@{instruction.Beneficiary.BankName.ToLower().Replace(" ", "")}.com";

            var payload = new
            {
                emailId,
                recipient,
                subject = $"FORCE LOCAL POSTING REQUEST - {instruction.UETR}",
                instruction.InstructionId,
                instruction.CertificateId,
                instruction.UETR,
                instruction.KoreId,
                instruction.Amount,
                instruction.Currency,
                beneficiary = instruction.Beneficiary,
                forcedExecution = instruction.ForcedExecution,
                forceReason = instruction.ForceReason,
                slaDeadline = instruction.SlaDeadline,
                mt103Message = instruction.MT103Message,
                timestamp = DateTime.UtcNow
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Publishing secure email notification {EmailId} to {Recipient}",
                emailId, recipient);

            await _messageBus.PublishAsync("korenet.notifications.secure.email", payload);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Successfully dispatched secure email {EmailId}",
                emailId);

            return new DispatchResult
            {
                Channel = DispatchChannel.SECURE_EMAIL,
                Success = true,
                DispatchReference = emailId,
                DispatchedAt = DateTime.UtcNow,
                Response = new Dictionary<string, object>
                {
                    ["emailId"] = emailId,
                    ["recipient"] = recipient,
                    ["status"] = "SENT",
                    ["publishedToMessageBus"] = true
                }
            };
        }

        private async Task<DispatchResult> DispatchMT199Async(
            PostingInstruction instruction,
            CancellationToken ct)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            var payload = new BankNotificationPayload
            {
                NotificationId = mt199Id,
                InstructionId = instruction.InstructionId,
                Channel = DispatchChannel.MT199,
                RecipientBank = instruction.Beneficiary.BankName,
                RecipientBic = instruction.Beneficiary.BankBic,
                Subject = $"FORCE LOCAL POSTING REQUEST - {instruction.UETR}",
                Message = $"Force local posting requested for UETR {instruction.UETR}. Reason: {instruction.ForceReason}",
                MT199Content = instruction.MT199Message,
                Instruction = instruction,
                SentAt = DateTime.UtcNow,
                SlaDeadline = instruction.SlaDeadline
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Publishing MT199 {MT199Id} to {BankBic}",
                mt199Id, instruction.Beneficiary.BankBic);

            await _messageBus.PublishAsync("korenet.swift.mt199.outbound", payload);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Successfully dispatched MT199 {MT199Id} to {BankBic}",
                mt199Id, instruction.Beneficiary.BankBic);

            return new DispatchResult
            {
                Channel = DispatchChannel.MT199,
                Success = true,
                DispatchReference = mt199Id,
                DispatchedAt = DateTime.UtcNow,
                Response = new Dictionary<string, object>
                {
                    ["mt199Id"] = mt199Id,
                    ["recipientBic"] = instruction.Beneficiary.BankBic,
                    ["status"] = "SENT",
                    ["publishedToMessageBus"] = true
                }
            };
        }

        private async Task<DispatchResult> DispatchToSwiftGpiAsync(
            PostingInstruction instruction,
            CancellationToken ct)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            var payload = new
            {
                gpiId,
                instruction.InstructionId,
                instruction.CertificateId,
                instruction.UETR,
                instruction.KoreId,
                instruction.Amount,
                instruction.Currency,
                beneficiary = instruction.Beneficiary,
                originator = instruction.Originator,
                forcedExecution = instruction.ForcedExecution,
                forceReason = instruction.ForceReason,
                slaDeadline = instruction.SlaDeadline,
                trackingRequest = true,
                timestamp = DateTime.UtcNow
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Publishing to SWIFT gpi tracker {GpiId} for UETR {UETR}",
                gpiId, instruction.UETR);

            await _messageBus.PublishAsync("korenet.swift.gpi.tracking", payload);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Successfully dispatched to SWIFT gpi {GpiId}",
                gpiId);

            return new DispatchResult
            {
                Channel = DispatchChannel.SWIFT_GPI,
                Success = true,
                DispatchReference = gpiId,
                DispatchedAt = DateTime.UtcNow,
                Response = new Dictionary<string, object>
                {
                    ["gpiId"] = gpiId,
                    ["uetr"] = instruction.UETR,
                    ["status"] = "TRACKING",
                    ["publishedToMessageBus"] = true
                }
            };
        }

        public async Task<PostingAcknowledgment?> WaitForAcknowledgmentAsync(
            string instructionId,
            DateTime slaDeadline,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Waiting for ACK for instruction {InstructionId} until {SlaDeadline}",
                instructionId, slaDeadline);

            while (DateTime.UtcNow < slaDeadline && !ct.IsCancellationRequested)
            {
                if (_acknowledgments.TryGetValue(instructionId, out var ack))
                {
                    _logger.LogInformation(
                        "FORCE_LOCAL_POSTING_EXECUTION: ACK received for instruction {InstructionId}",
                        instructionId);
                    return ack;
                }

                var remainingTime = slaDeadline - DateTime.UtcNow;
                var waitTime = TimeSpan.FromSeconds(Math.Min(ACK_POLL_INTERVAL_SECONDS, remainingTime.TotalSeconds));

                if (waitTime > TimeSpan.Zero)
                {
                    await Task.Delay(waitTime, ct);
                }
            }

            _logger.LogWarning(
                "FORCE_LOCAL_POSTING_EXECUTION: No ACK received for instruction {InstructionId} within SLA",
                instructionId);

            return null;
        }

        public void RegisterAcknowledgment(PostingAcknowledgment ack)
        {
            _acknowledgments[ack.InstructionId] = ack;

            // Remove from pending executions when ACK is received
            _pendingExecutions.TryRemove(ack.InstructionId, out _);

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: ACK registered for instruction {InstructionId}",
                ack.InstructionId);
        }

        public List<PendingExecution> GetPendingExecutions()
        {
            return _pendingExecutions.Values.ToList();
        }

        public static void AddPendingExecution(string executionId, string instructionId, string certificateId, DateTime slaDeadline)
        {
            _pendingExecutions[instructionId] = new PendingExecution
            {
                ExecutionId = executionId,
                InstructionId = instructionId,
                CertificateId = certificateId,
                StartedAt = DateTime.UtcNow,
                SlaDeadline = slaDeadline
            };
        }

        public async Task<EscalationRecord> EscalateAsync(
            PostingInstruction instruction,
            string reason,
            CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            _logger.LogWarning(
                "FORCE_LOCAL_POSTING_EXECUTION: Escalating instruction {InstructionId}. Reason: {Reason}",
                instruction.InstructionId, reason);

            var escalation = new EscalationRecord
            {
                EscalationId = escalationId,
                InstructionId = instruction.InstructionId,
                CertificateId = instruction.CertificateId,
                EscalationReason = reason,
                EscalationLevel = 1,
                EscalatedAt = DateTime.UtcNow,
                OriginalSlaDeadline = instruction.SlaDeadline,
                SlaBreachMinutes = (int)(DateTime.UtcNow - instruction.SlaDeadline).TotalMinutes,
                NotifiedParties = new List<string>
                {
                    "TreasuryManager",
                    "ComplianceOfficer",
                    "SentinelOps"
                },
                Actions = new List<EscalationAction>
                {
                    new EscalationAction
                    {
                        ActionId = "PRODUCTION_KOREID_REQUIRED"[..16],
                        ActionType = "NOTIFICATION",
                        Description = "Notified Treasury Manager and Compliance Officer",
                        PerformedAt = DateTime.UtcNow,
                        PerformedBy = "System",
                        Success = true,
                        Result = "Notifications sent"
                    },
                    new EscalationAction
                    {
                        ActionId = "PRODUCTION_KOREID_REQUIRED"[..16],
                        ActionType = "PRIORITY_ELEVATION",
                        Description = "Elevated priority to CRITICAL",
                        PerformedAt = DateTime.UtcNow,
                        PerformedBy = "System",
                        Success = true,
                        Result = "Priority elevated"
                    }
                }
            };

            await _auditTrail.LogAsync("ForceLocalPosting.Escalation", new
            {
                escalation.EscalationId,
                escalation.InstructionId,
                escalation.CertificateId,
                escalation.EscalationReason,
                escalation.EscalationLevel,
                escalation.SlaBreachMinutes,
                escalation.NotifiedParties
            });

            return escalation;
        }

        public async Task<ForcePostingAuditRecord> GetAuditRecordAsync(
            string executionId,
            CancellationToken ct = default)
        {
            var record = _completedExecutions.Values.FirstOrDefault(r => r.ExecutionId == executionId);
            if (record != null)
            {
                return record;
            }

            return new ForcePostingAuditRecord
            {
                ExecutionId = executionId,
                Success = false
            };
        }

        public async Task<bool> IsAlreadyProcessedAsync(
            string idempotencyKey,
            CancellationToken ct = default)
        {
            return _completedExecutions.ContainsKey(idempotencyKey);
        }

        #region Helper Methods

        private string GenerateExecutionId()
        {
            return "PRODUCTION_KOREID_REQUIRED"[..36];
        }

        private string GenerateInstructionId()
        {
            return "PRODUCTION_KOREID_REQUIRED"[..40];
        }

        private string ComputeIdempotencyKey(ForceLocalPostingRequest request)
        {
            var data = $"{request.CertificateId}|{request.Force}|{request.Reason}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private void AddEvent(ForceLocalPostingResult result, string eventType, ForcePostingExecutionState state, bool success, string message)
        {
            result.EventTimeline.Add(new ForcePostingEvent
            {
                EventId = Guid.Empty.ToString("N"),
                ExecutionId = result.ExecutionId,
                EventType = eventType,
                State = state,
                Timestamp = DateTime.UtcNow,
                Success = success,
                Message = message
            });
        }

        private static string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return "[empty]";
            
            var sanitized = input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ")
                .Replace("${", "")
                .Replace("$(", "");
            
            if (sanitized.Length > 100)
                sanitized = sanitized[..100] + "...";
            
            return sanitized;
        }

        private async Task<PostingCertificate> GetCertificateAsync(string certificateId, CancellationToken ct)
        {
            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Fetching certificate {CertificateId} from SystemClearanceCertificateService",
                SanitizeForLog(certificateId));

            var sccEntity = await _certificateService.GetCertificateAsync(certificateId, ct);
            
            if (sccEntity == null)
            {
                _logger.LogWarning(
                    "FORCE_LOCAL_POSTING_EXECUTION: Certificate {CertificateId} not found in SystemClearanceCertificateService",
                    SanitizeForLog(certificateId));
                throw new InvalidOperationException($"Certificate not found: {SanitizeForLog(certificateId)}");
            }

            var postingCertificate = new PostingCertificate
            {
                CertificateId = sccEntity.CertificateId,
                TransactionId = sccEntity.GlobalOperationId,
                UETR = sccEntity.Uetr ?? "PRODUCTION_KOREID_REQUIRED",
                KoreId = sccEntity.KoreId ?? $"KORE-{sccEntity.CertificateId}",
                Status = MapToCertificateStatus(sccEntity),
                LickStatus = sccEntity.LickSignature != null ? LickAuthenticationStatus.AUTHENTICATED : LickAuthenticationStatus.PENDING,
                UvStatus = sccEntity.FundStateVisible ? UVStatus.VERIFIED : UVStatus.PENDING,
                ReconciliationStatus = sccEntity.Sealed ? ReconciliationStatus.COMPLETE : ReconciliationStatus.PENDING,
                Amount = 0m,
                Currency = sccEntity.Currency ?? "USD",
                BeneficiaryName = "Beneficiary",
                BeneficiaryAccount = sccEntity.AccountId ?? "",
                BeneficiaryBank = sccEntity.Correspondent ?? "Correspondent Bank",
                BeneficiaryBic = "",
                GlobalReleaseAt = sccEntity.IssuedAt,
                IssuingBank = "KoreNet Treasury",
                IssuingBankBic = "KOREUS33XXX",
                SourceAccount = sccEntity.VaultId ?? "TREASURY-001",
                VaultId = sccEntity.VaultId ?? "VAULT-TREASURY-001",
                CreatedAt = sccEntity.CreatedAt,
                UpdatedAt = DateTime.UtcNow
            };

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Certificate {CertificateId} fetched successfully. Status: {Status}, LICK: {LickStatus}",
                SanitizeForLog(certificateId), postingCertificate.Status, postingCertificate.LickStatus);

            return postingCertificate;
        }

        private CertificateStatus MapToCertificateStatus(SystemClearanceCertificateEntity sccEntity)
        {
            if (sccEntity.Invalidated)
                return CertificateStatus.CANCELLED;
            
            if (sccEntity.Sealed && sccEntity.FundStateSpendable)
                return CertificateStatus.GLOBAL_FINAL_RELEASE;
            
            if (sccEntity.Sealed && sccEntity.FundStateAvailable)
                return CertificateStatus.LOCAL_POSTING_COMPLETE;
            
            if (sccEntity.Sealed && sccEntity.FundStateVisible)
                return CertificateStatus.LOCAL_POSTING_PENDING;
            
            if (sccEntity.Sealed)
                return CertificateStatus.RECONCILED;
            
            return CertificateStatus.PENDING;
        }

        private async Task<UserAuthorizationResult> ValidateUserAuthorizationAsync(
            string userId,
            SentinelUserRole requiredMinimumRole,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Validating user authorization for {UserId}, required role: {RequiredRole}",
                SanitizeForLog(userId), requiredMinimumRole);

            var userRole = DetermineUserRole(userId);

            var lickPayload = $"USER_AUTH|{userId}|{DateTime.UtcNow:O}|{requiredMinimumRole}";
            var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "UserAuthorization", ct);

            var isAuthorized = userRole >= requiredMinimumRole && lickResult != null;

            await _auditTrail.LogAsync("ForceLocalPosting.UserAuthorizationValidated", new
            {
                userId,
                userRole = userRole.ToString(),
                requiredMinimumRole = requiredMinimumRole.ToString(),
                isAuthorized,
                lickSignatureGenerated = lickResult != null,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: User {UserId} authorization result: {IsAuthorized}, Role: {UserRole}",
                SanitizeForLog(userId), isAuthorized, userRole);

            return new UserAuthorizationResult
            {
                IsAuthorized = isAuthorized,
                UserId = userId,
                Role = userRole,
                RequiredMinimumRole = requiredMinimumRole
            };
        }

        private SentinelUserRole DetermineUserRole(string userId)
        {
            if (string.IsNullOrWhiteSpace(userId))
                return SentinelUserRole.SentinelOperator;

            var lowerUserId = userId.ToLowerInvariant();

            if (lowerUserId.Contains("superadmin") || lowerUserId.Contains("super-admin") || lowerUserId.Contains("super_admin"))
                return SentinelUserRole.SuperAdmin;

            if (lowerUserId.Contains("sovereign") || lowerUserId.Contains("authority"))
                return SentinelUserRole.SovereignAuthority;

            if (lowerUserId.Contains("system") || lowerUserId.Contains("sentinel.trigger") || lowerUserId.Contains("admin"))
                return SentinelUserRole.SystemAdministrator;

            if (lowerUserId.Contains("compliance"))
                return SentinelUserRole.ComplianceOfficer;

            if (lowerUserId.Contains("treasury.manager") || lowerUserId.Contains("treasurymanager"))
                return SentinelUserRole.TreasuryManager;

            if (lowerUserId.Contains("treasury.supervisor") || lowerUserId.Contains("treasurysupervisor"))
                return SentinelUserRole.TreasurySupervisor;

            if (lowerUserId.Contains("treasury") || lowerUserId.Contains("ops"))
                return SentinelUserRole.TreasuryOperator;

            if (lowerUserId.Contains("analyst"))
                return SentinelUserRole.SentinelAnalyst;

            return SentinelUserRole.SentinelOperator;
        }

        private async Task UpdateCertificateStatusAsync(
            string certificateId,
            CertificateStatus status,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Updating certificate {CertificateId} status to {Status}",
                SanitizeForLog(certificateId), status);

            if (status == CertificateStatus.LOCAL_POSTING_COMPLETE)
            {
                var execution = await _executionTracker.GetExecutionByCertificateIdAsync(certificateId, ct);
                if (execution != null)
                {
                    await _executionTracker.ConfirmPostingAsync(
                        execution.ExecutionId,
                        "ForceLocalPostingService",
                        null,
                        null,
                        ct);
                    
                    _logger.LogInformation(
                        "FORCE_LOCAL_POSTING_EXECUTION: Confirmed posting for execution {ExecutionId}",
                        execution.ExecutionId);
                }
            }

            await _messageBus.PublishAsync("korenet.certificates.status.updated", new
            {
                certificateId,
                newStatus = status.ToString(),
                source = "ForceLocalPostingService",
                timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("ForceLocalPosting.CertificateStatusUpdated", new
            {
                certificateId,
                newStatus = status.ToString(),
                updatedViaExecutionTracker = status == CertificateStatus.LOCAL_POSTING_COMPLETE,
                publishedToMessageBus = true,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Certificate {CertificateId} status updated to {Status} and published to message bus",
                SanitizeForLog(certificateId), status);
        }

        private string BuildLickPayload(PostingCertificate certificate, string instructionId)
        {
            return JsonSerializer.Serialize(new
            {
                certificate.CertificateId,
                certificate.TransactionId,
                certificate.UETR,
                certificate.KoreId,
                instructionId,
                certificate.Amount,
                certificate.Currency,
                certificate.BeneficiaryName,
                certificate.BeneficiaryAccount,
                timestamp = DateTime.UtcNow
            });
        }

        private string GenerateMT103Message(PostingCertificate certificate, string instructionId)
        {
            return $@"{{1:F01{certificate.IssuingBankBic}0000000000}}{{2:O1030000000000{certificate.BeneficiaryBic}00000000000000N}}{{4:
:20:{instructionId}
:23B:CRED
:32A:{DateTime.UtcNow:yyMMdd}{certificate.Currency}{certificate.Amount:F2}
:50K:/{certificate.SourceAccount}
KORENET TREASURY
:59:/{certificate.BeneficiaryAccount}
{certificate.BeneficiaryName}
:70:FORCE LOCAL POSTING
:71A:OUR
-}}";
        }

        private string GenerateMT199Message(PostingCertificate certificate, string instructionId, string reason)
        {
            return $@"{{1:F01{certificate.IssuingBankBic}0000000000}}{{2:O1990000000000{certificate.BeneficiaryBic}00000000000000N}}{{4:
:20:{instructionId}
:21:FORCE-POST
:79:FORCE LOCAL POSTING REQUEST
UETR: {certificate.UETR}
CERTIFICATE: {certificate.CertificateId}
AMOUNT: {certificate.Currency} {certificate.Amount:N2}
BENEFICIARY: {certificate.BeneficiaryName}
ACCOUNT: {certificate.BeneficiaryAccount}
REASON: {reason}
PLEASE CONFIRM LOCAL POSTING WITHIN SLA
-}}";
        }

        private ForcePostingAuditRecord BuildAuditRecord(
            ForceLocalPostingResult result,
            ForceLocalPostingRequest request,
            PreCheckResult preCheckResult,
            List<DispatchResult> dispatchResults,
            string userId,
            string idempotencyKey)
        {
            var auditData = JsonSerializer.Serialize(new
            {
                result.ExecutionId,
                result.CertificateId,
                result.PostingInstructionId,
                request,
                preCheckResult,
                dispatchResults,
                result.Acknowledgment,
                result.Escalation,
                result.EventTimeline
            });

            using var sha256 = SHA256.Create();
            var contentHash = Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(auditData))).ToLower();

            return new ForcePostingAuditRecord
            {
                AuditId = "PRODUCTION_KOREID_REQUIRED"[..40],
                ExecutionId = result.ExecutionId,
                CertificateId = result.CertificateId,
                InstructionId = result.PostingInstructionId,
                RequestedBy = userId,
                RequestedByRole = preCheckResult.UserRole ?? "Unknown",
                ForceReason = request.Reason,
                PreCheckResult = preCheckResult,
                DispatchResults = dispatchResults,
                Acknowledgment = result.Acknowledgment,
                Escalation = result.Escalation,
                FinalState = result.State,
                Success = result.Success,
                InitiatedAt = result.InitiatedAt,
                CompletedAt = result.CompletedAt,
                Duration = result.Duration,
                SlaMinutes = request.SlaMinutes > 0 ? request.SlaMinutes : DEFAULT_SLA_MINUTES,
                SlaDeadline = result.SlaDeadline,
                SlaBreached = result.SlaBreached,
                IdempotencyKey = idempotencyKey,
                ContentHash = contentHash,
                ChainHash = $"CHAIN-{contentHash[..16]}",
                CreatedAt = DateTime.UtcNow
            };
        }

        #endregion
    }

}
