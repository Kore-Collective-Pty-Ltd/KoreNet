using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Text.Json;
using System.Security.Cryptography;
using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of audit writer for Teams integration.
/// Records all actions to TeamsAuditLog for compliance and traceability.
/// </summary>
public sealed class AuditWriter : IAuditWriter
{
    private static readonly JsonSerializerOptions MappingOptions = new() { PropertyNameCaseInsensitive = true };
    private readonly TeamsOptions _options;
    private readonly ILogger<AuditWriter> _logger;

    private readonly FabricDbContext _database;

    public AuditWriter(
        IOptions<TeamsOptions> options,
        ILogger<AuditWriter> logger,
        FabricDbContext database)
    {
        _options = options.Value;
        _logger = logger;
        _database = database;
    }

    /// <inheritdoc />
    public async Task<TeamsAuditLogDto> WriteAsync(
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
        if (correlationId == Guid.Empty) throw new ArgumentException("Audit correlation ID is required", nameof(correlationId));
        if (durationMs is < 0 or > int.MaxValue) throw new ArgumentOutOfRangeException(nameof(durationMs));
        var auditLog = new TeamsAuditLogDto
        {
            Id = Guid.NewGuid(),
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

        var entity = JsonSerializer.Deserialize<TeamsAuditLogEntity>(JsonSerializer.Serialize(auditLog), MappingOptions)
            ?? throw new InvalidOperationException("Audit mapping failed");
        if (caseId.HasValue && !await _database.TeamsCases.AnyAsync(entry => entry.Id == caseId.Value, cancellationToken))
            entity.CaseId = null;
        _database.TeamsAuditLogs.Add(entity);
        await _database.SaveChangesAsync(cancellationToken);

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

        return auditLog;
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
            CardTokenSha256 = Convert.ToHexString(SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(cardToken))).ToLowerInvariant(),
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
        return ReadAsync(_database.TeamsAuditLogs.Where(entry => entry.CaseId == caseId), null, null, cancellationToken);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByCorrelationAsync(
        Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        return ReadAsync(_database.TeamsAuditLogs.Where(entry => entry.CorrelationId == correlationId), null, null, cancellationToken);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByActorAsync(
        string actorAadId,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        return ReadAsync(_database.TeamsAuditLogs.Where(entry => entry.ActorAadId == actorAadId), from, to, cancellationToken);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByActionAsync(
        string action,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        return ReadAsync(_database.TeamsAuditLogs.Where(entry => entry.Action == action), from, to, cancellationToken);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<TeamsAuditLogDto>> GetFailedActionsAsync(
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default)
    {
        return ReadAsync(_database.TeamsAuditLogs.Where(entry => !entry.Success), from, to, cancellationToken);
    }

    private static async Task<IReadOnlyList<TeamsAuditLogDto>> ReadAsync(IQueryable<TeamsAuditLogEntity> query,
        DateTime? from, DateTime? to, CancellationToken cancellationToken)
    {
        if (from.HasValue) query = query.Where(entry => entry.Timestamp >= from.Value);
        if (to.HasValue) query = query.Where(entry => entry.Timestamp <= to.Value);
        var entries = await query.AsNoTracking().OrderByDescending(entry => entry.Timestamp).ThenBy(entry => entry.Id)
            .ToListAsync(cancellationToken);
        return entries.Select(entry => JsonSerializer.Deserialize<TeamsAuditLogDto>(JsonSerializer.Serialize(entry), MappingOptions)
            ?? throw new InvalidOperationException("Audit mapping failed")).ToArray();
    }
}
