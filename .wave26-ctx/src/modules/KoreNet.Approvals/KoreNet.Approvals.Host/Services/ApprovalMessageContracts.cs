using KoreNet.Approvals.Core.Enums;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Message action verbs carried in <c>EventEnvelope.Type</c> on the
/// <c>korenet-approvals</c> topic. Matching is case-insensitive.
/// </summary>
public static class ApprovalMessageTypes
{
    public const string Request = "approvals.request";
    public const string Approve = "approvals.approve";
    public const string Reject  = "approvals.reject";
    public const string Cancel  = "approvals.cancel";
}

/// <summary>
/// Payload contract for an <see cref="ApprovalMessageTypes.Request"/> message.
/// </summary>
public sealed record ApprovalRequestMessage
{
    public Guid TenantId { get; init; }
    public ApprovalSubjectType SubjectType { get; init; }
    public Guid SubjectId { get; init; }
    public string PolicyKey { get; init; } = string.Empty;
    public string RequestedBy { get; init; } = string.Empty;
    public string? RequestPayloadJson { get; init; }
    public DateTime? ExpiresAt { get; init; }
}

/// <summary>
/// Payload contract for approve / reject / cancel decision messages.
/// </summary>
public sealed record ApprovalDecisionMessage
{
    public Guid ApprovalId { get; init; }

    /// <summary>Identity granting the approval (required for approve; four-eyes enforced downstream).</summary>
    public string? DecidedBy { get; init; }

    /// <summary>Actor recorded in the audit trail. Defaults to the consumer identity.</summary>
    public string? Actor { get; init; }
}
