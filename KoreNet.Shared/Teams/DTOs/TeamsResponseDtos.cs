using System.Text.Json.Serialization;

namespace KoreNet.Shared.Teams.DTOs;

/// <summary>
/// Response DTO for trace command.
/// </summary>
public sealed class TraceCommandResponse
{
    /// <summary>
    /// Whether the trace was successful
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Trace pack ID
    /// </summary>
    [JsonPropertyName("tracePackId")]
    public Guid? TracePackId { get; set; }

    /// <summary>
    /// Trace pack URL
    /// </summary>
    [JsonPropertyName("tracePackUrl")]
    public string? TracePackUrl { get; set; }

    /// <summary>
    /// Current payment milestone
    /// </summary>
    [JsonPropertyName("currentMilestone")]
    public string? CurrentMilestone { get; set; }

    /// <summary>
    /// Trace summary
    /// </summary>
    [JsonPropertyName("summary")]
    public string? Summary { get; set; }

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }
}

/// <summary>
/// Response DTO for escalate command.
/// </summary>
public sealed class EscalateCommandResponse
{
    /// <summary>
    /// Whether the escalation was successful
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Escalation pack ID
    /// </summary>
    [JsonPropertyName("escalationPackId")]
    public Guid? EscalationPackId { get; set; }

    /// <summary>
    /// Escalation pack URL
    /// </summary>
    [JsonPropertyName("escalationPackUrl")]
    public string? EscalationPackUrl { get; set; }

    /// <summary>
    /// Target bank channel
    /// </summary>
    [JsonPropertyName("targetChannel")]
    public string? TargetChannel { get; set; }

    /// <summary>
    /// Teams message ID for the escalation
    /// </summary>
    [JsonPropertyName("teamsMessageId")]
    public string? TeamsMessageId { get; set; }

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }
}

/// <summary>
/// Response DTO for approval action.
/// </summary>
public sealed class ApprovalActionResponse
{
    /// <summary>
    /// Whether the approval action was successful
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Approval ID
    /// </summary>
    [JsonPropertyName("approvalId")]
    public Guid ApprovalId { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Decision recorded
    /// </summary>
    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    /// <summary>
    /// Current approval status
    /// </summary>
    [JsonPropertyName("approvalStatus")]
    public string ApprovalStatus { get; set; } = string.Empty;

    /// <summary>
    /// Whether approval is complete
    /// </summary>
    [JsonPropertyName("isComplete")]
    public bool IsComplete { get; set; }

    /// <summary>
    /// Whether approval is approved (dual-control satisfied)
    /// </summary>
    [JsonPropertyName("isApproved")]
    public bool IsApproved { get; set; }

    /// <summary>
    /// Remaining required groups
    /// </summary>
    [JsonPropertyName("remainingGroups")]
    public List<string> RemainingGroups { get; set; } = new();

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }
}

/// <summary>
/// Response DTO for execute action (Sentinel).
/// </summary>
public sealed class ExecuteActionResponse
{
    /// <summary>
    /// Whether the execution was successful
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Execution ID
    /// </summary>
    [JsonPropertyName("executionId")]
    public Guid? ExecutionId { get; set; }

    /// <summary>
    /// LICK verification status
    /// </summary>
    [JsonPropertyName("lickVerified")]
    public bool LickVerified { get; set; }

    /// <summary>
    /// Execution status
    /// </summary>
    [JsonPropertyName("executionStatus")]
    public string ExecutionStatus { get; set; } = string.Empty;

    /// <summary>
    /// Result details
    /// </summary>
    [JsonPropertyName("result")]
    public string? Result { get; set; }

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }
}

/// <summary>
/// Response DTO for release command.
/// </summary>
public sealed class ReleaseCommandResponse
{
    /// <summary>
    /// Whether the release was initiated successfully
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Approval ID for the release
    /// </summary>
    [JsonPropertyName("approvalId")]
    public Guid? ApprovalId { get; set; }

    /// <summary>
    /// Release status
    /// </summary>
    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;

    /// <summary>
    /// Required approvers
    /// </summary>
    [JsonPropertyName("requiredApprovers")]
    public List<string> RequiredApprovers { get; set; } = new();

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }
}

/// <summary>
/// Response DTO for bot message handling.
/// </summary>
public sealed class BotMessageResponse
{
    /// <summary>
    /// Whether the message was processed successfully
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Response message to send back
    /// </summary>
    [JsonPropertyName("responseMessage")]
    public string? ResponseMessage { get; set; }

