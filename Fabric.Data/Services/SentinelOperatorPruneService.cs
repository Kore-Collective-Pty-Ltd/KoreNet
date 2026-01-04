using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Common.Fabric.Audit;

namespace Fabric.Data.Services
{
    public interface ISentinelOperatorPruneService
    {
        Task<SentinelPruneResult> ExecutePruneAsync(SentinelPruneRequest request, CancellationToken ct = default);
        Task<SentinelPrunePreviewResult> PreviewPruneAsync(SentinelPruneRequest request, CancellationToken ct = default);
        Task<List<SentinelOperatorEntity>> GetUnauthorizedOperatorsAsync(CancellationToken ct = default);
        Task<SentinelOperatorEntity> AuthorizeOperatorAsync(string operatorId, string authorizedBy, string notes, CancellationToken ct = default);
        Task<KRPTAnomalyReviewResult> ReviewKRPTActionsForOperatorAsync(string operatorId, CancellationToken ct = default);
        Task<List<SentinelOperatorEntity>> GetCanonicalAllowedOperatorsAsync(CancellationToken ct = default);
    }

    public class SentinelOperatorPruneService : ISentinelOperatorPruneService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<SentinelOperatorPruneService> _logger;

        private static readonly HashSet<string> CanonicalAllowedIdentities = new(StringComparer.OrdinalIgnoreCase)
        {
            "bryan-maiden",
            "bryan.maiden",
            "bryan@korechain.cloud",
            "bryan@korenet.cloud",
            "bw-maiden-governor",
            "kore-society-sovereign-dao",
            "general-benjii",
            "notary-public-kore"
        };

        private static readonly HashSet<string> HighTrustOpsRoles = new(StringComparer.OrdinalIgnoreCase)
        {
            "CEO",
            "CTO",
            "SentinelSupervisor",
            "SentinelAdmin",
            "SystemAdministrator",
            "ComplianceOfficer"
        };

