using System.Text.Json;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;
using RailSync.Module.Reconciliation;
using System.Security.Cryptography;

namespace RailSync.Module.Services
{
    /// <summary>
    /// Break Workflow Service - Manages reconciliation breaks with aging, ownership, and audit.
    /// Implements SLA tracking, escalation, and resolution workflows.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IBreakWorkflowService
    {
        /// <summary>Create a new break with proper initialization</summary>
        Task<ReconciliationBreakEntity> CreateBreakAsync(
            CreateBreakRequest request,
            CancellationToken cancellationToken = default);

        /// <summary>Assign a break to a user</summary>
        Task<ReconciliationBreakEntity> AssignBreakAsync(
            Guid breakId,
            string assignedTo,
            string assignedBy,
            CancellationToken cancellationToken = default);

        /// <summary>Update break status with audit trail</summary>
        Task<ReconciliationBreakEntity> UpdateStatusAsync(
            Guid breakId,
            string newStatus,
            string updatedBy,
            string? notes = null,
            CancellationToken cancellationToken = default);

        /// <summary>Resolve a break with resolution metadata</summary>
        Task<ReconciliationBreakEntity> ResolveBreakAsync(
            ResolveBreakRequest request,
            CancellationToken cancellationToken = default);

        /// <summary>Escalate a break to higher queue</summary>
        Task<ReconciliationBreakEntity> EscalateBreakAsync(
            Guid breakId,
            string escalatedBy,
            string reason,
            CancellationToken cancellationToken = default);

        /// <summary>Update age buckets for all open breaks</summary>
        Task<int> UpdateAgeBucketsAsync(CancellationToken cancellationToken = default);

        /// <summary>Check and escalate SLA breaches</summary>
        Task<List<ReconciliationBreakEntity>> CheckSlaBreachesAsync(CancellationToken cancellationToken = default);

        /// <summary>Get breaks by query options</summary>
        Task<BreakQueryResult> GetBreaksAsync(
            BreakQueryOptions options,
            CancellationToken cancellationToken = default);

        /// <summary>Get break statistics</summary>
        Task<BreakStatistics> GetStatisticsAsync(CancellationToken cancellationToken = default);

        /// <summary>Add evidence to a break</summary>
        Task<ReconciliationBreakEntity> AddEvidenceAsync(
            Guid breakId,
            string evidenceType,
            object evidence,
            string addedBy,
            CancellationToken cancellationToken = default);
    }

    /// <summary>Request to create a new break</summary>
    public class CreateBreakRequest
    {
        public string BreakType { get; set; } = string.Empty;
        public Guid? PaymentId { get; set; }
        public string? KoreId { get; set; }
        public string? Severity { get; set; }
        public string Title { get; set; } = string.Empty;
        public string? Description { get; set; }
        public decimal? ExpectedAmount { get; set; }
        public decimal? ActualAmount { get; set; }
        public string? Currency { get; set; }
        public string? NostroAccountRef { get; set; }
        public string? GlAccountRef { get; set; }
        public string? SubledgerAccountRef { get; set; }
        public List<Guid>? ExternalEventIds { get; set; }
        public object? EvidenceBundle { get; set; }
        public string CreatedBy { get; set; } = "SYSTEM";
        public Guid? CorrelationId { get; set; }
    }

    /// <summary>Request to resolve a break</summary>
    public class ResolveBreakRequest
    {
        public Guid BreakId { get; set; }
        public string ResolutionType { get; set; } = string.Empty;
        public string ResolutionNotes { get; set; } = string.Empty;
        public string? ResolutionReference { get; set; }
        public string ResolvedBy { get; set; } = string.Empty;
    }

    /// <summary>Result of break query</summary>
    public class BreakQueryResult
    {
        public List<ReconciliationBreakEntity> Breaks { get; set; } = new();
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
    }

