using System.Text.Json.Serialization;

namespace KoreNet.Shared.Teams.DTOs;

/// <summary>
/// KoreNet event DTO for Teams integration.
/// Represents events published to Teams channels.
/// </summary>
public sealed class KoreNetEventDto
{
    /// <summary>
    /// Event type (e.g., PAYMENT.LIMBO_DETECTED)
    /// </summary>
    [JsonPropertyName("eventType")]
    public string EventType { get; set; } = string.Empty;

    /// <summary>
    /// Severity level (INFO/WARN/CRITICAL)
    /// </summary>
    [JsonPropertyName("severity")]
    public string Severity { get; set; } = "INFO";

    /// <summary>
    /// Correlation ID for tracing
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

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
    /// Transaction amount
    /// </summary>
    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code (ISO 4217)
    /// </summary>
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Event timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }

    /// <summary>
    /// Additional tags/metadata
    /// </summary>
    [JsonPropertyName("tags")]
    public Dictionary<string, string> Tags { get; set; } = new();

    /// <summary>
    /// Human-readable summary (short)
    /// </summary>
    [JsonPropertyName("humanSummary")]
    public string HumanSummary { get; set; } = string.Empty;

    /// <summary>
    /// Next action recommendation (short, actionable)
    /// </summary>
    [JsonPropertyName("nextAction")]
    public string NextAction { get; set; } = string.Empty;

    /// <summary>
    /// Current payment milestone
    /// </summary>
    [JsonPropertyName("currentMilestone")]
    public string? CurrentMilestone { get; set; }

    /// <summary>
    /// Source system that generated the event
    /// </summary>
    [JsonPropertyName("sourceSystem")]
    public string? SourceSystem { get; set; }

    /// <summary>
    /// Beneficiary name (redacted if needed)
    /// </summary>
    [JsonPropertyName("beneficiaryName")]
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Last 4 digits of account number (for display)
    /// </summary>
    [JsonPropertyName("accountLast4")]
    public string? AccountLast4 { get; set; }
}

/// <summary>
/// Teams case DTO for case management.
/// </summary>
public sealed class TeamsCaseDto
{
    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    /// <summary>
    /// KoreNet internal ID
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid KoreId { get; set; }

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
    /// Severity level
    /// </summary>
    [JsonPropertyName("severity")]
    public int Severity { get; set; }

    /// <summary>
    /// Case state
    /// </summary>
    [JsonPropertyName("state")]
    public int State { get; set; }

    /// <summary>
    /// State as string
    /// </summary>
    [JsonPropertyName("stateString")]
    public string StateString { get; set; } = string.Empty;

    /// <summary>
    /// Teams Team ID
    /// </summary>
    [JsonPropertyName("teamsTeamId")]
    public string TeamsTeamId { get; set; } = string.Empty;

    /// <summary>
    /// Teams Channel ID
    /// </summary>
    [JsonPropertyName("teamsChannelId")]
    public string TeamsChannelId { get; set; } = string.Empty;

    /// <summary>
    /// Teams Message ID (root thread)
    /// </summary>
    [JsonPropertyName("teamsMessageId")]
    public string? TeamsMessageId { get; set; }

    /// <summary>
    /// Teams Web URL for deep linking to the thread
    /// </summary>
    [JsonPropertyName("teamsWebUrl")]
    public string? TeamsWebUrl { get; set; }

    /// <summary>
    /// Transaction amount
    /// </summary>
    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code
    /// </summary>
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Current payment milestone
    /// </summary>
    [JsonPropertyName("currentMilestone")]
    public string? CurrentMilestone { get; set; }

    /// <summary>
    /// Human-readable summary
    /// </summary>
    [JsonPropertyName("humanSummary")]
    public string? HumanSummary { get; set; }

    /// <summary>
    /// Next action recommendation
    /// </summary>
    [JsonPropertyName("nextAction")]
    public string? NextAction { get; set; }

    /// <summary>
    /// Case URL for deep linking
    /// </summary>
    [JsonPropertyName("caseUrl")]
    public string? CaseUrl { get; set; }

    /// <summary>
    /// Escalation pack URL
    /// </summary>
    [JsonPropertyName("packUrl")]
    public string? PackUrl { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Event type that created this case
    /// </summary>
    [JsonPropertyName("eventType")]
    public string EventType { get; set; } = string.Empty;

    /// <summary>
    /// Resolved by actor
    /// </summary>
    [JsonPropertyName("resolvedBy")]
    public string? ResolvedBy { get; set; }

    /// <summary>
    /// Resolution proof reference
    /// </summary>
    [JsonPropertyName("resolutionProof")]
    public string? ResolutionProof { get; set; }

    /// <summary>
    /// Created timestamp
    /// </summary>
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }

