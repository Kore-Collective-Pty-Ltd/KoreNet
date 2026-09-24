namespace Sentinel.Krpt.Api.Models;

public enum CaseState
{
    TIER_0_OBSERVATION,
    TIER_1_TECH_NUDGE,
    TIER_2_OPS_ESCALATION,
    TIER_3_COMPLIANCE_NOTICE,
    TIER_4_EXEC_NOTICE,
    TIER_5_REGULATORY_READY_DRAFT,
    READY_FOR_SUBMISSION,
    CLOSED
}

public enum AckStatus
{
    ACK_MISSING,
    ACK_RECEIVED,
    ACK_PARTIAL,
    ACK_REJECTED
}

public enum Materiality
{
    LOW,
    MEDIUM,
    HIGH
}

public enum ResponseClassification
{
    CONFIRMED_DELAY,
    COMPLIANCE_REVIEW,
    UNEXPLAINED_NON_RESPONSE,
    WRITTEN_REFUSAL
}

public sealed class EscalationCase
{
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ValueDate { get; set; }
    public DateTime PostedAt { get; set; }
    public string LedgerHash { get; set; } = string.Empty;
    public AckStatus AckStatus { get; set; } = AckStatus.ACK_MISSING;
    public List<string> AckTypesSeen { get; set; } = new();
    public int Tier { get; set; } = 0;
    public CaseState State { get; set; } = CaseState.TIER_0_OBSERVATION;
    public DateTime TierEnteredAt { get; set; } = DateTime.UtcNow;
    public DateTime SlaDeadlineAt { get; set; }
    public Materiality Materiality { get; set; } = Materiality.LOW;
    public List<string> RiskFlags { get; set; } = new();
    public string NextAction { get; set; } = string.Empty;
    public string Owner { get; set; } = string.Empty;
    public DateTime? LastContactAt { get; set; }
    public ResponseClassification? LastResponseClassification { get; set; }
    public List<string> EvidencePackUris { get; set; } = new();
    public string? AuditHashManifestUri { get; set; }
    public List<EscalationEvent> Events { get; set; } = new();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

public sealed class EscalationEvent
{
    public string EventId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public int Tier { get; set; }
    public string Action { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public string? ArtifactUri { get; set; }
    public string? Hash { get; set; }
    public string? Actor { get; set; }
}

public sealed class CaseActionRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public int? TargetTier { get; set; }
    public string? Actor { get; set; }
    public string? ResponseClassification { get; set; }
    public Dictionary<string, object>? Metadata { get; set; }
}

public sealed class CaseActionResponse
{
    public bool Success { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public CaseState NewState { get; set; }
    public int NewTier { get; set; }
    public string? Error { get; set; }
    public string? EventId { get; set; }
    public List<string>? GeneratedArtifacts { get; set; }
}

public sealed class HumanAckRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string Actor { get; set; } = string.Empty;
    public string RequestedAction { get; set; } = string.Empty;
    public string? Justification { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public sealed class HumanAckResponse
{
    public bool Success { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public CaseState? NewState { get; set; }
    public string? Error { get; set; }
    public string? EventId { get; set; }
}
