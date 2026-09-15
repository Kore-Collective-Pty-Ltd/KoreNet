using System.Text.Json.Serialization;

namespace KoreNet.Shared.Teams.DTOs;

/// <summary>
/// Request DTO for trace command.
/// </summary>
public sealed class TraceCommandRequest
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Bank identifier
    /// </summary>
    [JsonPropertyName("bank")]
    public string? Bank { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;
}

/// <summary>
/// Request DTO for escalate command.
/// </summary>
public sealed class EscalateCommandRequest
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Target bank for escalation
    /// </summary>
    [JsonPropertyName("bankTarget")]
    public string BankTarget { get; set; } = string.Empty;

    /// <summary>
    /// Escalation note (optional)
    /// </summary>
    [JsonPropertyName("escalationNote")]
    public string? EscalationNote { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;
}

/// <summary>
/// Request DTO for approval action.
/// </summary>
public sealed class ApprovalActionRequest
{
    /// <summary>
    /// Action type (approve/reject)
    /// </summary>
    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Decision (APPROVE/REJECT)
    /// </summary>
    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Approval ID
    /// </summary>
    [JsonPropertyName("approvalId")]
    public Guid ApprovalId { get; set; }

    /// <summary>
    /// Bank identifier
    /// </summary>
    [JsonPropertyName("bank")]
    public string? Bank { get; set; }

    /// <summary>
    /// Action name
    /// </summary>
    [JsonPropertyName("actionName")]
    public string ActionName { get; set; } = string.Empty;

    /// <summary>
    /// Action hash for verification
    /// </summary>
    [JsonPropertyName("actionHash")]
    public string ActionHash { get; set; } = string.Empty;

    /// <summary>
    /// Reason for decision
    /// </summary>
    [JsonPropertyName("reason")]
    public string? Reason { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;
}

/// <summary>
/// Request DTO for execute action (Sentinel).
/// </summary>
public sealed class ExecuteActionRequest
{
    /// <summary>
    /// Action type
    /// </summary>
    [JsonPropertyName("action")]
    public string Action { get; set; } = "execute";

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Bank identifier
    /// </summary>
    [JsonPropertyName("bank")]
    public string? Bank { get; set; }

    /// <summary>
    /// Action name
    /// </summary>
    [JsonPropertyName("actionName")]
    public string ActionName { get; set; } = string.Empty;

    /// <summary>
    /// Action hash for verification
    /// </summary>
    [JsonPropertyName("actionHash")]
    public string ActionHash { get; set; } = string.Empty;

    /// <summary>
    /// LICK signature for verification
    /// </summary>
    [JsonPropertyName("lickSignature")]
    public string LickSignature { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;
}

/// <summary>
/// Request DTO for release command.
/// </summary>
public sealed class ReleaseCommandRequest
{
    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// Request DTO for bot message handling.
/// </summary>
public sealed class BotMessageRequest
{
    /// <summary>
    /// Message text
    /// </summary>
    [JsonPropertyName("text")]
    public string Text { get; set; } = string.Empty;

    /// <summary>
    /// Channel ID
    /// </summary>
    [JsonPropertyName("channelId")]
    public string ChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Team ID
    /// </summary>
    [JsonPropertyName("teamId")]
    public string TeamId { get; set; } = string.Empty;

    /// <summary>
    /// Message ID (for replies)
    /// </summary>
    [JsonPropertyName("messageId")]
    public string? MessageId { get; set; }

    /// <summary>
    /// Reply to message ID
    /// </summary>
    [JsonPropertyName("replyToId")]
    public string? ReplyToId { get; set; }

    /// <summary>
    /// User Azure AD ID
    /// </summary>
    [JsonPropertyName("userAadId")]
    public string UserAadId { get; set; } = string.Empty;

    /// <summary>
    /// User display name
    /// </summary>
    [JsonPropertyName("userDisplayName")]
    public string UserDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Conversation ID
    /// </summary>
    [JsonPropertyName("conversationId")]
    public string? ConversationId { get; set; }

    /// <summary>
    /// Activity ID
    /// </summary>
    [JsonPropertyName("activityId")]
    public string? ActivityId { get; set; }

    /// <summary>
    /// Service URL for bot responses
    /// </summary>
    [JsonPropertyName("serviceUrl")]
    public string? ServiceUrl { get; set; }

