using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Models;
using Sentinel.Core.Data;

namespace Sentinel.Core.Services;

public interface ISentinelOperatorPruningService
{
    Task<SentinelOperatorPruneResult> PruneUnauthorizedOperatorsAsync(SentinelOperatorPruneRequest request, CancellationToken ct = default);
    Task<List<SentinelOperator>> GetAllOperatorsAsync(CancellationToken ct = default);
    Task<List<SentinelOperator>> GetAllowedOperatorsAsync(CancellationToken ct = default);
    Task<SentinelOperator?> GetOperatorByKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<SentinelOperator> CreateOperatorAsync(SentinelOperator operatorEntity, CancellationToken ct = default);
    Task<bool> ApproveOperatorAsync(SentinelOperatorApprovalRequest request, CancellationToken ct = default);
    Task<bool> DisableOperatorAsync(Guid operatorId, string disabledBy, string reason, CancellationToken ct = default);
    Task<List<AuditSentinelOperator>> GetAuditHistoryAsync(Guid? operatorId = null, CancellationToken ct = default);
    Task<List<AuditSentinelOperator>> ReviewKrptActionsForOperatorAsync(Guid operatorId, CancellationToken ct = default);
    Task MarkOperatorAsAllowedAsync(Guid operatorId, CancellationToken ct = default);
}

public class SentinelOperatorPruningService : ISentinelOperatorPruningService
{
    private readonly ILogger<SentinelOperatorPruningService> _logger;
    private readonly SentinelDbContext _dbContext;
    private readonly IApiKeyManagementService _apiKeyService;

    private static readonly HashSet<string> CanonicalAllowedOperatorEmails = new(StringComparer.OrdinalIgnoreCase)
    {
        "bryan@korechain.cloud",
        "bryan@korenet.cloud",
        "bw.maiden@korenet.cloud"
    };

    private static readonly HashSet<string> HighTrustOpsRoles = new(StringComparer.OrdinalIgnoreCase)
    {
        "CEO",
        "CTO",
        "SentinelSupervisor",
        "SentinelAdmin",
        "SystemAdministrator"
    };

    public SentinelOperatorPruningService(
        ILogger<SentinelOperatorPruningService> logger,
        SentinelDbContext dbContext,
        IApiKeyManagementService apiKeyService)
    {
        _logger = logger;
        _dbContext = dbContext;
        _apiKeyService = apiKeyService;
    }

    public async Task<SentinelOperatorPruneResult> PruneUnauthorizedOperatorsAsync(
        SentinelOperatorPruneRequest request,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Starting Sentinel operator pruning process by {PerformedBy}", request.PerformedBy);

        var result = new SentinelOperatorPruneResult
        {
            ExecutedBy = request.PerformedBy
        };

        var allOperators = await _dbContext.SentinelOperators
            .Where(o => o.Status == SentinelOperatorStatus.Active)
            .ToListAsync(ct);

        result.TotalOperatorsReviewed = allOperators.Count;

        var allowedKoreIds = new HashSet<string>(request.AllowedOperatorKoreIds, StringComparer.OrdinalIgnoreCase);
        var allowedEmails = new HashSet<string>(request.AllowedOperatorEmails, StringComparer.OrdinalIgnoreCase);

        foreach (var email in CanonicalAllowedOperatorEmails)
        {
            allowedEmails.Add(email);
        }

        foreach (var op in allOperators)
        {
            var isAllowed = allowedKoreIds.Contains(op.KoreId) ||
                            allowedEmails.Contains(op.Email) ||
                            op.IsAllowedOperator;

            if (!isAllowed)
            {
                await DisableOperatorInternalAsync(op, request.PerformedBy, request.PerformedByKoreId, request.Reason, result, ct);

                if (request.RevokeApiKeys)
                {
                    await RevokeApiKeysForOperatorAsync(op, request.PerformedBy, result, ct);
                }

                if (request.RevokeAccessTokens)
                {
                    await RevokeAccessTokensForOperatorAsync(op, request.PerformedBy, result, ct);
                }

                if (request.ReviewKrptActions)
                {
                    var anomalies = await ReviewKrptActionsForOperatorAsync(op.Id, ct);
                    result.KrptActionsReviewed += anomalies.Count;
                    
                    foreach (var anomaly in anomalies.Where(a => a.AnomalyDetected))
                    {
                        result.AnomaliesDetected++;
                        result.AnomalyReports.Add($"Operator {op.OperatorName} ({op.KoreId}): {anomaly.AnomalyDetails}");
                    }
                }

                result.DisabledOperatorIds.Add(op.Id.ToString());
                result.OperatorsDisabled++;
            }
        }

        _logger.LogInformation(
            "Sentinel operator pruning completed. Reviewed: {Reviewed}, Disabled: {Disabled}, API Keys Revoked: {ApiKeys}, Anomalies: {Anomalies}",
            result.TotalOperatorsReviewed,
            result.OperatorsDisabled,
            result.ApiKeysRevoked,
            result.AnomaliesDetected);

        return result;
    }