    /// <summary>
    /// Adaptive card to send (if any)
    /// </summary>
    [JsonPropertyName("adaptiveCard")]
    public string? AdaptiveCard { get; set; }

    /// <summary>
    /// Command that was parsed
    /// </summary>
    [JsonPropertyName("parsedCommand")]
    public string? ParsedCommand { get; set; }

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }
}

/// <summary>
/// Response DTO for Teams message post.
/// </summary>
public sealed class TeamsMessagePostResponse
{
    /// <summary>
    /// Whether the message was posted successfully
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Message ID
    /// </summary>
    [JsonPropertyName("messageId")]
    public string? MessageId { get; set; }

    /// <summary>
    /// Thread ID (for root messages)
    /// </summary>
    [JsonPropertyName("threadId")]
    public string? ThreadId { get; set; }

    /// <summary>
    /// Web URL to the message
    /// </summary>
    [JsonPropertyName("webUrl")]
    public string? WebUrl { get; set; }

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }
}

/// <summary>
/// Response DTO for LICK signature verification.
/// </summary>
public sealed class LickVerificationResponse
{
    /// <summary>
    /// Whether the signature is valid
    /// </summary>
    [JsonPropertyName("isValid")]
    public bool IsValid { get; set; }

    /// <summary>
    /// Verification status
    /// </summary>
    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;

    /// <summary>
    /// Actor identity verified
    /// </summary>
    [JsonPropertyName("actorId")]
    public string? ActorId { get; set; }

    /// <summary>
    /// Signature timestamp
    /// </summary>
    [JsonPropertyName("signatureTimestamp")]
    public DateTimeOffset? SignatureTimestamp { get; set; }

    /// <summary>
    /// Error message if invalid
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }
}

/// <summary>
/// Response DTO for card token verification.
/// </summary>
public sealed class CardTokenVerificationResponse
{
    /// <summary>
    /// Whether the token is valid
    /// </summary>
    [JsonPropertyName("isValid")]
    public bool IsValid { get; set; }

    /// <summary>
    /// Parsed token payload
    /// </summary>
    [JsonPropertyName("payload")]
    public CardTokenPayload? Payload { get; set; }

    /// <summary>
    /// Error message if invalid
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }
}

/// <summary>
/// Response DTO for RBAC evaluation.
/// </summary>
public sealed class RbacEvaluationResponse
{
    /// <summary>
    /// Whether access is allowed
    /// </summary>
    [JsonPropertyName("allowed")]
    public bool Allowed { get; set; }

    /// <summary>
    /// Whether the actor is authorized (alias for Allowed)
    /// </summary>
    [JsonPropertyName("isAuthorized")]
    public bool IsAuthorized { get; set; }

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string? ActorDisplayName { get; set; }

    /// <summary>
    /// Actor roles
    /// </summary>
    [JsonPropertyName("roles")]
    public List<string> Roles { get; set; } = new();

    /// <summary>
    /// Actor groups
    /// </summary>
    [JsonPropertyName("groups")]
    public List<string> Groups { get; set; } = new();

    /// <summary>
    /// The role that matched for authorization
    /// </summary>
    [JsonPropertyName("matchedRole")]
    public string? MatchedRole { get; set; }

    /// <summary>
    /// Denial reason if not allowed
    /// </summary>
    [JsonPropertyName("denialReason")]
    public string? DenialReason { get; set; }
}

/// <summary>
/// Channel routing result.
/// </summary>
public sealed class ChannelRoutingResult
{
    /// <summary>
    /// Team ID
    /// </summary>
    [JsonPropertyName("teamId")]
    public string TeamId { get; set; } = string.Empty;

    /// <summary>
    /// Channel ID
    /// </summary>
    [JsonPropertyName("channelId")]
    public string ChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Channel name
    /// </summary>
    [JsonPropertyName("channelName")]
    public string ChannelName { get; set; } = string.Empty;

    /// <summary>
    /// Channel category
    /// </summary>
    [JsonPropertyName("category")]
    public string Category { get; set; } = string.Empty;

    /// <summary>
    /// Whether this is a bank-specific channel
    /// </summary>
    [JsonPropertyName("isBankSpecific")]
    public bool IsBankSpecific { get; set; }
}