    /// <summary>Break statistics</summary>
    public class BreakStatistics
    {
        public int TotalOpen { get; set; }
        public int TotalInProgress { get; set; }
        public int TotalResolved { get; set; }
        public int TotalWaived { get; set; }
        public int SlaBreached { get; set; }
        public Dictionary<string, int> ByType { get; set; } = new();
        public Dictionary<string, int> BySeverity { get; set; } = new();
        public Dictionary<string, int> ByOwnerQueue { get; set; } = new();
        public Dictionary<string, int> ByAgeBucket { get; set; } = new();
        public decimal TotalVarianceAmount { get; set; }
        public DateTime AsOf { get; set; }
    }

    /// <summary>Implementation of IBreakWorkflowService</summary>
    public class BreakWorkflowService : IBreakWorkflowService
    {
        private readonly IBreakRepository _breakRepository;
        private readonly IEscalationService _escalationService;
        private readonly ILogger<BreakWorkflowService> _logger;

        private static readonly Dictionary<string, string> EscalationPath = new()
        {
            [OwnerQueues.OPS] = OwnerQueues.TREASURY,
            [OwnerQueues.TREASURY] = OwnerQueues.FINANCE,
            [OwnerQueues.FINANCE] = OwnerQueues.COMPLIANCE,
            [OwnerQueues.COMPLIANCE] = OwnerQueues.EXECUTIVE,
            [OwnerQueues.ENGINEERING] = OwnerQueues.EXECUTIVE,
            [OwnerQueues.EXECUTIVE] = OwnerQueues.EXECUTIVE
        };

        public BreakWorkflowService(
            IBreakRepository breakRepository,
            IEscalationService escalationService,
            ILogger<BreakWorkflowService> logger)
        {
            _breakRepository = breakRepository;
            _escalationService = escalationService;
            _logger = logger;
        }

        public async Task<ReconciliationBreakEntity> CreateBreakAsync(
            CreateBreakRequest request,
            CancellationToken cancellationToken = default)
        {
            var now = DateTime.UtcNow;
            var severity = request.Severity ?? DetermineSeverity(request);
            var slaHours = BreakSeverity.GetSlaHours(severity);
            var ownerQueue = DetermineOwnerQueue(request.BreakType);

            var breakEntity = new ReconciliationBreakEntity
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                BreakId = GenerateBreakId(now),
                BreakType = request.BreakType,
                PaymentId = request.PaymentId,
                KoreId = request.KoreId,
                Severity = severity,
                Status = BreakStatus.OPEN,
                OwnerQueue = ownerQueue,
                OpenedAt = now,
                SlaDeadline = now.AddHours(slaHours),
                AgeBucket = AgeBuckets.LESS_THAN_1H,
                Title = request.Title,
                Description = request.Description,
                ExpectedAmount = request.ExpectedAmount,
                ActualAmount = request.ActualAmount,
                AmountVariance = request.ExpectedAmount.HasValue && request.ActualAmount.HasValue
                    ? request.ActualAmount.Value - request.ExpectedAmount.Value
                    : null,
                Currency = request.Currency,
                NostroAccountRef = request.NostroAccountRef,
                GlAccountRef = request.GlAccountRef,
                SubledgerAccountRef = request.SubledgerAccountRef,
                ExternalEventIdsJson = request.ExternalEventIds != null
                    ? JsonSerializer.Serialize(request.ExternalEventIds)
                    : null,
                EvidenceBundleJson = request.EvidenceBundle != null
                    ? JsonSerializer.Serialize(request.EvidenceBundle)
                    : null,
                AuditTrailJson = JsonSerializer.Serialize(new[]
                {
                    new AuditEntry
                    {
                        Timestamp = now,
                        Action = "CREATED",
                        Actor = request.CreatedBy,
                        Details = $"Break created: {request.Title}"
                    }
                }),
                CorrelationId = request.CorrelationId,
                CreatedAt = now,
                CreatedBy = request.CreatedBy
            };

            await _breakRepository.AddAsync(breakEntity, cancellationToken);

            _logger.LogInformation(
                "Break created: {BreakId} ({BreakType}) for payment {PaymentId}, severity {Severity}",
                breakEntity.BreakId,
                breakEntity.BreakType,
                breakEntity.PaymentId,
                breakEntity.Severity);