    /// <summary>
    /// File attachments included with the message.
    /// </summary>
    [JsonPropertyName("attachments")]
    public List<TeamsMessageAttachmentDto> Attachments { get; set; } = new();
}

/// <summary>
/// Request DTO for card action submit.
/// </summary>
public sealed class CardActionSubmitRequest
{
    /// <summary>
    /// Action type
    /// </summary>
    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public string? CaseId { get; set; }

    /// <summary>
    /// Approval ID
    /// </summary>
    [JsonPropertyName("approvalId")]
    public string? ApprovalId { get; set; }

    /// <summary>
    /// Bank identifier
    /// </summary>
    [JsonPropertyName("bank")]
    public string? Bank { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Action name
    /// </summary>
    [JsonPropertyName("actionName")]
    public string? ActionName { get; set; }

    /// <summary>
    /// Action hash
    /// </summary>
    [JsonPropertyName("actionHash")]
    public string? ActionHash { get; set; }

    /// <summary>
    /// Decision (for approval actions)
    /// </summary>
    [JsonPropertyName("decision")]
    public string? Decision { get; set; }

    /// <summary>
    /// Reason (for approval actions)
    /// </summary>
    [JsonPropertyName("reason")]
    public string? Reason { get; set; }

    /// <summary>
    /// Bank target (for escalation)
    /// </summary>
    [JsonPropertyName("bankTarget")]
    public string? BankTarget { get; set; }

    /// <summary>
    /// Escalation note
    /// </summary>
    [JsonPropertyName("escalationNote")]
    public string? EscalationNote { get; set; }

    /// <summary>
    /// LICK signature (for execute)
    /// </summary>
    [JsonPropertyName("lickSignature")]
    public string? LickSignature { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public string? CorrelationId { get; set; }

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;
}

/// <summary>
/// Card token payload for signing/verification.
/// </summary>
public sealed class CardTokenPayload
{
    /// <summary>
    /// Token version
    /// </summary>
    [JsonPropertyName("v")]
    public int Version { get; set; } = 1;

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public string CaseId { get; set; } = string.Empty;

    /// <summary>
    /// Action type
    /// </summary>
    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("approvalId")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? ApprovalId { get; set; }

    [JsonPropertyName("actionHash")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? ActionHash { get; set; }

    /// <summary>
    /// Expiration timestamp (Unix epoch seconds)
    /// </summary>
    [JsonPropertyName("exp")]
    public long Expiration { get; set; }

    /// <summary>
    /// Nonce for replay prevention
    /// </summary>
    [JsonPropertyName("nonce")]
    public string Nonce { get; set; } = string.Empty;
}

/// <summary>
/// LICK signature verification request.
/// </summary>
public sealed class LickVerificationRequest
{
    /// <summary>
    /// Signature to verify
    /// </summary>
    [JsonPropertyName("signature")]
    public string Signature { get; set; } = string.Empty;

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Action being executed
    /// </summary>
    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Timestamp of the signature
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }

    /// <summary>
    /// Actor identity
    /// </summary>
    [JsonPropertyName("actorId")]
    public string ActorId { get; set; } = string.Empty;
}

/// <summary>
/// Teams message post request.
/// </summary>
public sealed class TeamsMessagePostRequest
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
    /// Message content (HTML or plain text)
    /// </summary>
    [JsonPropertyName("content")]
    public string Content { get; set; } = string.Empty;

    /// <summary>
    /// Reply to message ID (for thread replies)
    /// </summary>
    [JsonPropertyName("replyToId")]
    public string? ReplyToId { get; set; }

    /// <summary>
    /// Adaptive card JSON (optional)
    /// </summary>
    [JsonPropertyName("adaptiveCard")]
    public string? AdaptiveCard { get; set; }

    /// <summary>
    /// Importance level
    /// </summary>
    [JsonPropertyName("importance")]
    public string Importance { get; set; } = "normal";

    /// <summary>
    /// File attachments to include in chat context.
    /// </summary>
    [JsonPropertyName("attachments")]
    public List<TeamsMessageAttachmentDto> Attachments { get; set; } = new();
}

/// <summary>
/// DTO for Teams bot message handling.
/// </summary>
public sealed class TeamsBotMessageDto
{
    /// <summary>
    /// Message text
    /// </summary>
    [JsonPropertyName("text")]
    public string Text { get; set; } = string.Empty;

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Actor groups for RBAC
    /// </summary>
    [JsonPropertyName("actorGroups")]
    public List<string> ActorGroups { get; set; } = new();

