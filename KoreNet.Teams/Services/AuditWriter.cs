using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Text.Json;
using System.Security.Cryptography;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of audit writer for Teams integration.
/// Records all actions to TeamsAuditLog for compliance and traceability.
/// </summary>
public sealed class AuditWriter : IAuditWriter
{
    private readonly TeamsOptions _options;
    private readonly ILogger<AuditWriter> _logger;

    // In-memory storage for audit logs (in production, use database)
    private readonly List<TeamsAuditLogDto> _auditLogs = new();
    private readonly object _lock = new();

    public AuditWriter(
        IOptions<TeamsOptions> options,
        ILogger<AuditWriter> logger)
    {
        _options = options.Value;
        _logger = logger;
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteAsync(
        Guid? caseId,
        string actorAadId,
        string actorDisplayName,
        string actorRole,
        string action,
        string actionCategory,
        object? payload,
        object? response,
        Guid correlationId,
        bool success,
        string? error = null,
        string? errorCode = null,
        long? durationMs = null,
        string? sourceIp = null,
        string? userAgent = null,
        string? teamsChannelId = null,
        string? teamsMessageId = null,
        CancellationToken cancellationToken = default)
    {
        var auditLog = new TeamsAuditLogDto
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            CaseId = caseId,
            ActorAadId = actorAadId,
            ActorDisplayName = actorDisplayName,
            ActorRole = actorRole,
            Action = action,
            ActionCategory = actionCategory,
            PayloadJson = payload != null ? JsonSerializer.Serialize(payload) : null,
            ResponseJson = response != null ? JsonSerializer.Serialize(response) : null,
            CorrelationId = correlationId,
            Success = success,
            Error = error,
            ErrorCode = errorCode,
            DurationMs = durationMs,
            SourceIp = sourceIp,
            UserAgent = userAgent,
            TeamsChannelId = teamsChannelId,
            TeamsMessageId = teamsMessageId,
            Timestamp = DateTime.UtcNow
        };

        lock (_lock)
        {
            _auditLogs.Add(auditLog);
        }

        if (success)
        {
            _logger.LogInformation(
                "Audit: {Action} by {Actor} ({Role}) for case {CaseId} - SUCCESS [Correlation: {CorrelationId}]",
                action, actorDisplayName, actorRole, caseId, correlationId);
        }
        else
        {
            _logger.LogWarning(
                "Audit: {Action} by {Actor} ({Role}) for case {CaseId} - FAILED: {Error} [Correlation: {CorrelationId}]",
                action, actorDisplayName, actorRole, caseId, error, correlationId);
        }

        return Task.FromResult(auditLog); // Production: sync result wrapped
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteCaseActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string actorRole,
        string action,
        object? payload,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        return WriteAsync(
            caseId,
            actorAadId,
            actorDisplayName,
            actorRole,
            action,
            "CASE",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteApprovalActionAsync(
        Guid caseId,
        Guid approvalId,
        string actorAadId,
        string actorDisplayName,
        string actorRole,
        string action,
        int decision,
        string? reason,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            ApprovalId = approvalId,
            Decision = decision,
            DecisionString = decision == 1 ? "APPROVE" : "REJECT",
            Reason = reason
        };

        return WriteAsync(
            caseId,
            actorAadId,
            actorDisplayName,
            actorRole,
            action,
            "APPROVAL",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteExecutionActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string action,
        string actionHash,
        bool lickVerified,
        string? lickError,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            ActionHash = actionHash,
            LickVerified = lickVerified,
            LickError = lickError
        };

        return WriteAsync(
            caseId,
            actorAadId,
            actorDisplayName,
            "SENTINEL_EXECUTOR",
            action,
            "EXECUTION",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteTraceActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        Guid? koreId,
        Guid? uetr,
        string? trn,
        Guid correlationId,
        bool success,
        string? packUrl = null,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            KoreId = koreId,
            Uetr = uetr,
            Trn = trn,
            PackUrl = packUrl
        };

        return WriteAsync(
            caseId,
            actorAadId,
            actorDisplayName,
            "OPERATOR",
            "TRACE",
            "TRACE",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteEscalationActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string bank,
        string targetChannel,
        Guid correlationId,
        bool success,
        string? packUrl = null,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            Bank = bank,
            TargetChannel = targetChannel,
            PackUrl = packUrl
        };

        return WriteAsync(
            caseId,
            actorAadId,
            actorDisplayName,
            "OPERATOR",
            "ESCALATE",
            "ESCALATION",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteMessageActionAsync(
        Guid? caseId,
        string teamsChannelId,
        string teamsMessageId,
        string messageType,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        return WriteAsync(
            caseId,
            "SYSTEM",
            "System",
            "SYSTEM",
            $"MESSAGE_{messageType.ToUpperInvariant()}",
            "MESSAGE",
            new { MessageType = messageType },
            null,
            correlationId,
            success,
            error,
            teamsChannelId: teamsChannelId,
            teamsMessageId: teamsMessageId,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteCardActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string cardAction,
        string cardToken,
        bool tokenValid,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            CardAction = cardAction,
            CardTokenPrefix = cardToken.Length > 16 ? cardToken.Substring(0, 16) + "..." : cardToken,
            TokenValid = tokenValid
        };

        return WriteAsync(
            caseId,
            actorAadId,
            actorDisplayName,
            "USER",
            $"CARD_{cardAction.ToUpperInvariant()}",
            "CARD",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteRbacActionAsync(
        string actorAadId,
        string actorDisplayName,
        string requiredRole,
        bool authorized,
        string endpoint,
        Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        var payload = new
        {
            RequiredRole = requiredRole,
            Authorized = authorized,
            Endpoint = endpoint
        };

        return WriteAsync(
            null,
            actorAadId,
            actorDisplayName,
            "USER",
            "RBAC_CHECK",
            "RBAC",
            payload,
            null,
            correlationId,
            authorized,
            authorized ? null : "Authorization denied",
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<TeamsAuditLogDto> WriteSystemActionAsync(
        string action,
        object? payload,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default)
    {
        return WriteAsync(
            null,
            "SYSTEM",
            "System",
            "SYSTEM",
            action,
            "SYSTEM",
            payload,
            null,
            correlationId,
            success,
            error,
            cancellationToken: cancellationToken);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default)
    {
        lock (_lock)
        {
            var logs = _auditLogs.Where(l => l.CaseId == caseId).OrderByDescending(l => l.Timestamp).ToList();
            return Task.FromResult<IReadOnlyList<TeamsAuditLogDto>>(logs.AsReadOnly());
        }
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByCorrelationAsync(
        Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        lock (_lock)
        {
            var logs = _auditLogs.Where(l => l.CorrelationId == correlationId).OrderByDescending(l => l.Timestamp).ToList();
            return Task.FromResult<IReadOnlyList<TeamsAuditLogDto>>(logs.AsReadOnly());
        }
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByActorAsync(
        string actorAadId,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        lock (_lock)
        {
            var query = _auditLogs.Where(l => l.ActorAadId == actorAadId);

            if (from.HasValue)
                query = query.Where(l => l.Timestamp >= from.Value);

            if (to.HasValue)
                query = query.Where(l => l.Timestamp <= to.Value);

            var logs = query.OrderByDescending(l => l.Timestamp).ToList();
            return Task.FromResult<IReadOnlyList<TeamsAuditLogDto>>(logs.AsReadOnly());
        }
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByActionAsync(
        string action,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        lock (_lock)
        {
            var query = _auditLogs.Where(l => l.Action == action);

            if (from.HasValue)
                query = query.Where(l => l.Timestamp >= from.Value);

            if (to.HasValue)
                query = query.Where(l => l.Timestamp <= to.Value);

            var logs = query.OrderByDescending(l => l.Timestamp).ToList();
            return Task.FromResult<IReadOnlyList<TeamsAuditLogDto>>(logs.AsReadOnly());
        }
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetFailedActionsAsync(
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        lock (_lock)
        {
            var query = _auditLogs.Where(l => !l.Success);

            if (from.HasValue)
                query = query.Where(l => l.Timestamp >= from.Value);

            if (to.HasValue)
                query = query.Where(l => l.Timestamp <= to.Value);

            var logs = query.OrderByDescending(l => l.Timestamp).ToList();
            return Task.FromResult<IReadOnlyList<TeamsAuditLogDto>>(logs.AsReadOnly());
        }
    }
}