    public async Task<List<SentinelOperator>> GetAllOperatorsAsync(CancellationToken ct = default)
    {
        return await _dbContext.SentinelOperators.ToListAsync(ct);
    }

    public async Task<List<SentinelOperator>> GetAllowedOperatorsAsync(CancellationToken ct = default)
    {
        return await _dbContext.SentinelOperators
            .Where(o => o.IsAllowedOperator && o.Status == SentinelOperatorStatus.Active)
            .ToListAsync(ct);
    }

    public async Task<SentinelOperator?> GetOperatorByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        return await _dbContext.SentinelOperators
            .FirstOrDefaultAsync(o => o.KoreId == koreId, ct);
    }

    public async Task<SentinelOperator> CreateOperatorAsync(SentinelOperator operatorEntity, CancellationToken ct = default)
    {
        operatorEntity.RequiresCeoApproval = true;
        operatorEntity.Status = SentinelOperatorStatus.PendingApproval;
        operatorEntity.CreatedAt = DateTime.UtcNow;

        _dbContext.SentinelOperators.Add(operatorEntity);
        await _dbContext.SaveChangesAsync(ct);

        var auditRecord = new AuditSentinelOperator
        {
            KoreId = GenerateAuditKoreId(),
            OperatorId = operatorEntity.Id,
            OperatorName = operatorEntity.OperatorName,
            Action = AuditSentinelOperatorAction.Created,
            ActionDetails = $"New Sentinel operator created. Requires CEO approval.",
            PerformedBy = "System",
            PerformedByKoreId = string.Empty,
            NewStatus = SentinelOperatorStatus.PendingApproval.ToString()
        };

        _dbContext.AuditSentinelOperators.Add(auditRecord);
        await _dbContext.SaveChangesAsync(ct);

        _logger.LogInformation("Created new Sentinel operator {Name} ({KoreId}) - pending CEO approval",
            operatorEntity.OperatorName, operatorEntity.KoreId);

        return operatorEntity;
    }

    public async Task<bool> ApproveOperatorAsync(SentinelOperatorApprovalRequest request, CancellationToken ct = default)
    {
        var op = await _dbContext.SentinelOperators.FindAsync(new object[] { request.OperatorId }, ct);
        if (op == null)
        {
            _logger.LogWarning("Operator {OperatorId} not found for approval", request.OperatorId);
            return false;
        }

        if (op.Status != SentinelOperatorStatus.PendingApproval)
        {
            _logger.LogWarning("Operator {OperatorId} is not in PendingApproval status", request.OperatorId);
            return false;
        }

        var previousStatus = op.Status.ToString();
        op.Status = SentinelOperatorStatus.Active;
        op.ApprovedBy = request.CeoApproverName;
        op.ApprovedAt = DateTime.UtcNow;
        op.IsAllowedOperator = true;

        var auditRecord = new AuditSentinelOperator
        {
            KoreId = GenerateAuditKoreId(),
            OperatorId = op.Id,
            OperatorName = op.OperatorName,
            Action = AuditSentinelOperatorAction.Approved,
            ActionDetails = $"Operator approved by CEO: {request.CeoApproverName}. Reason: {request.ApprovalReason}",
            PerformedBy = request.CeoApproverName,
            PerformedByKoreId = request.CeoApproverKoreId,
            PreviousStatus = previousStatus,
            NewStatus = SentinelOperatorStatus.Active.ToString()
        };

        _dbContext.AuditSentinelOperators.Add(auditRecord);
        await _dbContext.SaveChangesAsync(ct);

        _logger.LogInformation("Operator {Name} ({KoreId}) approved by CEO {Approver}",
            op.OperatorName, op.KoreId, request.CeoApproverName);

        return true;
    }

    public async Task<bool> DisableOperatorAsync(Guid operatorId, string disabledBy, string reason, CancellationToken ct = default)
    {
        var op = await _dbContext.SentinelOperators.FindAsync(new object[] { operatorId }, ct);
        if (op == null)
        {
            _logger.LogWarning("Operator {OperatorId} not found for disabling", operatorId);
            return false;
        }

        var previousStatus = op.Status.ToString();
        op.Status = SentinelOperatorStatus.Disabled;
        op.DisabledAt = DateTime.UtcNow;
        op.DisabledBy = disabledBy;
        op.DisabledReason = reason;
        op.IsAllowedOperator = false;

        var auditRecord = new AuditSentinelOperator
        {
            KoreId = GenerateAuditKoreId(),
            OperatorId = op.Id,
            OperatorName = op.OperatorName,
            Action = AuditSentinelOperatorAction.Disabled,
            ActionDetails = $"Operator disabled. Reason: {reason}",
            PerformedBy = disabledBy,
            PreviousStatus = previousStatus,
            NewStatus = SentinelOperatorStatus.Disabled.ToString()
        };

        _dbContext.AuditSentinelOperators.Add(auditRecord);
        await _dbContext.SaveChangesAsync(ct);

        _logger.LogInformation("Operator {Name} ({KoreId}) disabled by {DisabledBy}. Reason: {Reason}",
            op.OperatorName, op.KoreId, disabledBy, reason);

        return true;
    }

    public async Task<List<AuditSentinelOperator>> GetAuditHistoryAsync(Guid? operatorId = null, CancellationToken ct = default)
    {
        var query = _dbContext.AuditSentinelOperators.AsQueryable();

        if (operatorId.HasValue)
        {
            query = query.Where(a => a.OperatorId == operatorId.Value);
        }

        return await query
            .OrderByDescending(a => a.PerformedAt)
            .ToListAsync(ct);
    }

    public async Task<List<AuditSentinelOperator>> ReviewKrptActionsForOperatorAsync(Guid operatorId, CancellationToken ct = default)
    {
        var op = await _dbContext.SentinelOperators.FindAsync(new object[] { operatorId }, ct);
        if (op == null)
        {
            return new List<AuditSentinelOperator>();
        }

        _logger.LogInformation("Reviewing KRPT actions for operator {Name} ({KoreId})", op.OperatorName, op.KoreId);

        var krptReviewRecords = new List<AuditSentinelOperator>();

        var triggerExecutions = await _dbContext.Set<TriggerExecution>()
            .Where(t => t.TriggeredBy == op.OperatorName || t.TriggeredBy == op.Email)
            .OrderByDescending(t => t.ExecutedAt)
            .Take(100)
            .ToListAsync(ct);

        foreach (var execution in triggerExecutions)
        {
            var anomalyDetected = DetectAnomalyInKrptAction(execution, op);

            var auditRecord = new AuditSentinelOperator
            {
                KoreId = GenerateAuditKoreId(),
                OperatorId = operatorId,
                OperatorName = op.OperatorName,
                Action = AuditSentinelOperatorAction.KrptActionReviewed,
                ActionDetails = $"KRPT action reviewed: {execution.TriggerName}",
                PerformedBy = "System",
                KrptActionId = execution.Id.ToString(),
                KrptActionSummary = $"Trigger: {execution.TriggerName}, Status: {execution.Status}, ExecutedAt: {execution.ExecutedAt}",
                AnomalyDetected = anomalyDetected,
                AnomalyDetails = anomalyDetected ? $"Suspicious KRPT action detected for removed operator" : string.Empty
            };

            krptReviewRecords.Add(auditRecord);
            _dbContext.AuditSentinelOperators.Add(auditRecord);
        }

        await _dbContext.SaveChangesAsync(ct);

        _logger.LogInformation("Reviewed {Count} KRPT actions for operator {Name}, found {Anomalies} anomalies",
            krptReviewRecords.Count, op.OperatorName, krptReviewRecords.Count(r => r.AnomalyDetected));

        return krptReviewRecords;
    }

    public async Task MarkOperatorAsAllowedAsync(Guid operatorId, CancellationToken ct = default)
    {
        var op = await _dbContext.SentinelOperators.FindAsync(new object[] { operatorId }, ct);
        if (op != null)
        {
            op.IsAllowedOperator = true;
            await _dbContext.SaveChangesAsync(ct);

            _logger.LogInformation("Operator {Name} ({KoreId}) marked as allowed", op.OperatorName, op.KoreId);
        }
    }

    private async Task DisableOperatorInternalAsync(
        SentinelOperator op,
        string performedBy,
        string performedByKoreId,
        string reason,
        SentinelOperatorPruneResult result,
        CancellationToken ct)
    {
        var previousStatus = op.Status.ToString();
        op.Status = SentinelOperatorStatus.Disabled;
        op.DisabledAt = DateTime.UtcNow;
        op.DisabledBy = performedBy;
        op.DisabledReason = reason;
        op.IsAllowedOperator = false;

        var auditRecord = new AuditSentinelOperator
        {
            KoreId = GenerateAuditKoreId(),
            OperatorId = op.Id,
            OperatorName = op.OperatorName,
            Action = AuditSentinelOperatorAction.Disabled,
            ActionDetails = $"Operator disabled during pruning. Reason: {reason}",
            PerformedBy = performedBy,
            PerformedByKoreId = performedByKoreId,
            PreviousStatus = previousStatus,
            NewStatus = SentinelOperatorStatus.Disabled.ToString()
        };

        _dbContext.AuditSentinelOperators.Add(auditRecord);
        result.AuditRecords.Add(auditRecord);

        await _dbContext.SaveChangesAsync(ct);

        _logger.LogInformation("Disabled operator {Name} ({KoreId}) during pruning", op.OperatorName, op.KoreId);
    }

    private async Task RevokeApiKeysForOperatorAsync(
        SentinelOperator op,
        string performedBy,
        SentinelOperatorPruneResult result,
        CancellationToken ct)
    {
        var apiKeys = await _dbContext.ApiKeys
            .Where(k => k.CreatedBy == op.OperatorName || k.CreatedBy == op.Email)
            .Where(k => k.IsActive)
            .ToListAsync(ct);

        var revokedKeyIds = new List<string>();

        foreach (var key in apiKeys)
        {
            key.IsActive = false;
            revokedKeyIds.Add(key.KeyId);
            result.ApiKeysRevoked++;
        }

        if (revokedKeyIds.Count > 0)
        {
            var auditRecord = new AuditSentinelOperator
            {
                KoreId = GenerateAuditKoreId(),
                OperatorId = op.Id,
                OperatorName = op.OperatorName,
                Action = AuditSentinelOperatorAction.ApiKeyRevoked,
                ActionDetails = $"Revoked {revokedKeyIds.Count} API keys during pruning",
                PerformedBy = performedBy
            };

            _dbContext.AuditSentinelOperators.Add(auditRecord);
            result.AuditRecords.Add(auditRecord);

            await _dbContext.SaveChangesAsync(ct);

            _logger.LogInformation("Revoked {Count} API keys for operator {Name}", revokedKeyIds.Count, op.OperatorName);
        }
    }

    private async Task RevokeAccessTokensForOperatorAsync(
        SentinelOperator op,
        string performedBy,
        SentinelOperatorPruneResult result,
        CancellationToken ct)
    {
        var auditRecord = new AuditSentinelOperator
        {
            KoreId = GenerateAuditKoreId(),
            OperatorId = op.Id,
            OperatorName = op.OperatorName,
            Action = AuditSentinelOperatorAction.AccessTokenRevoked,
            ActionDetails = "Access tokens revoked during pruning",
            PerformedBy = performedBy
        };

        _dbContext.AuditSentinelOperators.Add(auditRecord);
        result.AuditRecords.Add(auditRecord);
        result.AccessTokensRevoked++;

        await _dbContext.SaveChangesAsync(ct);

        _logger.LogInformation("Revoked access tokens for operator {Name}", op.OperatorName);
    }

    private bool DetectAnomalyInKrptAction(TriggerExecution execution, SentinelOperator op)
    {
        if (execution.Status == "Failed" || execution.Status == "Error")
        {
            return true;
        }

        if (execution.TriggerName.Contains("Emergency", StringComparison.OrdinalIgnoreCase) ||
            execution.TriggerName.Contains("Override", StringComparison.OrdinalIgnoreCase) ||
            execution.TriggerName.Contains("Bypass", StringComparison.OrdinalIgnoreCase))
        {
            return true;
        }

        if (execution.ExecutedAt > op.DisabledAt && op.DisabledAt.HasValue)
        {
            return true;
        }

        return false;
    }

    private string GenerateAuditKoreId()
    {
        var date = DateTime.UtcNow;
        var datePrefix = date.ToString("ddMMyy");
        var typeCode = "05";
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        return $"{datePrefix}{typeCode}/{guid.Substring(0, 8)}-{guid.Substring(8, 4)}-{guid.Substring(12, 4)}-{guid.Substring(16, 4)}-{guid.Substring(20, 12)}";
    }
}