            // Trigger escalation notification for P0/P1
            if (BreakSeverity.IsPagerWorthy(severity))
            {
                await _escalationService.NotifyBreakCreatedAsync(breakEntity, cancellationToken);
            }

            return breakEntity;
        }

        public async Task<ReconciliationBreakEntity> AssignBreakAsync(
            Guid breakId,
            string assignedTo,
            string assignedBy,
            CancellationToken cancellationToken = default)
        {
            var breakEntity = await _breakRepository.GetByIdAsync(breakId, cancellationToken);
            if (breakEntity == null)
            {
                throw new InvalidOperationException($"Break not found: {breakId}");
            }

            var now = DateTime.UtcNow;
            var previousAssignee = breakEntity.AssignedTo;

            breakEntity.AssignedTo = assignedTo;
            breakEntity.UpdatedAt = now;
            breakEntity.UpdatedBy = assignedBy;

            AddAuditEntry(breakEntity, new AuditEntry
            {
                Timestamp = now,
                Action = "ASSIGNED",
                Actor = assignedBy,
                Details = $"Assigned to {assignedTo}" + (previousAssignee != null ? $" (was: {previousAssignee})" : "")
            });

            await _breakRepository.UpdateAsync(breakEntity, cancellationToken);

            _logger.LogInformation(
                "Break {BreakId} assigned to {AssignedTo} by {AssignedBy}",
                breakEntity.BreakId,
                assignedTo,
                assignedBy);

            return breakEntity;
        }

        public async Task<ReconciliationBreakEntity> UpdateStatusAsync(
            Guid breakId,
            string newStatus,
            string updatedBy,
            string? notes = null,
            CancellationToken cancellationToken = default)
        {
            var breakEntity = await _breakRepository.GetByIdAsync(breakId, cancellationToken);
            if (breakEntity == null)
            {
                throw new InvalidOperationException($"Break not found: {breakId}");
            }

            var now = DateTime.UtcNow;
            var previousStatus = breakEntity.Status;

            breakEntity.PreviousStatus = previousStatus;
            breakEntity.Status = newStatus;
            breakEntity.UpdatedAt = now;
            breakEntity.UpdatedBy = updatedBy;

            AddAuditEntry(breakEntity, new AuditEntry
            {
                Timestamp = now,
                Action = "STATUS_CHANGED",
                Actor = updatedBy,
                Details = $"Status changed from {previousStatus} to {newStatus}" + (notes != null ? $": {notes}" : "")
            });

            await _breakRepository.UpdateAsync(breakEntity, cancellationToken);

            _logger.LogInformation(
                "Break {BreakId} status changed from {PreviousStatus} to {NewStatus} by {UpdatedBy}",
                breakEntity.BreakId,
                previousStatus,
                newStatus,
                updatedBy);

            return breakEntity;
        }

        public async Task<ReconciliationBreakEntity> ResolveBreakAsync(
            ResolveBreakRequest request,
            CancellationToken cancellationToken = default)
        {
            var breakEntity = await _breakRepository.GetByIdAsync(request.BreakId, cancellationToken);
            if (breakEntity == null)
            {
                throw new InvalidOperationException($"Break not found: {request.BreakId}");
            }

            var now = DateTime.UtcNow;
            var previousStatus = breakEntity.Status;

            breakEntity.PreviousStatus = previousStatus;
            breakEntity.Status = BreakStatus.RESOLVED;
            breakEntity.ResolutionType = request.ResolutionType;
            breakEntity.ResolutionNotes = request.ResolutionNotes;
            breakEntity.ResolutionReference = request.ResolutionReference;
            breakEntity.ResolvedAt = now;
            breakEntity.ResolvedBy = request.ResolvedBy;
            breakEntity.UpdatedAt = now;
            breakEntity.UpdatedBy = request.ResolvedBy;

            AddAuditEntry(breakEntity, new AuditEntry
            {
                Timestamp = now,
                Action = "RESOLVED",
                Actor = request.ResolvedBy,
                Details = $"Resolved with type {request.ResolutionType}: {request.ResolutionNotes}"
            });

            await _breakRepository.UpdateAsync(breakEntity, cancellationToken);

            _logger.LogInformation(
                "Break {BreakId} resolved by {ResolvedBy} with type {ResolutionType}",
                breakEntity.BreakId,
                request.ResolvedBy,
                request.ResolutionType);

            return breakEntity;
        }

