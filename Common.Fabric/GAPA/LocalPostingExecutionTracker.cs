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

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// Local Posting Execution Tracker Interface
    /// Tracks the execution state of posting instructions with SLA monitoring and escalation.
    /// Version: 777777.7.7
    /// </summary>
    public interface ILocalPostingExecutionTracker
    {
        Task<LocalPostingExecutionEntity> CreateExecutionAsync(
            PostingInstructionEntity instruction,
            int slaMinutes = 30,
            CancellationToken ct = default);

        Task<LocalPostingExecutionEntity?> GetExecutionAsync(
            string executionId,
            CancellationToken ct = default);

        Task<LocalPostingExecutionEntity?> GetExecutionByInstructionIdAsync(
            string instructionId,
            CancellationToken ct = default);

        Task<LocalPostingExecutionEntity?> GetExecutionByCertificateIdAsync(
            string certificateId,
            CancellationToken ct = default);

        Task<List<LocalPostingExecutionEntity>> GetPendingExecutionsAsync(
            CancellationToken ct = default);

        Task<List<LocalPostingExecutionEntity>> GetOverdueExecutionsAsync(
            CancellationToken ct = default);

        Task<bool> UpdateExecutionStateAsync(
            string executionId,
            LocalPostingExecutionState newState,
            string? updatedBy = null,
            CancellationToken ct = default);

        Task<bool> AcknowledgeExecutionAsync(
            string executionId,
            string acknowledgedBy,
            CancellationToken ct = default);

        Task<bool> ConfirmPostingAsync(
            string executionId,
            string postedBy,
            string? bankReference = null,
            string? journalId = null,
            CancellationToken ct = default);

        Task<bool> MarkFailedAsync(
            string executionId,
            string failureReason,
            bool retry = false,
            CancellationToken ct = default);

        Task<bool> EscalateExecutionAsync(
            string executionId,
            EscalationLevel level,
            string escalationNote,
            CancellationToken ct = default);

        Task<bool> ReleaseCustomerVisibilityAsync(
            string executionId,
            CancellationToken ct = default);

        Task<ExecutionMetrics> GetExecutionMetricsAsync(
            DateTime? fromDate = null,
            DateTime? toDate = null,
            CancellationToken ct = default);

        Task RunSlaMonitoringCycleAsync(CancellationToken ct = default);
    }

    /// <summary>
    /// Execution metrics for monitoring and reporting.
    /// </summary>
    public class ExecutionMetrics
    {
        public int TotalExecutions { get; set; }
        public int PendingExecutions { get; set; }
        public int AcknowledgedExecutions { get; set; }
        public int PostedExecutions { get; set; }
        public int FailedExecutions { get; set; }
        public int EscalatedExecutions { get; set; }
        public double AverageTimeToAcknowledgeMinutes { get; set; }
        public double AverageTimeToPostMinutes { get; set; }
        public double SlaComplianceRate { get; set; }
        public int CustomerVisibilityReleasedCount { get; set; }
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Local Posting Execution Tracker Implementation
    /// Tracks execution state, monitors SLA compliance, and triggers escalations.
    /// </summary>
    public class LocalPostingExecutionTracker : ILocalPostingExecutionTracker
    {
        private readonly ILogger<LocalPostingExecutionTracker> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;

        private static readonly ConcurrentDictionary<string, LocalPostingExecutionEntity> _executions = new();
        private static readonly ConcurrentDictionary<string, string> _instructionToExecutionIndex = new();
        private static readonly ConcurrentDictionary<string, string> _certificateToExecutionIndex = new();

        public LocalPostingExecutionTracker(
            ILogger<LocalPostingExecutionTracker> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
        }

        public async Task<LocalPostingExecutionEntity> CreateExecutionAsync(
            PostingInstructionEntity instruction,
            int slaMinutes = 30,
            CancellationToken ct = default)
        {
            var executionId = GenerateExecutionId(instruction);
            var now = DateTime.UtcNow;

            var execution = new LocalPostingExecutionEntity
            {
                Id = Guid.Empty,
                ExecutionId = executionId,
                InstructionId = instruction.InstructionId,
                CertificateId = instruction.CertificateId,
                GlobalOperationId = instruction.GlobalOperationId,
                State = LocalPostingExecutionState.PENDING.ToString(),
                SlaMinutes = slaMinutes,
                SlaDeadline = now.AddMinutes(slaMinutes),
                EscalationLevel = EscalationLevel.NONE.ToString(),
                CustomerVisibilityReleased = false,
                LedgerFlagsUpdated = false,
                TraceId = GenerateTraceId("LPE"),
                CreatedAt = now,
                Metadata = JsonSerializer.Serialize(new
                {
                    instruction.Amount,
                    instruction.Currency,
                    instruction.BeneficiaryBank,
                    instruction.BeneficiaryAccount,
                    instruction.InstructionType,
                    instruction.ExecutionPath,
                    instruction.ExecutionFlag
                })
            };

            _executions[executionId] = execution;
            _instructionToExecutionIndex[instruction.InstructionId] = executionId;
            _certificateToExecutionIndex[instruction.CertificateId] = executionId;

            await _auditTrail.LogAsync("PCEL.ExecutionCreated", new
            {
                execution.ExecutionId,
                execution.InstructionId,
                execution.CertificateId,
                execution.GlobalOperationId,
                execution.State,
                execution.SlaMinutes,
                execution.SlaDeadline,
                execution.TraceId
            });

            _logger.LogInformation(
                "PCEL: Created execution tracker {ExecutionId} for instruction {InstructionId}, SLA deadline: {SlaDeadline}",
                SanitizeForLog(executionId),
                SanitizeForLog(instruction.InstructionId),
                execution.SlaDeadline);

            return execution;
        }

        public Task<LocalPostingExecutionEntity?> GetExecutionAsync(
            string executionId,
            CancellationToken ct = default)
        {
            _executions.TryGetValue(executionId, out var execution);
            return Task.FromResult(execution); // Production: sync result wrapped
        }

        public Task<LocalPostingExecutionEntity?> GetExecutionByInstructionIdAsync(
            string instructionId,
            CancellationToken ct = default)
        {
            if (_instructionToExecutionIndex.TryGetValue(instructionId, out var executionId))
            {
                _executions.TryGetValue(executionId, out var execution);
                return Task.FromResult(execution); // Production: sync result wrapped
            }
            return Task.FromResult<LocalPostingExecutionEntity?>(null);
        }

        public Task<LocalPostingExecutionEntity?> GetExecutionByCertificateIdAsync(
            string certificateId,
            CancellationToken ct = default)
        {
            if (_certificateToExecutionIndex.TryGetValue(certificateId, out var executionId))
            {
                _executions.TryGetValue(executionId, out var execution);
                return Task.FromResult(execution); // Production: sync result wrapped
            }
            return Task.FromResult<LocalPostingExecutionEntity?>(null);
        }

        public Task<List<LocalPostingExecutionEntity>> GetPendingExecutionsAsync(
            CancellationToken ct = default)
        {
            var pending = _executions.Values
                .Where(e => e.State == LocalPostingExecutionState.PENDING.ToString() ||
                           e.State == LocalPostingExecutionState.ACKNOWLEDGED.ToString())
                .OrderBy(e => e.SlaDeadline)
                .ToList();

            return Task.FromResult(pending); // Production: sync result wrapped
        }

        public Task<List<LocalPostingExecutionEntity>> GetOverdueExecutionsAsync(
            CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            var overdue = _executions.Values
                .Where(e => (e.State == LocalPostingExecutionState.PENDING.ToString() ||
                            e.State == LocalPostingExecutionState.ACKNOWLEDGED.ToString()) &&
                           e.SlaDeadline.HasValue &&
                           now > e.SlaDeadline.Value)
                .OrderBy(e => e.SlaDeadline)
                .ToList();

            return Task.FromResult(overdue); // Production: sync result wrapped
        }

        public async Task<bool> UpdateExecutionStateAsync(
            string executionId,
            LocalPostingExecutionState newState,
            string? updatedBy = null,
            CancellationToken ct = default)
        {
            if (!_executions.TryGetValue(executionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for state update: {ExecutionId}",
                    SanitizeForLog(executionId));
                return false;
            }

            var oldState = execution.State;
            execution.State = newState.ToString();
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.ExecutionStateChanged", new
            {
                executionId,
                oldState,
                newState = newState.ToString(),
                updatedBy,
                execution.UpdatedAt
            });

            _logger.LogInformation(
                "PCEL: Execution {ExecutionId} state changed from {OldState} to {NewState}",
                SanitizeForLog(executionId), oldState, newState);

            return true;
        }

        public async Task<bool> AcknowledgeExecutionAsync(
            string executionId,
            string acknowledgedBy,
            CancellationToken ct = default)
        {
            if (!_executions.TryGetValue(executionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for acknowledgement: {ExecutionId}",
                    SanitizeForLog(executionId));
                return false;
            }

            execution.State = LocalPostingExecutionState.ACKNOWLEDGED.ToString();
            execution.AcknowledgedAt = DateTime.UtcNow;
            execution.AcknowledgedBy = acknowledgedBy;
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.ExecutionAcknowledged", new
            {
                executionId,
                execution.InstructionId,
                execution.CertificateId,
                acknowledgedBy,
                execution.AcknowledgedAt,
                TimeToAcknowledgeMinutes = (execution.AcknowledgedAt.Value - execution.CreatedAt).TotalMinutes
            });

            _logger.LogInformation(
                "PCEL: Execution {ExecutionId} acknowledged by {AcknowledgedBy}",
                SanitizeForLog(executionId), SanitizeForLog(acknowledgedBy));

            return true;
        }

        public async Task<bool> ConfirmPostingAsync(
            string executionId,
            string postedBy,
            string? bankReference = null,
            string? journalId = null,
            CancellationToken ct = default)
        {
            if (!_executions.TryGetValue(executionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for posting confirmation: {ExecutionId}",
                    SanitizeForLog(executionId));
                return false;
            }

            execution.State = LocalPostingExecutionState.POSTED.ToString();
            execution.PostedAt = DateTime.UtcNow;
            execution.PostedBy = postedBy;
            execution.BankReference = bankReference;
            execution.JournalId = journalId;
            execution.PostingConfirmationHash = ComputeConfirmationHash(execution);
            execution.UpdatedAt = DateTime.UtcNow;

            // Release customer visibility
            await ReleaseCustomerVisibilityAsync(executionId, ct);

            await _auditTrail.LogAsync("PCEL.PostingConfirmed", new
            {
                executionId,
                execution.InstructionId,
                execution.CertificateId,
                postedBy,
                bankReference,
                journalId,
                execution.PostingConfirmationHash,
                execution.PostedAt,
                TimeToPostMinutes = (execution.PostedAt.Value - execution.CreatedAt).TotalMinutes,
                SlaCompliant = execution.SlaDeadline.HasValue && execution.PostedAt <= execution.SlaDeadline
            });

            // Publish confirmation event
            await PublishPostingConfirmedEventAsync(execution, ct);

            _logger.LogInformation(
                "PCEL: Execution {ExecutionId} posting confirmed by {PostedBy}, bank ref: {BankRef}",
                SanitizeForLog(executionId),
                SanitizeForLog(postedBy),
                SanitizeForLog(bankReference ?? "N/A"));

            return true;
        }

        public async Task<bool> MarkFailedAsync(
            string executionId,
            string failureReason,
            bool retry = false,
            CancellationToken ct = default)
        {
            if (!_executions.TryGetValue(executionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for failure marking: {ExecutionId}",
                    SanitizeForLog(executionId));
                return false;
            }

            if (retry && execution.RetryCount < execution.MaxRetries)
            {
                execution.RetryCount++;
                execution.State = LocalPostingExecutionState.PENDING.ToString();
                execution.UpdatedAt = DateTime.UtcNow;

                // Extend SLA deadline for retry
                execution.SlaDeadline = DateTime.UtcNow.AddMinutes(execution.SlaMinutes);

                await _auditTrail.LogAsync("PCEL.ExecutionRetry", new
                {
                    executionId,
                    execution.InstructionId,
                    failureReason,
                    execution.RetryCount,
                    execution.MaxRetries,
                    newSlaDeadline = execution.SlaDeadline
                });

                _logger.LogWarning(
                    "PCEL: Execution {ExecutionId} retry {RetryCount}/{MaxRetries} due to: {Reason}",
                    SanitizeForLog(executionId),
                    execution.RetryCount,
                    execution.MaxRetries,
                    SanitizeForLog(failureReason));

                return true;
            }

            execution.State = LocalPostingExecutionState.FAILED.ToString();
            execution.FailedAt = DateTime.UtcNow;
            execution.FailureReason = failureReason;
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.ExecutionFailed", new
            {
                executionId,
                execution.InstructionId,
                execution.CertificateId,
                failureReason,
                execution.FailedAt,
                execution.RetryCount
            });

            _logger.LogError(
                "PCEL: Execution {ExecutionId} failed: {Reason}",
                SanitizeForLog(executionId),
                SanitizeForLog(failureReason));

            return true;
        }

        public async Task<bool> EscalateExecutionAsync(
            string executionId,
            EscalationLevel level,
            string escalationNote,
            CancellationToken ct = default)
        {
            if (!_executions.TryGetValue(executionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for escalation: {ExecutionId}",
                    SanitizeForLog(executionId));
                return false;
            }

            var previousLevel = execution.EscalationLevel;
            execution.EscalationLevel = level.ToString();
            execution.EscalatedAt = DateTime.UtcNow;
            execution.EscalationNote = escalationNote;
            execution.State = LocalPostingExecutionState.ESCALATED.ToString();
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.ExecutionEscalated", new
            {
                executionId,
                execution.InstructionId,
                execution.CertificateId,
                previousLevel,
                newLevel = level.ToString(),
                escalationNote,
                execution.EscalatedAt
            });

            // Publish escalation event
            await PublishEscalationEventAsync(execution, level, ct);

            _logger.LogWarning(
                "PCEL: Execution {ExecutionId} escalated from {PreviousLevel} to {NewLevel}",
                SanitizeForLog(executionId), previousLevel, level);

            return true;
        }

        public async Task<bool> ReleaseCustomerVisibilityAsync(
            string executionId,
            CancellationToken ct = default)
        {
            if (!_executions.TryGetValue(executionId, out var execution))
            {
                _logger.LogWarning("PCEL: Execution not found for visibility release: {ExecutionId}",
                    SanitizeForLog(executionId));
                return false;
            }

            // Only release visibility if posting is confirmed
            if (execution.State != LocalPostingExecutionState.POSTED.ToString())
            {
                _logger.LogWarning(
                    "PCEL: Cannot release customer visibility for execution {ExecutionId} - state is {State}, not POSTED",
                    SanitizeForLog(executionId), execution.State);
                return false;
            }

            execution.CustomerVisibilityReleased = true;
            execution.CustomerVisibilityReleasedAt = DateTime.UtcNow;
            execution.LedgerFlagsUpdated = true;
            execution.LedgerFlagsUpdatedAt = DateTime.UtcNow;
            execution.UpdatedAt = DateTime.UtcNow;

            await _auditTrail.LogAsync("PCEL.CustomerVisibilityReleased", new
            {
                executionId,
                execution.InstructionId,
                execution.CertificateId,
                execution.CustomerVisibilityReleasedAt,
                execution.LedgerFlagsUpdatedAt
            });

            _logger.LogInformation(
                "PCEL: Customer visibility released for execution {ExecutionId}",
                SanitizeForLog(executionId));

            return true;
        }

        public Task<ExecutionMetrics> GetExecutionMetricsAsync(
            DateTime? fromDate = null,
            DateTime? toDate = null,
            CancellationToken ct = default)
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-30);
            var to = toDate ?? DateTime.UtcNow;

            var executions = _executions.Values
                .Where(e => e.CreatedAt >= from && e.CreatedAt <= to)
                .ToList();

            var posted = executions.Where(e => e.State == LocalPostingExecutionState.POSTED.ToString()).ToList();
            var slaCompliant = posted.Count(e => e.SlaDeadline.HasValue && e.PostedAt <= e.SlaDeadline);

            var metrics = new ExecutionMetrics
            {
                TotalExecutions = executions.Count,
                PendingExecutions = executions.Count(e => e.State == LocalPostingExecutionState.PENDING.ToString()),
                AcknowledgedExecutions = executions.Count(e => e.State == LocalPostingExecutionState.ACKNOWLEDGED.ToString()),
                PostedExecutions = posted.Count,
                FailedExecutions = executions.Count(e => e.State == LocalPostingExecutionState.FAILED.ToString()),
                EscalatedExecutions = executions.Count(e => e.State == LocalPostingExecutionState.ESCALATED.ToString()),
                AverageTimeToAcknowledgeMinutes = executions
                    .Where(e => e.AcknowledgedAt.HasValue)
                    .Select(e => (e.AcknowledgedAt!.Value - e.CreatedAt).TotalMinutes)
                    .DefaultIfEmpty(0)
                    .Average(),
                AverageTimeToPostMinutes = posted
                    .Where(e => e.PostedAt.HasValue)
                    .Select(e => (e.PostedAt!.Value - e.CreatedAt).TotalMinutes)
                    .DefaultIfEmpty(0)
                    .Average(),
                SlaComplianceRate = posted.Count > 0 ? (double)slaCompliant / posted.Count * 100 : 100,
                CustomerVisibilityReleasedCount = executions.Count(e => e.CustomerVisibilityReleased)
            };

            return Task.FromResult(metrics); // Production: sync result wrapped
        }

        public async Task RunSlaMonitoringCycleAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("PCEL: Running SLA monitoring cycle");

            var overdueExecutions = await GetOverdueExecutionsAsync(ct);

            foreach (var execution in overdueExecutions)
            {
                var overdueBy = DateTime.UtcNow - execution.SlaDeadline!.Value;
                var currentLevel = Enum.Parse<EscalationLevel>(execution.EscalationLevel);
                var newLevel = DetermineEscalationLevel(overdueBy, currentLevel);

                if (newLevel > currentLevel)
                {
                    var escalationNote = GenerateEscalationNote(execution, overdueBy, newLevel);
                    await EscalateExecutionAsync(execution.ExecutionId, newLevel, escalationNote, ct);
                }
            }

            _logger.LogInformation(
                "PCEL: SLA monitoring cycle complete, processed {Count} overdue executions",
                overdueExecutions.Count);
        }

        #region Private Methods

        private string GenerateExecutionId(PostingInstructionEntity instruction)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var hash = ComputeShortHash($"{instruction.InstructionId}|{timestamp}");
            return $"LPE-{timestamp}-{hash}";
        }

        private string GenerateTraceId(string prefix)
        {
            return "PENDING-ID";
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }

        private string ComputeConfirmationHash(LocalPostingExecutionEntity execution)
        {
            var data = $"{execution.ExecutionId}|{execution.InstructionId}|{execution.PostedAt:O}|{execution.PostedBy}|{execution.BankReference}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private EscalationLevel DetermineEscalationLevel(TimeSpan overdueBy, EscalationLevel currentLevel)
        {
            var overdueMinutes = overdueBy.TotalMinutes;

            if (overdueMinutes > 120 && currentLevel < EscalationLevel.TREASURY_SUPERVISOR)
                return EscalationLevel.TREASURY_SUPERVISOR;
            if (overdueMinutes > 90 && currentLevel < EscalationLevel.COMPLIANCE_SUPERVISOR)
                return EscalationLevel.COMPLIANCE_SUPERVISOR;
            if (overdueMinutes > 60 && currentLevel < EscalationLevel.SENTINEL_PRIORITY_QUEUE)
                return EscalationLevel.SENTINEL_PRIORITY_QUEUE;
            if (overdueMinutes > 30 && currentLevel < EscalationLevel.SENIOR_OPS)
                return EscalationLevel.SENIOR_OPS;

            return currentLevel;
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
Global Operation ID: {execution.GlobalOperationId}
SLA Deadline: {execution.SlaDeadline:yyyy-MM-dd HH:mm:ss} UTC
Overdue By: {overdueBy.TotalMinutes:F0} minutes
Current State: {execution.State}

IMMEDIATE ACTION REQUIRED:
- Review posting instruction
- Execute local bank posting
- Confirm completion via Sentinel

This escalation was automatically generated by the Post-Certificate Execution Layer (PCEL).
Trace ID: {execution.TraceId}";
        }

        private async Task PublishPostingConfirmedEventAsync(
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
            CancellationToken ct)
        {
            var overdueBy = DateTime.UtcNow - (execution.SlaDeadline ?? DateTime.UtcNow);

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

        private string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return string.Empty; // Production: empty string return

            return input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ")
                .Replace("\"", "'");
        }

        #endregion
    }
}