        public SentinelOperatorPruneService(
            FabricDbContext dbContext,
            IAuditTrail auditTrail,
            ILogger<SentinelOperatorPruneService> logger)
        {
            _dbContext = dbContext;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<SentinelPruneResult> ExecutePruneAsync(SentinelPruneRequest request, CancellationToken ct = default)
        {
            var result = new SentinelPruneResult
            {
                PruneJobId = $"PRUNE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}",
                StartedAt = DateTime.UtcNow,
                IsDryRun = request.DryRun,
                RequestedBy = request.RequestedBy,
                RequestedByRole = request.RequestedByRole
            };

            try
            {
                _logger.LogInformation("Starting Sentinel operator prune job {PruneJobId} (DryRun: {DryRun})",
                    result.PruneJobId, request.DryRun);

                if (!HighTrustOpsRoles.Contains(request.RequestedByRole))
                {
                    result.Success = false;
                    result.ErrorMessage = $"Sentinel operator pruning requires high-trust role. Current role '{request.RequestedByRole}' is not authorized. Required roles: {string.Join(", ", HighTrustOpsRoles)}";
                    return result;
                }

                var allOperators = await _dbContext.SentinelOperators.ToListAsync(ct);
                result.TotalOperatorsScanned = allOperators.Count;

                var unauthorizedOperators = allOperators
                    .Where(o => !IsCanonicalAllowed(o) && o.IsActive)
                    .ToList();

                result.UnauthorizedOperatorsFound = unauthorizedOperators.Count;

                if (request.DryRun)
                {
                    result.Success = true;
                    result.Message = $"DRY RUN: Would prune {unauthorizedOperators.Count} unauthorized operators out of {allOperators.Count} total";
                    result.UnauthorizedOperators = unauthorizedOperators.Select(o => new UnauthorizedOperatorInfo
                    {
                        OperatorId = o.OperatorId,
                        OperatorName = o.OperatorName,
                        Email = o.Email,
                        Role = o.Role,
                        OperatorType = o.OperatorType,
                        CreatedAt = o.CreatedAt,
                        LastActivityAt = o.LastActivityAt,
                        Reason = DetermineUnauthorizedReason(o)
                    }).ToList();
                    result.CompletedAt = DateTime.UtcNow;

                    await _auditTrail.LogAsync("SentinelPruneDryRun", new
                    {
                        result.PruneJobId,
                        result.TotalOperatorsScanned,
                        result.UnauthorizedOperatorsFound,
                        request.RequestedBy
                    });

                    return result;
                }

                foreach (var op in unauthorizedOperators)
                {
                    var pruneAction = await PruneOperatorAsync(op, result.PruneJobId, request.RequestedBy, request.RequestedByRole, request.ReviewKRPTActions, ct);
                    result.PruneActions.Add(pruneAction);

                    if (pruneAction.Success)
                    {
                        result.OperatorsPruned++;
                        if (pruneAction.ApiKeyRevoked) result.ApiKeysRevoked++;
                        if (pruneAction.AccessTokenRevoked) result.AccessTokensRevoked++;
                        if (pruneAction.SentinelRoleDisabled) result.SentinelRolesDisabled++;
                    }
                }

                result.Success = true;
                result.Message = $"Successfully pruned {result.OperatorsPruned} operators, revoked {result.ApiKeysRevoked} API keys, {result.AccessTokensRevoked} access tokens, disabled {result.SentinelRolesDisabled} Sentinel roles";
                result.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("SentinelPruneCompleted", new
                {
                    result.PruneJobId,
                    result.TotalOperatorsScanned,
                    result.OperatorsPruned,
                    result.ApiKeysRevoked,
                    result.AccessTokensRevoked,
                    result.SentinelRolesDisabled,
                    request.RequestedBy,
                    duration = result.Duration.TotalSeconds
                });

                _logger.LogInformation("Sentinel prune job {PruneJobId} completed successfully in {Duration}ms",
                    result.PruneJobId, result.Duration.TotalMilliseconds);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sentinel prune job {PruneJobId} failed", result.PruneJobId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("SentinelPruneFailed", new
                {
                    result.PruneJobId,
                    error = ex.Message,
                    request.RequestedBy
                });

                return result;
            }
        }