    /// <summary>
    /// Updated timestamp
    /// </summary>
    [JsonPropertyName("updatedAt")]
    public DateTime UpdatedAt { get; set; }

    /// <summary>
    /// Resolved timestamp
    /// </summary>
    [JsonPropertyName("resolvedAt")]
    public DateTime? ResolvedAt { get; set; }

    /// <summary>
    /// Time to resolve (if resolved)
    /// </summary>
    [JsonPropertyName("timeToResolve")]
    public TimeSpan? TimeToResolve { get; set; }
}

/// <summary>
/// Teams approval DTO for approval workflow.
/// </summary>
public sealed class TeamsApprovalDto
{
    /// <summary>
    /// Approval ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Required groups for approval (JSON array)
    /// </summary>
    [JsonPropertyName("requiredGroups")]
    public List<string> RequiredGroups { get; set; } = new();

    /// <summary>
    /// Approval status
    /// </summary>
    [JsonPropertyName("status")]
    public int Status { get; set; }

    /// <summary>
    /// Status as string
    /// </summary>
    [JsonPropertyName("statusString")]
    public string StatusString { get; set; } = string.Empty;

    /// <summary>
    /// Action name being approved
    /// </summary>
    [JsonPropertyName("actionName")]
    public string ActionName { get; set; } = string.Empty;

    /// <summary>
    /// Action hash for verification
    /// </summary>
    [JsonPropertyName("actionHash")]
    public string ActionHash { get; set; } = string.Empty;

    /// <summary>
    /// Short action hash for display
    /// </summary>
    [JsonPropertyName("actionHashShort")]
    public string ActionHashShort { get; set; } = string.Empty;

    [JsonPropertyName("reviewContextJson")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? ReviewContextJson { get; set; }

    /// <summary>
    /// Requested by actor Azure AD ID
    /// </summary>
    [JsonPropertyName("requestedByAadId")]
    public string RequestedByAadId { get; set; } = string.Empty;

    /// <summary>
    /// Requested by actor display name
    /// </summary>
    [JsonPropertyName("requestedByDisplayName")]
    public string RequestedByDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Decisions made on this approval
    /// </summary>
    [JsonPropertyName("decisions")]
    public List<TeamsApprovalDecisionDto> Decisions { get; set; } = new();

    /// <summary>
    /// Created timestamp
    /// </summary>
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }

    /// <summary>
    /// Completed timestamp
    /// </summary>
    [JsonPropertyName("completedAt")]
    public DateTime? CompletedAt { get; set; }

    /// <summary>
    /// Expiration timestamp
    /// </summary>
    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    /// <summary>
    /// Whether approval is complete (approved or rejected)
    /// </summary>
    [JsonPropertyName("isComplete")]
    public bool IsComplete { get; set; }

    /// <summary>
    /// Whether approval is approved
    /// </summary>
    [JsonPropertyName("isApproved")]
    public bool IsApproved { get; set; }
}

/// <summary>
/// Teams approval decision DTO.
/// </summary>
public sealed class TeamsApprovalDecisionDto
{
    /// <summary>
    /// Decision ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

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
    /// Actor group (Treasury/Compliance)
    /// </summary>
    [JsonPropertyName("actorGroup")]
    public string ActorGroup { get; set; } = string.Empty;

    /// <summary>
    /// Decision (Approve/Reject)
    /// </summary>
    [JsonPropertyName("decision")]
    public int Decision { get; set; }

    /// <summary>
    /// Decision as string
    /// </summary>
    [JsonPropertyName("decisionString")]
    public string DecisionString { get; set; } = string.Empty;

    /// <summary>
    /// Reason for decision
    /// </summary>
    [JsonPropertyName("reason")]
    public string? Reason { get; set; }

    /// <summary>
    /// Decision timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTimeOffset Timestamp { get; set; }
}

/// <summary>
/// Escalation pack DTO.
/// </summary>
public sealed class EscalationPackDto
{
    /// <summary>
    /// Pack ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    /// <summary>
    /// Case ID
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid CaseId { get; set; }

    /// <summary>
    /// Storage URI (SAS URL or internal proxy)
    /// </summary>
    [JsonPropertyName("storageUri")]
    public string StorageUri { get; set; } = string.Empty;

    /// <summary>
    /// SHA256 hash of the pack
    /// </summary>
    [JsonPropertyName("hashSha256")]
    public string HashSha256 { get; set; } = string.Empty;

    /// <summary>
    /// Pack size in bytes
    /// </summary>
    [JsonPropertyName("sizeBytes")]
    public long SizeBytes { get; set; }

    /// <summary>
    /// Pack contents manifest
    /// </summary>
    [JsonPropertyName("contents")]
    public List<string> Contents { get; set; } = new();