        public async Task<ReconciliationBreakEntity> EscalateBreakAsync(
            Guid breakId,
            string escalatedBy,
            string reason,
            CancellationToken cancellationToken = default)
        {
            var breakEntity = await _breakRepository.GetByIdAsync(breakId, cancellationToken);
            if (breakEntity == null)
            {
                throw new InvalidOperationException($"Break not found: {breakId}");
            }

            var now = DateTime.UtcNow;
            var previousQueue = breakEntity.OwnerQueue;
            var newQueue = EscalationPath.GetValueOrDefault(previousQueue, OwnerQueues.EXECUTIVE);

            breakEntity.OwnerQueue = newQueue;
            breakEntity.EscalationCount++;
            breakEntity.LastEscalatedAt = now;
            breakEntity.UpdatedAt = now;
            breakEntity.UpdatedBy = escalatedBy;

            // Update escalation history
            var escalationHistory = string.IsNullOrEmpty(breakEntity.EscalationHistoryJson)
                ? new List<EscalationEntry>()
                : JsonSerializer.Deserialize<List<EscalationEntry>>(breakEntity.EscalationHistoryJson) ?? new List<EscalationEntry>();

            escalationHistory.Add(new EscalationEntry
            {
                Timestamp = now,
                FromQueue = previousQueue,
                ToQueue = newQueue,
                EscalatedBy = escalatedBy,
                Reason = reason
            });

            breakEntity.EscalationHistoryJson = JsonSerializer.Serialize(escalationHistory);

            AddAuditEntry(breakEntity, new AuditEntry
            {
                Timestamp = now,
                Action = "ESCALATED",
                Actor = escalatedBy,
                Details = $"Escalated from {previousQueue} to {newQueue}: {reason}"
            });

            await _breakRepository.UpdateAsync(breakEntity, cancellationToken);

            // Notify escalation
            await _escalationService.NotifyEscalationAsync(breakEntity, previousQueue, newQueue, reason, cancellationToken);

            _logger.LogWarning(
                "Break {BreakId} escalated from {PreviousQueue} to {NewQueue} by {EscalatedBy}: {Reason}",
                breakEntity.BreakId,
                previousQueue,
                newQueue,
                escalatedBy,
                reason);

            return breakEntity;
        }

        public async Task<int> UpdateAgeBucketsAsync(CancellationToken cancellationToken = default)
        {
            var openBreaks = await _breakRepository.GetOpenBreaksAsync(
                new BreakQueryOptions { Status = BreakStatus.OPEN, Limit = 10000 },
                cancellationToken);

            var now = DateTime.UtcNow;
            var updatedCount = 0;

            foreach (var breakEntity in openBreaks)
            {
                var age = now - breakEntity.OpenedAt;
                var newBucket = AgeBuckets.GetBucket(age);

                if (breakEntity.AgeBucket != newBucket)
                {
                    breakEntity.AgeBucket = newBucket;
                    breakEntity.UpdatedAt = now;
                    await _breakRepository.UpdateAsync(breakEntity, cancellationToken);
                    updatedCount++;
                }
            }

            _logger.LogDebug("Updated age buckets for {Count} breaks", updatedCount);
            return updatedCount;
        }