        public async Task<SentinelPrunePreviewResult> PreviewPruneAsync(SentinelPruneRequest request, CancellationToken ct = default)
        {
            var result = new SentinelPrunePreviewResult
            {
                PreviewTime = DateTime.UtcNow
            };

            try
            {
                var allOperators = await _dbContext.SentinelOperators.ToListAsync(ct);
                result.TotalOperators = allOperators.Count;

                var canonicalAllowed = allOperators.Where(o => IsCanonicalAllowed(o)).ToList();
                result.CanonicalAllowedOperators = canonicalAllowed.Select(o => new CanonicalOperatorInfo
                {
                    OperatorId = o.OperatorId,
                    OperatorName = o.OperatorName,
                    Email = o.Email,
                    Role = o.Role,
                    IsActive = o.IsActive,
                    AuthorizedBy = o.AuthorizedBy,
                    AuthorizedAt = o.AuthorizedAt
                }).ToList();

                var unauthorized = allOperators.Where(o => !IsCanonicalAllowed(o) && o.IsActive).ToList();
                result.UnauthorizedOperators = unauthorized.Select(o => new UnauthorizedOperatorInfo
                {
                    OperatorId = o.OperatorId,
                    OperatorName = o.OperatorName,
                    Email = o.Email,
                    Role = o.Role,
                    OperatorType = o.OperatorType,
                    CreatedAt = o.CreatedAt,
                    LastActivityAt = o.LastActivityAt,
                    HasApiKey = !string.IsNullOrEmpty(o.ApiKeyHash),
                    HasAccessToken = !string.IsNullOrEmpty(o.AccessTokenHash),
                    Reason = DetermineUnauthorizedReason(o)
                }).ToList();

                result.TotalCanonicalAllowed = canonicalAllowed.Count;
                result.TotalUnauthorized = unauthorized.Count;
                result.TotalApiKeysToRevoke = unauthorized.Count(o => !string.IsNullOrEmpty(o.ApiKeyHash));
                result.TotalAccessTokensToRevoke = unauthorized.Count(o => !string.IsNullOrEmpty(o.AccessTokenHash));
                result.Success = true;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Sentinel prune preview failed");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<SentinelOperatorEntity>> GetUnauthorizedOperatorsAsync(CancellationToken ct = default)
        {
            var allOperators = await _dbContext.SentinelOperators.Where(o => o.IsActive).ToListAsync(ct);
            return allOperators.Where(o => !IsCanonicalAllowed(o)).ToList();
        }

        public async Task<SentinelOperatorEntity> AuthorizeOperatorAsync(string operatorId, string authorizedBy, string notes, CancellationToken ct = default)
        {
            var op = await _dbContext.SentinelOperators.FirstOrDefaultAsync(o => o.OperatorId == operatorId, ct);
            if (op == null)
            {
                throw new KeyNotFoundException($"Operator {operatorId} not found");
            }

            op.IsAuthorized = true;
            op.AuthorizedBy = authorizedBy;
            op.AuthorizedAt = DateTime.UtcNow;
            op.AuthorizationNotes = notes;
            op.UpdatedAt = DateTime.UtcNow;
            op.UpdatedBy = authorizedBy;

            await _dbContext.SaveChangesAsync(ct);

            await _auditTrail.LogAsync("SentinelOperatorAuthorized", new
            {
                operatorId,
                op.OperatorName,
                authorizedBy,
                notes
            });

            return op;
        }

        public async Task<KRPTAnomalyReviewResult> ReviewKRPTActionsForOperatorAsync(string operatorId, CancellationToken ct = default)
        {
            var result = new KRPTAnomalyReviewResult
            {
                OperatorId = operatorId,
                ReviewTime = DateTime.UtcNow
            };

            try
            {
                var triggers = await _dbContext.KRPTTriggers
                    .Where(t => t.SentinelOperatorId == operatorId)
                    .ToListAsync(ct);

                var events = await _dbContext.KRPTEvents
                    .Where(e => e.SentinelOperatorId == operatorId)
                    .ToListAsync(ct);

                var queueItems = await _dbContext.KRPTQueue
                    .Where(q => q.SentinelOperatorId == operatorId)
                    .ToListAsync(ct);

                result.TotalTriggersCreated = triggers.Count;
                result.TotalEventsGenerated = events.Count;
                result.TotalQueueItemsCreated = queueItems.Count;

                var failedEvents = events.Where(e => e.Status == "failed").ToList();
                result.FailedEventsCount = failedEvents.Count;

                var highSeverityEvents = events.Where(e => e.Severity == "critical" || e.Severity == "error").ToList();
                result.HighSeverityEventsCount = highSeverityEvents.Count;

                var unusualPatterns = DetectAnomalousPatterns(triggers, events, queueItems);
                result.Anomalies = unusualPatterns;
                result.AnomaliesFound = unusualPatterns.Count;

                result.Success = true;
                result.ReviewNotes = GenerateReviewNotes(result);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KRPT anomaly review failed for operator {OperatorId}", operatorId);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<SentinelOperatorEntity>> GetCanonicalAllowedOperatorsAsync(CancellationToken ct = default)
        {
            var allOperators = await _dbContext.SentinelOperators.ToListAsync(ct);
            return allOperators.Where(o => IsCanonicalAllowed(o)).ToList();
        }

        private async Task<SentinelPruneAction> PruneOperatorAsync(
            SentinelOperatorEntity op,
            string pruneJobId,
            string performedBy,
            string performedByRole,
            bool reviewKRPTActions,
            CancellationToken ct)
        {
            var action = new SentinelPruneAction
            {
                OperatorId = op.OperatorId,
                OperatorName = op.OperatorName,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var previousState = JsonSerializer.Serialize(new
                {
                    op.IsActive,
                    op.IsAuthorized,
                    op.Role,
                    HasApiKey = !string.IsNullOrEmpty(op.ApiKeyHash),
                    HasAccessToken = !string.IsNullOrEmpty(op.AccessTokenHash)
                });

                KRPTAnomalyReviewResult? krptReview = null;
                if (reviewKRPTActions)
                {
                    krptReview = await ReviewKRPTActionsForOperatorAsync(op.OperatorId, ct);
                    action.KRPTActionsReviewed = krptReview.TotalTriggersCreated + krptReview.TotalEventsGenerated + krptReview.TotalQueueItemsCreated;
                    action.KRPTAnomaliesFound = krptReview.AnomaliesFound;
                    action.KRPTReviewNotes = krptReview.ReviewNotes;
                }

                op.IsActive = false;
                op.DisabledAt = DateTime.UtcNow;
                op.DisabledBy = performedBy;
                op.DisableReason = DetermineUnauthorizedReason(op);
                op.UpdatedAt = DateTime.UtcNow;
                op.UpdatedBy = performedBy;
                action.SentinelRoleDisabled = true;

                if (!string.IsNullOrEmpty(op.ApiKeyHash))
                {
                    op.ApiKeyHash = null;
                    op.ApiKeyPrefix = null;
                    op.ApiKeyExpiresAt = null;
                    action.ApiKeyRevoked = true;
                }

                if (!string.IsNullOrEmpty(op.AccessTokenHash))
                {
                    op.AccessTokenHash = null;
                    op.AccessTokenExpiresAt = null;
                    action.AccessTokenRevoked = true;
                }

                var newState = JsonSerializer.Serialize(new
                {
                    op.IsActive,
                    op.IsAuthorized,
                    op.Role,
                    HasApiKey = false,
                    HasAccessToken = false
                });

                var auditRecord = new AuditSentinelOperatorEntity
                {
                    Id = Guid.Empty,
                    AuditId = $"AUDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..12].ToUpper()}",
                    PruneJobId = pruneJobId,
                    OperatorId = op.OperatorId,
                    OperatorName = op.OperatorName,
                    OperatorEmail = op.Email,
                    OperatorType = op.OperatorType,
                    OperatorRole = op.Role,
                    ActionType = "PRUNE",
                    PreviousStateJson = previousState,
                    NewStateJson = newState,
                    PreviousIsActive = true,
                    NewIsActive = false,
                    PreviousIsAuthorized = op.IsAuthorized,
                    NewIsAuthorized = op.IsAuthorized,
                    ApiKeyRevoked = action.ApiKeyRevoked,
                    AccessTokenRevoked = action.AccessTokenRevoked,
                    SentinelRoleDisabled = action.SentinelRoleDisabled,
                    Reason = op.DisableReason ?? "Not on canonical allowed list",
                    ReasonCategory = "UNAUTHORIZED",
                    KrptActionsReviewed = action.KRPTActionsReviewed,
                    KrptAnomaliesFound = action.KRPTAnomaliesFound,
                    KrptReviewNotes = action.KRPTReviewNotes,
                    PerformedBy = performedBy,
                    PerformedByRole = performedByRole,
                    CeoApprovalRequired = true,
                    Success = true,
                    IsDryRun = false,
                    CreatedAt = DateTime.UtcNow,
                    CompletedAt = DateTime.UtcNow
                };

                _dbContext.AuditSentinelOperators.Add(auditRecord);
                await _dbContext.SaveChangesAsync(ct);

                action.Success = true;
                action.CompletedAt = DateTime.UtcNow;
                action.AuditRecordId = auditRecord.AuditId;

                return action;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to prune operator {OperatorId}", op.OperatorId);
                action.Success = false;
                action.ErrorMessage = ex.Message;
                action.CompletedAt = DateTime.UtcNow;
                return action;
            }
        }

        private bool IsCanonicalAllowed(SentinelOperatorEntity op)
        {
            if (op.IsCanonicalAllowed)
                return true;

            if (CanonicalAllowedIdentities.Contains(op.OperatorId) ||
                CanonicalAllowedIdentities.Contains(op.OperatorName) ||
                (op.Email != null && CanonicalAllowedIdentities.Contains(op.Email)) ||
                (op.KoreIdentityId != null && CanonicalAllowedIdentities.Contains(op.KoreIdentityId)))
            {
                return true;
            }

            if (op.IsAuthorized && op.AuthorizedBy != null &&
                (CanonicalAllowedIdentities.Contains(op.AuthorizedBy) ||
                 op.AuthorizedBy.Contains("CEO", StringComparison.OrdinalIgnoreCase)))
            {
                return true;
            }

            return false;
        }

        private string DetermineUnauthorizedReason(SentinelOperatorEntity op)
        {
            if (!op.IsAuthorized)
                return "Operator not explicitly authorized";

            if (op.AuthorizedBy == null)
                return "No authorization record found";

            if (!CanonicalAllowedIdentities.Contains(op.AuthorizedBy) &&
                !op.AuthorizedBy.Contains("CEO", StringComparison.OrdinalIgnoreCase))
            {
                return "Not authorized by CEO or canonical identity";
            }

            return "Not on canonical allowed list";
        }

        private List<KRPTAnomaly> DetectAnomalousPatterns(
            List<KRPTTriggerEntity> triggers,
            List<KRPTEventEntity> events,
            List<KRPTQueueEntity> queueItems)
        {
            var anomalies = new List<KRPTAnomaly>();

            var highVolumeThreshold = 100;
            if (triggers.Count > highVolumeThreshold)
            {
                anomalies.Add(new KRPTAnomaly
                {
                    AnomalyType = "HIGH_TRIGGER_VOLUME",
                    Description = $"Operator created {triggers.Count} triggers (threshold: {highVolumeThreshold})",
                    Severity = "warning",
                    DetectedAt = DateTime.UtcNow
                });
            }

            var failedEvents = events.Where(e => e.Status == "failed").ToList();
            var failureRate = events.Count > 0 ? (double)failedEvents.Count / events.Count : 0;
            if (failureRate > 0.3)
            {
                anomalies.Add(new KRPTAnomaly
                {
                    AnomalyType = "HIGH_FAILURE_RATE",
                    Description = $"Event failure rate is {failureRate:P1} ({failedEvents.Count}/{events.Count})",
                    Severity = "warning",
                    DetectedAt = DateTime.UtcNow
                });
            }

            var criticalEvents = events.Where(e => e.Severity == "critical").ToList();
            if (criticalEvents.Count > 10)
            {
                anomalies.Add(new KRPTAnomaly
                {
                    AnomalyType = "EXCESSIVE_CRITICAL_EVENTS",
                    Description = $"Operator generated {criticalEvents.Count} critical events",
                    Severity = "critical",
                    DetectedAt = DateTime.UtcNow
                });
            }

            var recentTriggers = triggers.Where(t => t.CreatedAt > DateTime.UtcNow.AddHours(-1)).ToList();
            if (recentTriggers.Count > 50)
            {
                anomalies.Add(new KRPTAnomaly
                {
                    AnomalyType = "BURST_ACTIVITY",
                    Description = $"Operator created {recentTriggers.Count} triggers in the last hour",
                    Severity = "warning",
                    DetectedAt = DateTime.UtcNow
                });
            }

            var retriedItems = queueItems.Where(q => q.RetryCount > 0).ToList();
            var avgRetries = retriedItems.Count > 0 ? retriedItems.Average(q => q.RetryCount) : 0;
            if (avgRetries > 2)
            {
                anomalies.Add(new KRPTAnomaly
                {
                    AnomalyType = "HIGH_RETRY_RATE",
                    Description = $"Average retry count is {avgRetries:F1} for queue items",
                    Severity = "info",
                    DetectedAt = DateTime.UtcNow
                });
            }

            return anomalies;
        }

        private string GenerateReviewNotes(KRPTAnomalyReviewResult result)
        {
            var notes = new List<string>
            {
                $"Total KRPT actions: {result.TotalTriggersCreated + result.TotalEventsGenerated + result.TotalQueueItemsCreated}",
                $"Triggers: {result.TotalTriggersCreated}, Events: {result.TotalEventsGenerated}, Queue Items: {result.TotalQueueItemsCreated}",
                $"Failed events: {result.FailedEventsCount}",
                $"High severity events: {result.HighSeverityEventsCount}",
                $"Anomalies detected: {result.AnomaliesFound}"
            };

            if (result.Anomalies.Any())
            {
                notes.Add("Anomaly details:");
                foreach (var anomaly in result.Anomalies)
                {
                    notes.Add($"  - [{anomaly.Severity.ToUpper()}] {anomaly.AnomalyType}: {anomaly.Description}");
                }
            }

            return string.Join("\n", notes);
        }
    }

    public class SentinelPruneRequest
    {
        public bool DryRun { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
        public string RequestedByRole { get; set; } = string.Empty;
        public bool ReviewKRPTActions { get; set; } = true;
    }

    public class SentinelPruneResult
    {
        public string PruneJobId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool IsDryRun { get; set; }
        public string? Message { get; set; }
        public string? ErrorMessage { get; set; }
        public int TotalOperatorsScanned { get; set; }
        public int UnauthorizedOperatorsFound { get; set; }
        public int OperatorsPruned { get; set; }
        public int ApiKeysRevoked { get; set; }
        public int AccessTokensRevoked { get; set; }
        public int SentinelRolesDisabled { get; set; }
        public List<UnauthorizedOperatorInfo> UnauthorizedOperators { get; set; } = new();
        public List<SentinelPruneAction> PruneActions { get; set; } = new();
        public string RequestedBy { get; set; } = string.Empty;
        public string RequestedByRole { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }

    public class SentinelPrunePreviewResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime PreviewTime { get; set; }
        public int TotalOperators { get; set; }
        public int TotalCanonicalAllowed { get; set; }
        public int TotalUnauthorized { get; set; }
        public int TotalApiKeysToRevoke { get; set; }
        public int TotalAccessTokensToRevoke { get; set; }
        public List<CanonicalOperatorInfo> CanonicalAllowedOperators { get; set; } = new();
        public List<UnauthorizedOperatorInfo> UnauthorizedOperators { get; set; } = new();
    }

    public class CanonicalOperatorInfo
    {
        public string OperatorId { get; set; } = string.Empty;
        public string OperatorName { get; set; } = string.Empty;
        public string? Email { get; set; }
        public string Role { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public string? AuthorizedBy { get; set; }
        public DateTime? AuthorizedAt { get; set; }
    }

    public class UnauthorizedOperatorInfo
    {
        public string OperatorId { get; set; } = string.Empty;
        public string OperatorName { get; set; } = string.Empty;
        public string? Email { get; set; }
        public string Role { get; set; } = string.Empty;
        public string? OperatorType { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? LastActivityAt { get; set; }
        public bool HasApiKey { get; set; }
        public bool HasAccessToken { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class SentinelPruneAction
    {
        public string OperatorId { get; set; } = string.Empty;
        public string OperatorName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public bool ApiKeyRevoked { get; set; }
        public bool AccessTokenRevoked { get; set; }
        public bool SentinelRoleDisabled { get; set; }
        public int KRPTActionsReviewed { get; set; }
        public int KRPTAnomaliesFound { get; set; }
        public string? KRPTReviewNotes { get; set; }
        public string? AuditRecordId { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class KRPTAnomalyReviewResult
    {
        public string OperatorId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime ReviewTime { get; set; }
        public int TotalTriggersCreated { get; set; }
        public int TotalEventsGenerated { get; set; }
        public int TotalQueueItemsCreated { get; set; }
        public int FailedEventsCount { get; set; }
        public int HighSeverityEventsCount { get; set; }
        public int AnomaliesFound { get; set; }
        public List<KRPTAnomaly> Anomalies { get; set; } = new();
        public string? ReviewNotes { get; set; }
    }

    public class KRPTAnomaly
    {
        public string AnomalyType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = "info";
        public DateTime DetectedAt { get; set; }
    }
}