    /// <summary>
    /// Channel ID
    /// </summary>
    [JsonPropertyName("channelId")]
    public string ChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Team ID
    /// </summary>
    [JsonPropertyName("teamId")]
    public string TeamId { get; set; } = string.Empty;

    /// <summary>
    /// Message ID
    /// </summary>
    [JsonPropertyName("messageId")]
    public string? MessageId { get; set; }

    /// <summary>
    /// Reply to message ID
    /// </summary>
    [JsonPropertyName("replyToId")]
    public string? ReplyToId { get; set; }

    /// <summary>
    /// File attachments included with the message.
    /// </summary>
    [JsonPropertyName("attachments")]
    public List<TeamsMessageAttachmentDto> Attachments { get; set; } = new();
}

/// <summary>
/// DTO for Teams message attachments.
/// </summary>
public sealed class TeamsMessageAttachmentDto
{
    /// <summary>
    /// Attachment ID.
    /// </summary>
    [JsonPropertyName("id")]
    public string? Id { get; set; }

    /// <summary>
    /// Attachment file name.
    /// </summary>
    [JsonPropertyName("name")]
    public string? Name { get; set; }

    /// <summary>
    /// Attachment content type.
    /// </summary>
    [JsonPropertyName("contentType")]
    public string? ContentType { get; set; }

    /// <summary>
    /// Attachment content URL.
    /// </summary>
    [JsonPropertyName("contentUrl")]
    public string? ContentUrl { get; set; }
}

/// <summary>
/// DTO for Teams approval action.
/// </summary>
public sealed class TeamsApprovalActionDto
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Approval ID
    /// </summary>
    [JsonPropertyName("approvalId")]
    public Guid ApprovalId { get; set; }

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Actor groups for RBAC
    /// </summary>
    [JsonPropertyName("actorGroups")]
    public List<string> ActorGroups { get; set; } = new();

    /// <summary>
    /// Reason for decision
    /// </summary>
    [JsonPropertyName("reason")]
    public string? Reason { get; set; }

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// DTO for Teams execute action (Sentinel).
/// </summary>
public sealed class TeamsExecuteActionDto
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Action name
    /// </summary>
    [JsonPropertyName("actionName")]
    public string ActionName { get; set; } = string.Empty;

    /// <summary>
    /// Action hash
    /// </summary>
    [JsonPropertyName("actionHash")]
    public string ActionHash { get; set; } = string.Empty;

    /// <summary>
    /// LICK signature
    /// </summary>
    [JsonPropertyName("lickSignature")]
    public string LickSignature { get; set; } = string.Empty;

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Actor groups for RBAC
    /// </summary>
    [JsonPropertyName("actorGroups")]
    public List<string> ActorGroups { get; set; } = new();

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string CardToken { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// DTO for Teams trace command.
/// </summary>
public sealed class TeamsTraceCommandDto
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Bank identifier
    /// </summary>
    [JsonPropertyName("bank")]
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Actor groups for RBAC
    /// </summary>
    [JsonPropertyName("actorGroups")]
    public List<string> ActorGroups { get; set; } = new();

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string? CardToken { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// DTO for Teams escalate command.
/// </summary>
public sealed class TeamsEscalateCommandDto
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Target bank for escalation
    /// </summary>
    [JsonPropertyName("bankTarget")]
    public string BankTarget { get; set; } = string.Empty;

    /// <summary>
    /// Escalation note
    /// </summary>
    [JsonPropertyName("escalationNote")]
    public string? EscalationNote { get; set; }

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Actor groups for RBAC
    /// </summary>
    [JsonPropertyName("actorGroups")]
    public List<string> ActorGroups { get; set; } = new();

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string? CardToken { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// DTO for Teams release command.
/// </summary>
public sealed class TeamsReleaseCommandDto
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Universal End-to-End Transaction Reference
    /// </summary>
    [JsonPropertyName("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>
    /// Transaction Reference Number
    /// </summary>
    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    /// <summary>
    /// Actor Azure AD ID
    /// </summary>
    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    /// <summary>
    /// Actor display name
    /// </summary>
    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Actor groups for RBAC
    /// </summary>
    [JsonPropertyName("actorGroups")]
    public List<string> ActorGroups { get; set; } = new();

    /// <summary>
    /// Card token for verification
    /// </summary>
    [JsonPropertyName("cardToken")]
    public string? CardToken { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }
}
