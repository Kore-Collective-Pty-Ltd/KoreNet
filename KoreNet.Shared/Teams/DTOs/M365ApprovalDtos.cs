using System.Text.Json.Serialization;

namespace KoreNet.Shared.Teams.DTOs;

/// <summary>
/// Approver reference inside an M365 approval stage.
/// </summary>
public sealed class M365ApproverRef
{
    [JsonPropertyName("aadId")]
    public string AadId { get; set; } = string.Empty;

    [JsonPropertyName("displayName")]
    public string DisplayName { get; set; } = string.Empty;

    [JsonPropertyName("role")]
    public string? Role { get; set; }

    /// <summary>AAD object ids authorised to decide on this approver's behalf.</summary>
    [JsonPropertyName("delegates")]
    public List<string> Delegates { get; set; } = new();
}

/// <summary>
/// Conditional activation rule for a stage: the stage activates only when the
/// request field named <see cref="Field"/> equals <see cref="Equals"/> (case-insensitive).
/// </summary>
public sealed class M365StageCondition
{
    [JsonPropertyName("field")]
    public string Field { get; set; } = string.Empty;

#pragma warning disable CS0108 // member intentionally shadows Object.Equals; JSON wire name is "equals"
    [JsonPropertyName("equals")]
    public string Equals { get; set; } = string.Empty;
#pragma warning restore CS0108
}

/// <summary>
/// Stage specification supplied when creating an approval request.
/// </summary>
public sealed class M365ApprovalStageSpec
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    /// <summary>all | quorum | any</summary>
    [JsonPropertyName("mode")]
    public string Mode { get; set; } = "all";

    [JsonPropertyName("quorum")]
    public int Quorum { get; set; } = 1;

    [JsonPropertyName("approvers")]
    public List<M365ApproverRef> Approvers { get; set; } = new();

    [JsonPropertyName("condition")]
    public M365StageCondition? Condition { get; set; }
}

/// <summary>
/// Specification for creating a universal M365 approval request.
/// </summary>
public sealed class M365ApprovalRequestSpec
{
    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("details")]
    public string? Details { get; set; }

    [JsonPropertyName("configurationId")]
    public string ConfigurationId { get; set; } = string.Empty;

    [JsonPropertyName("configurationSha256")]
    public string? ConfigurationSha256 { get; set; }

    [JsonPropertyName("environment")]
    public string Environment { get; set; } = "PRODUCTION";

    /// <summary>See M365ApprovalTypes constants.</summary>
    [JsonPropertyName("approvalType")]
    public string ApprovalType { get; set; } = "sequential";

    [JsonPropertyName("fourEyesRequired")]
    public bool FourEyesRequired { get; set; }

    [JsonPropertyName("requestingAgentId")]
    public string RequestingAgentId { get; set; } = string.Empty;

    [JsonPropertyName("requestingAgentName")]
    public string? RequestingAgentName { get; set; }

    [JsonPropertyName("requestedByAadId")]
    public string RequestedByAadId { get; set; } = string.Empty;

    [JsonPropertyName("requestedByDisplayName")]
    public string RequestedByDisplayName { get; set; } = string.Empty;

    /// <summary>Caller-supplied idempotency key; when absent one is derived from the request hash.</summary>
    [JsonPropertyName("dedupKey")]
    public string? DedupKey { get; set; }

    /// <summary>Originating conversation context for status callbacks.</summary>
    [JsonPropertyName("conversation")]
    public M365ConversationRef? Conversation { get; set; }

    [JsonPropertyName("stages")]
    public List<M365ApprovalStageSpec> Stages { get; set; } = new();

    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    [JsonPropertyName("causationId")]
    public Guid? CausationId { get; set; }

    [JsonPropertyName("expiresInMinutes")]
    public int? ExpiresInMinutes { get; set; }
}

/// <summary>Origin conversation reference — lets the engine post status updates back.</summary>
public sealed class M365ConversationRef
{
    [JsonPropertyName("channel")]
    public string Channel { get; set; } = string.Empty; // "m365Copilot" | "teams"

    [JsonPropertyName("conversationId")]
    public string? ConversationId { get; set; }

    [JsonPropertyName("teamId")]
    public string? TeamId { get; set; }

    [JsonPropertyName("channelId")]
    public string? ChannelId { get; set; }

    [JsonPropertyName("messageId")]
    public string? MessageId { get; set; }
}

/// <summary>Runtime view of an approval stage.</summary>
public sealed class M365ApprovalStageDto
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    [JsonPropertyName("index")]
    public int Index { get; set; }

    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("mode")]
    public string Mode { get; set; } = "all";

    [JsonPropertyName("quorum")]
    public int Quorum { get; set; }

    [JsonPropertyName("approvers")]
    public List<M365ApproverRef> Approvers { get; set; } = new();

    [JsonPropertyName("status")]
    public int Status { get; set; }

    [JsonPropertyName("statusString")]
    public string StatusString { get; set; } = "WAITING";

    [JsonPropertyName("decisions")]
    public List<M365ApprovalDecisionDto> Decisions { get; set; } = new();

    [JsonPropertyName("pendingApprovers")]
    public List<string> PendingApproverNames { get; set; } = new();

    [JsonPropertyName("teamsMessageId")]
    public string? TeamsMessageId { get; set; }

    [JsonPropertyName("teamsWebUrl")]
    public string? TeamsWebUrl { get; set; }
}