        public async Task<List<ReconciliationBreakEntity>> CheckSlaBreachesAsync(CancellationToken cancellationToken = default)
        {
            var now = DateTime.UtcNow;
            var breachedBreaks = new List<ReconciliationBreakEntity>();

            var openBreaks = await _breakRepository.GetOpenBreaksAsync(
                new BreakQueryOptions
                {
                    Status = BreakStatus.OPEN,
                    SlaDeadlineBefore = now,
                    Limit = 1000
                },
                cancellationToken);

            foreach (var breakEntity in openBreaks.Where(b => !b.SlaBreached))
            {
                breakEntity.SlaBreached = true;
                breakEntity.SlaBreachedAt = now;
                breakEntity.UpdatedAt = now;

                AddAuditEntry(breakEntity, new AuditEntry
                {
                    Timestamp = now,
                    Action = "SLA_BREACHED",
                    Actor = "SYSTEM",
                    Details = $"SLA deadline of {breakEntity.SlaDeadline:u} breached"
                });

                await _breakRepository.UpdateAsync(breakEntity, cancellationToken);
                breachedBreaks.Add(breakEntity);

                // Auto-escalate on SLA breach
                await EscalateBreakAsync(
                    breakEntity.Id,
                    "SYSTEM",
                    "Automatic escalation due to SLA breach",
                    cancellationToken);

                _logger.LogWarning(
                    "SLA breached for break {BreakId}, severity {Severity}",
                    breakEntity.BreakId,
                    breakEntity.Severity);
            }

            return breachedBreaks;
        }

        public async Task<BreakQueryResult> GetBreaksAsync(
            BreakQueryOptions options,
            CancellationToken cancellationToken = default)
        {
            var breaks = await _breakRepository.GetOpenBreaksAsync(options, cancellationToken);

            return new BreakQueryResult
            {
                Breaks = breaks,
                TotalCount = breaks.Count,
                Page = options.Offset / options.Limit + 1,
                PageSize = options.Limit
            };
        }

        public async Task<BreakStatistics> GetStatisticsAsync(CancellationToken cancellationToken = default)
        {
            var allBreaks = await _breakRepository.GetOpenBreaksAsync(
                new BreakQueryOptions { Limit = 100000 },
                cancellationToken);

            var stats = new BreakStatistics
            {
                TotalOpen = allBreaks.Count(b => b.Status == BreakStatus.OPEN),
                TotalInProgress = allBreaks.Count(b => b.Status == BreakStatus.IN_PROGRESS),
                TotalResolved = allBreaks.Count(b => b.Status == BreakStatus.RESOLVED),
                TotalWaived = allBreaks.Count(b => b.Status == BreakStatus.WAIVED),
                SlaBreached = allBreaks.Count(b => b.SlaBreached),
                ByType = allBreaks.GroupBy(b => b.BreakType).ToDictionary(g => g.Key, g => g.Count()),
                BySeverity = allBreaks.GroupBy(b => b.Severity).ToDictionary(g => g.Key, g => g.Count()),
                ByOwnerQueue = allBreaks.GroupBy(b => b.OwnerQueue).ToDictionary(g => g.Key, g => g.Count()),
                ByAgeBucket = allBreaks.GroupBy(b => b.AgeBucket).ToDictionary(g => g.Key, g => g.Count()),
                TotalVarianceAmount = allBreaks.Where(b => b.AmountVariance.HasValue).Sum(b => Math.Abs(b.AmountVariance ?? 0)),
                AsOf = DateTime.UtcNow
            };

            return stats;
        }

        public async Task<ReconciliationBreakEntity> AddEvidenceAsync(
            Guid breakId,
            string evidenceType,
            object evidence,
            string addedBy,
            CancellationToken cancellationToken = default)
        {
            var breakEntity = await _breakRepository.GetByIdAsync(breakId, cancellationToken);
            if (breakEntity == null)
            {
                throw new InvalidOperationException($"Break not found: {breakId}");
            }

            var now = DateTime.UtcNow;

            // Parse existing evidence bundle
            var evidenceBundle = string.IsNullOrEmpty(breakEntity.EvidenceBundleJson)
                ? new Dictionary<string, object>()
                : JsonSerializer.Deserialize<Dictionary<string, object>>(breakEntity.EvidenceBundleJson) ?? new Dictionary<string, object>();

            // Add new evidence
            evidenceBundle[evidenceType] = evidence;
            breakEntity.EvidenceBundleJson = JsonSerializer.Serialize(evidenceBundle);
            breakEntity.UpdatedAt = now;
            breakEntity.UpdatedBy = addedBy;

            AddAuditEntry(breakEntity, new AuditEntry
            {
                Timestamp = now,
                Action = "EVIDENCE_ADDED",
                Actor = addedBy,
                Details = $"Added evidence of type {evidenceType}"
            });

            await _breakRepository.UpdateAsync(breakEntity, cancellationToken);

            _logger.LogDebug(
                "Evidence added to break {BreakId}: {EvidenceType} by {AddedBy}",
                breakEntity.BreakId,
                evidenceType,
                addedBy);

            return breakEntity;
        }

