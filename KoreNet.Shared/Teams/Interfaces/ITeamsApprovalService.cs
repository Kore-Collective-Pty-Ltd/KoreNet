using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for Teams approval service.
/// Manages dual-control approval workflows for Treasury and Compliance.
/// </summary>
public interface ITeamsApprovalService
{
    /// <summary>
    /// Creates a new approval request for a case.
    /// </summary>
    Task<TeamsApprovalDto> CreateApprovalAsync(
        Guid caseId,
        string actionName,
        string requestedByAadId,
        string requestedByDisplayName,
        Guid correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets an approval by ID.
    /// </summary>
    Task<TeamsApprovalDto?> GetApprovalAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets the pending approval for a case.
    /// </summary>
    Task<TeamsApprovalDto?> GetApprovalByCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Records an approval decision from an approver.
    /// </summary>
    Task<TeamsApprovalDecisionDto> RecordDecisionAsync(
        Guid approvalId,
        string actorAadId,
        string actorDisplayName,
        string actorGroup,
        int decision,
        string? reason = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets decisions for an approval.
    /// </summary>
    Task<IReadOnlyList<TeamsApprovalDecisionDto>> GetDecisionsAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Checks if approval is approved.
    /// </summary>
    Task<bool> IsApprovedAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Checks if approval is rejected.
    /// </summary>
    Task<bool> IsRejectedAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Checks if approval is pending.
    /// </summary>
    Task<bool> IsPendingAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Checks if actor has voted on approval.
    /// </summary>
    Task<bool> HasActorVotedAsync(
        Guid approvalId,
        string actorAadId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Checks if group has voted on approval.
    /// </summary>
    Task<bool> HasGroupVotedAsync(
        Guid approvalId,
        string groupName,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Cancels an approval.
    /// </summary>
    Task<TeamsApprovalDto> CancelApprovalAsync(
        Guid approvalId,
        string cancelledByAadId,
        string reason,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Expires an approval.
    /// </summary>
    Task<TeamsApprovalDto> ExpireApprovalAsync(
        Guid approvalId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets all pending approvals.
    /// </summary>
    Task<IReadOnlyList<TeamsApprovalDto>> GetPendingApprovalsAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Computes action hash for verification.
    /// </summary>
    string ComputeActionHash(Guid caseId, string actionName, Guid correlationId);

    /// <summary>
    /// Validates action hash.
    /// </summary>
    bool ValidateActionHash(Guid caseId, string actionName, Guid correlationId, string providedHash);
}

/// <summary>
/// Alias for backward compatibility.
/// </summary>
public interface IApprovalService : ITeamsApprovalService
{
    Task<TeamsApprovalDto> CreateR1ActivationApprovalAsync(Guid caseId, string requestedByAadId,
        string requestedByDisplayName, Guid correlationId, System.Text.Json.JsonElement parameters,
        CancellationToken cancellationToken = default);
}