    /// <summary>
    /// Created timestamp
    /// </summary>
    [JsonPropertyName("createdAt")]
    public DateTimeOffset CreatedAt { get; set; }

    /// <summary>
    /// Expiration timestamp for SAS URL
    /// </summary>
    [JsonPropertyName("expiresAt")]
    public DateTimeOffset? ExpiresAt { get; set; }
}

/// <summary>
/// Teams escalation pack DTO with full details.
/// </summary>
public sealed class TeamsEscalationPackDto
{
    /// <summary>
    /// Pack ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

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
    /// Storage URI (SAS URL or internal proxy)
    /// </summary>
    [JsonPropertyName("storageUri")]
    public string StorageUri { get; set; } = string.Empty;

    /// <summary>
    /// SHA256 hash of the pack
    /// </summary>
    [JsonPropertyName("hashSha256")]
    public string HashSha256 { get; set; } = string.Empty;

    /// <summary>
    /// File size in bytes
    /// </summary>
    [JsonPropertyName("fileSizeBytes")]
    public long FileSizeBytes { get; set; }

    /// <summary>
    /// Content type (MIME type)
    /// </summary>
    [JsonPropertyName("contentType")]
    public string ContentType { get; set; } = "application/zip";

    /// <summary>
    /// File name
    /// </summary>
    [JsonPropertyName("fileName")]
    public string FileName { get; set; } = string.Empty;

    /// <summary>
    /// Pack components included
    /// </summary>
    [JsonPropertyName("components")]
    public List<string> Components { get; set; } = new();

    /// <summary>
    /// Generated by actor Azure AD ID
    /// </summary>
    [JsonPropertyName("generatedByAadId")]
    public string GeneratedByAadId { get; set; } = string.Empty;

    /// <summary>
    /// Generated by actor display name
    /// </summary>
    [JsonPropertyName("generatedByDisplayName")]
    public string GeneratedByDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Download count
    /// </summary>
    [JsonPropertyName("downloadCount")]
    public int DownloadCount { get; set; }

    /// <summary>
    /// Last downloaded timestamp
    /// </summary>
    [JsonPropertyName("lastDownloadedAt")]
    public DateTime? LastDownloadedAt { get; set; }

    /// <summary>
    /// Expiration timestamp
    /// </summary>
    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    /// <summary>
    /// Created timestamp
    /// </summary>
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }
}

/// <summary>
/// Teams audit log entry DTO.
/// </summary>
public sealed class TeamsAuditLogDto
{
    /// <summary>
    /// Log entry ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    /// <summary>
    /// Case ID (nullable for system actions)
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid? CaseId { get; set; }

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
    /// Actor role
    /// </summary>
    [JsonPropertyName("actorRole")]
    public string ActorRole { get; set; } = string.Empty;

    /// <summary>
    /// Action performed
    /// </summary>
    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Action category (CASE, APPROVAL, EXECUTION, TRACE, ESCALATION, MESSAGE, CARD, RBAC, SYSTEM)
    /// </summary>
    [JsonPropertyName("actionCategory")]
    public string ActionCategory { get; set; } = string.Empty;

    /// <summary>
    /// Action payload (JSON)
    /// </summary>
    [JsonPropertyName("payloadJson")]
    public string? PayloadJson { get; set; }

    /// <summary>
    /// Response payload (JSON)
    /// </summary>
    [JsonPropertyName("responseJson")]
    public string? ResponseJson { get; set; }

    /// <summary>
    /// Correlation ID
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// Whether action succeeded
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Error message if failed
    /// </summary>
    [JsonPropertyName("error")]
    public string? Error { get; set; }

    /// <summary>
    /// Error code if failed
    /// </summary>
    [JsonPropertyName("errorCode")]
    public string? ErrorCode { get; set; }

    /// <summary>
    /// Duration in milliseconds
    /// </summary>
    [JsonPropertyName("durationMs")]
    public long? DurationMs { get; set; }

    /// <summary>
    /// Source IP address
    /// </summary>
    [JsonPropertyName("sourceIp")]
    public string? SourceIp { get; set; }

    /// <summary>
    /// User agent
    /// </summary>
    [JsonPropertyName("userAgent")]
    public string? UserAgent { get; set; }

    /// <summary>
    /// Teams channel ID
    /// </summary>
    [JsonPropertyName("teamsChannelId")]
    public string? TeamsChannelId { get; set; }

    /// <summary>
    /// Teams message ID
    /// </summary>
    [JsonPropertyName("teamsMessageId")]
    public string? TeamsMessageId { get; set; }

    /// <summary>
    /// Timestamp
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTime Timestamp { get; set; }
}
