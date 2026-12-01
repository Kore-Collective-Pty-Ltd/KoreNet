using System.Text.Json.Serialization;
using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Universal Microsoft 365 approval engine. Owns durable workflow state for
/// sequential, parallel, four-eyes, multi-stage, delegated, conditional and
/// governed-domain approvals. Decisions are recorded only through the
/// authenticated Teams invoke path — no approval may complete because an
/// agent merely generated a response.
/// </summary>
public interface IM365ApprovalService
{
    /// <summary>
    /// Creates (or idempotently replays) an approval request, persists stages,
    /// activates the first stage(s) and posts actionable Teams cards.
    /// </summary>
    Task<M365ApprovalRequestDto> CreateAsync(
        M365ApprovalRequestSpec spec,
        CancellationToken cancellationToken = default);

    /// <summary>Gets a request by id or reference.</summary>
    Task<M365ApprovalRequestDto?> GetAsync(
        string idOrReference,
        CancellationToken cancellationToken = default);

    /// <summary>Lists pending requests (optionally filtered by environment).</summary>
    Task<IReadOnlyList<M365ApprovalRequestDto>> ListPendingAsync(
        string? environment = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Records an authenticated approver decision (1=approve, 2=reject,
    /// 3=request-changes). Enforces assignment, delegation, separation of
    /// duties, four-eyes, idempotent replay and expiry. Activates the next
    /// stage and returns any new card deliveries; on final approval issues a
    /// verifiable resume token.
    /// </summary>
    Task<M365ApprovalDecisionResult> RecordDecisionAsync(
        Guid requestId,
        string actorAadId,
        string actorDisplayName,
        int decision,
        string? comment,
        Guid correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Delegates a listed approver's authority to an authorised delegate.
    /// </summary>
    Task<M365ApprovalRequestDto> DelegateAsync(
        string idOrReference,
        string approverAadId,
        string delegateAadId,
        string delegateDisplayName,
        string actorAadId,
        CancellationToken cancellationToken = default);

    /// <summary>Revokes a pending request (requester or agent authority).</summary>
    Task<M365ApprovalRequestDto> RevokeAsync(
        string idOrReference,
        string actorAadId,
        string reason,
        CancellationToken cancellationToken = default);

    /// <summary>Cancels a pending request.</summary>
    Task<M365ApprovalRequestDto> CancelAsync(
        string idOrReference,
        string actorAadId,
        string reason,
        CancellationToken cancellationToken = default);

    /// <summary>Expires pending requests past their deadline. Returns count expired.</summary>
    Task<int> SweepExpiredAsync(CancellationToken cancellationToken = default);

    /// <summary>Returns the hash-chained audit trail for a request.</summary>
    Task<IReadOnlyList<M365ApprovalAuditEventDto>> GetAuditAsync(
        string idOrReference,
        CancellationToken cancellationToken = default);

    /// <summary>Verifies the audit hash chain integrity for a request.</summary>
    Task<bool> VerifyAuditChainAsync(
        string idOrReference,
        CancellationToken cancellationToken = default);
}

/// <summary>A single verifiable audit event.</summary>
public sealed class M365ApprovalAuditEventDto
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    [JsonPropertyName("sequence")]
    public long Sequence { get; set; }

    [JsonPropertyName("eventType")]
    public string EventType { get; set; } = string.Empty;

    [JsonPropertyName("actorAadId")]
    public string? ActorAadId { get; set; }

    [JsonPropertyName("payloadJson")]
    public string? PayloadJson { get; set; }

    [JsonPropertyName("prevHash")]
    public string PrevHash { get; set; } = string.Empty;

    [JsonPropertyName("eventHash")]
    public string EventHash { get; set; } = string.Empty;

    [JsonPropertyName("timestampUtc")]
    public DateTime TimestampUtc { get; set; }

    [JsonPropertyName("correlationId")]
    public Guid? CorrelationId { get; set; }
}