/// <summary>A recorded approver decision.</summary>
public sealed class M365ApprovalDecisionDto
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    [JsonPropertyName("actorAadId")]
    public string ActorAadId { get; set; } = string.Empty;

    [JsonPropertyName("actorDisplayName")]
    public string ActorDisplayName { get; set; } = string.Empty;

    [JsonPropertyName("decision")]
    public int Decision { get; set; }

    [JsonPropertyName("decisionString")]
    public string DecisionString { get; set; } = string.Empty;

    [JsonPropertyName("comment")]
    public string? Comment { get; set; }

    [JsonPropertyName("delegatedForAadId")]
    public string? DelegatedForAadId { get; set; }

    [JsonPropertyName("decisionHash")]
    public string DecisionHash { get; set; } = string.Empty;

    [JsonPropertyName("decidedAt")]
    public DateTime DecidedAt { get; set; }
}

/// <summary>Result of posting an actionable Teams card for a stage.</summary>
public sealed class M365ApprovalDeliveryDto
{
    [JsonPropertyName("stageIndex")]
    public int StageIndex { get; set; }

    [JsonPropertyName("delivered")]
    public bool Delivered { get; set; }

    [JsonPropertyName("teamId")]
    public string? TeamId { get; set; }

    [JsonPropertyName("channelId")]
    public string? ChannelId { get; set; }

    [JsonPropertyName("messageId")]
    public string? MessageId { get; set; }

    [JsonPropertyName("webUrl")]
    public string? WebUrl { get; set; }

    [JsonPropertyName("error")]
    public string? Error { get; set; }
}

/// <summary>Full view of a universal approval request.</summary>
public sealed class M365ApprovalRequestDto
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    [JsonPropertyName("reference")]
    public string Reference { get; set; } = string.Empty;

    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("details")]
    public string? Details { get; set; }

    [JsonPropertyName("configurationId")]
    public string ConfigurationId { get; set; } = string.Empty;

    [JsonPropertyName("configurationSha256")]
    public string? ConfigurationSha256 { get; set; }

    [JsonPropertyName("environment")]
    public string Environment { get; set; } = "PRODUCTION";

    [JsonPropertyName("approvalType")]
    public string ApprovalType { get; set; } = string.Empty;

    [JsonPropertyName("fourEyesRequired")]
    public bool FourEyesRequired { get; set; }

    [JsonPropertyName("requestingAgentId")]
    public string RequestingAgentId { get; set; } = string.Empty;

    [JsonPropertyName("requestingAgentName")]
    public string? RequestingAgentName { get; set; }

    [JsonPropertyName("requestedByAadId")]
    public string? RequestedByAadId { get; set; }

    [JsonPropertyName("requestedByDisplayName")]
    public string? RequestedByDisplayName { get; set; }

    [JsonPropertyName("currentStageIndex")]
    public int CurrentStageIndex { get; set; }

    [JsonPropertyName("status")]
    public int Status { get; set; }

    [JsonPropertyName("statusString")]
    public string StatusString { get; set; } = "PENDING";

    [JsonPropertyName("requestHash")]
    public string RequestHash { get; set; } = string.Empty;

    [JsonPropertyName("auditHeadHash")]
    public string? AuditHeadHash { get; set; }

    [JsonPropertyName("resumeToken")]
    public string? ResumeToken { get; set; }

    [JsonPropertyName("stages")]
    public List<M365ApprovalStageDto> Stages { get; set; } = new();

    [JsonPropertyName("deliveries")]
    public List<M365ApprovalDeliveryDto> Deliveries { get; set; } = new();

    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }

    [JsonPropertyName("expiresAt")]
    public DateTime? ExpiresAt { get; set; }

    [JsonPropertyName("completedAt")]
    public DateTime? CompletedAt { get; set; }

    [JsonPropertyName("finalStatusReason")]
    public string? FinalStatusReason { get; set; }

    /// <summary>Deep link to the actionable Teams card for the active stage.</summary>
    [JsonPropertyName("teamsDeepLink")]
    public string? TeamsDeepLink { get; set; }
}

/// <summary>Outcome of recording a decision.</summary>
public sealed class M365ApprovalDecisionResult
{
    [JsonPropertyName("request")]
    public M365ApprovalRequestDto Request { get; set; } = new();

    [JsonPropertyName("decision")]
    public M365ApprovalDecisionDto Decision { get; set; } = new();

    [JsonPropertyName("newDeliveries")]
    public List<M365ApprovalDeliveryDto> NewDeliveries { get; set; } = new();

    [JsonPropertyName("workflowResumed")]
    public bool WorkflowResumed { get; set; }
}