        private static string GenerateBreakId(DateTime timestamp)
        {
            return $"BRK-{timestamp:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpper()}";
        }

        private static string DetermineSeverity(CreateBreakRequest request)
        {
            // P0: Large value (>1M) or critical break types
            if (request.ExpectedAmount >= 1000000m ||
                request.BreakType == BreakTypes.REVERSAL_MISMATCH)
            {
                return BreakSeverity.P0;
            }

            // P1: Medium-large value (>100K) or amount variance
            if (request.ExpectedAmount >= 100000m ||
                request.BreakType == BreakTypes.AMOUNT_VARIANCE)
            {
                return BreakSeverity.P1;
            }

            // P2: Standard reconciliation breaks
            if (request.BreakType == BreakTypes.NOSTRO_GL ||
                request.BreakType == BreakTypes.GL_SUBLEDGER ||
                request.BreakType == BreakTypes.RAIL_LEDGER)
            {
                return BreakSeverity.P2;
            }

            return BreakSeverity.P3;
        }

        private static string DetermineOwnerQueue(string breakType)
        {
            return breakType switch
            {
                BreakTypes.NOSTRO_GL => OwnerQueues.TREASURY,
                BreakTypes.GL_SUBLEDGER => OwnerQueues.FINANCE,
                BreakTypes.RAIL_LEDGER => OwnerQueues.OPS,
                BreakTypes.AMOUNT_VARIANCE => OwnerQueues.OPS,
                BreakTypes.UNMATCHED_ARTIFACT => OwnerQueues.OPS,
                BreakTypes.DUPLICATE_SUSPECT => OwnerQueues.OPS,
                BreakTypes.REVERSAL_MISMATCH => OwnerQueues.TREASURY,
                _ => OwnerQueues.OPS
            };
        }

        private static void AddAuditEntry(ReconciliationBreakEntity breakEntity, AuditEntry entry)
        {
            var auditTrail = string.IsNullOrEmpty(breakEntity.AuditTrailJson)
                ? new List<AuditEntry>()
                : JsonSerializer.Deserialize<List<AuditEntry>>(breakEntity.AuditTrailJson) ?? new List<AuditEntry>();

            auditTrail.Add(entry);
            breakEntity.AuditTrailJson = JsonSerializer.Serialize(auditTrail);
        }
    }

    /// <summary>Audit entry for break history</summary>
    public class AuditEntry
    {
        public DateTime Timestamp { get; set; }
        public string Action { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    /// <summary>Escalation entry for break history</summary>
    public class EscalationEntry
    {
        public DateTime Timestamp { get; set; }
        public string FromQueue { get; set; } = string.Empty;
        public string ToQueue { get; set; } = string.Empty;
        public string EscalatedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    /// <summary>Escalation service interface</summary>
    public interface IEscalationService
    {
        Task NotifyBreakCreatedAsync(ReconciliationBreakEntity breakEntity, CancellationToken cancellationToken = default);
        Task NotifyEscalationAsync(ReconciliationBreakEntity breakEntity, string fromQueue, string toQueue, string reason, CancellationToken cancellationToken = default);
        Task NotifySlaBreachAsync(ReconciliationBreakEntity breakEntity, CancellationToken cancellationToken = default);
    }
}
