using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for Teams audit log writing.
/// Records all actions for compliance and debugging.
/// </summary>
public interface IAuditWriter
{
    /// <summary>
    /// Writes a comprehensive audit log entry.
    /// </summary>
    Task<TeamsAuditLogDto> WriteAsync(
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
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for a case action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteCaseActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string actorRole,
        string action,
        object? payload,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for an approval action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteApprovalActionAsync(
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
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for an execution action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteExecutionActionAsync(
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
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for a trace action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteTraceActionAsync(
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
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for an escalation action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteEscalationActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string bank,
        string targetChannel,
        Guid correlationId,
        bool success,
        string? packUrl = null,
        string? error = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for a Teams message action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteMessageActionAsync(
        Guid? caseId,
        string teamsChannelId,
        string teamsMessageId,
        string messageType,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for a card action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteCardActionAsync(
        Guid caseId,
        string actorAadId,
        string actorDisplayName,
        string cardAction,
        string cardToken,
        bool tokenValid,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for an RBAC check.
    /// </summary>
    Task<TeamsAuditLogDto> WriteRbacActionAsync(
        string actorAadId,
        string actorDisplayName,
        string requiredRole,
        bool authorized,
        string endpoint,
        Guid correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Writes an audit log entry for a system action.
    /// </summary>
    Task<TeamsAuditLogDto> WriteSystemActionAsync(
        string action,
        object? payload,
        Guid correlationId,
        bool success,
        string? error = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets audit logs for a case.
    /// </summary>
    Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets audit logs by correlation ID.
    /// </summary>
    Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByCorrelationAsync(
        Guid correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets audit logs by actor.
    /// </summary>
    Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByActorAsync(
        string actorAadId,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets audit logs by action type.
    /// </summary>
    Task<IReadOnlyList<TeamsAuditLogDto>> GetAuditLogsByActionAsync(
        string action,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets failed actions.
    /// </summary>
    Task<IReadOnlyList<TeamsAuditLogDto>> GetFailedActionsAsync(
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default);
}
