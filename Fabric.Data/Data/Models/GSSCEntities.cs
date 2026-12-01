namespace Fabric.Data.Data.Models;

/// <summary>Systemic stability signal (migrated from GSSC.Module's private store into the shared Fabric data layer).</summary>
public sealed class SystemicSignal
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string SignalId { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public string SignalType { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public double Value { get; set; }
    public string Unit { get; set; } = string.Empty;
    public string Severity { get; set; } = "INFO";
    public string AssetId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public string RailId { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public string PayloadJson { get; set; } = "{}";
    public string PayloadHash { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public DateTime IngestedAt { get; set; } = DateTime.UtcNow;
    public bool Deduplicated { get; set; }
    public bool IsSimulation { get; set; }
}

public sealed class SystemicIndex
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string IndexId { get; set; } = string.Empty;
    public double OverallScore { get; set; }
    public double AssetRiskScore { get; set; }
    public double LiquidityHealthScore { get; set; }
    public double RailReliabilityScore { get; set; }
    public double DependencyFragilityScore { get; set; }
    public double IdentityAnomalyScore { get; set; }
    public double SovereignConstraintScore { get; set; }
    public string RiskTier { get; set; } = "NORMAL";
    public string ComponentsJson { get; set; } = "{}";
    public string Signature { get; set; } = string.Empty;
    public bool IsSimulation { get; set; }
    public DateTime ComputedAt { get; set; } = DateTime.UtcNow;
}

public sealed class SystemicMode
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string ModeId { get; set; } = string.Empty;
    public string Mode { get; set; } = "NORMAL";
    public string PreviousMode { get; set; } = string.Empty;
    public string TriggerReason { get; set; } = string.Empty;
    public double SriAtTransition { get; set; }
    public string AuthorizedBy { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public string EvidencePacketId { get; set; } = string.Empty;
    public string NotificationsJson { get; set; } = "[]";
    public bool IsSimulation { get; set; }
    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
}

public sealed class SystemicDecision
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string DecisionId { get; set; } = string.Empty;
    public string DecisionType { get; set; } = string.Empty;
    public string ControlLoop { get; set; } = string.Empty;
    public string TriggerSignalIds { get; set; } = "[]";
    public string Condition { get; set; } = string.Empty;
    public string RecommendedActions { get; set; } = "[]";
    public string Reasoning { get; set; } = string.Empty;
    public string CurrentMode { get; set; } = "NORMAL";
    public double SriAtDecision { get; set; }
    public bool PolicyApproved { get; set; }
    public bool SovereignValidated { get; set; }
    public bool RollbackFeasible { get; set; }
    public string Status { get; set; } = "PENDING";
    public string Signature { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public bool IsSimulation { get; set; }
    public DateTime? ExecutedAt { get; set; }
}

public sealed class SystemicDirective
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string DirectiveId { get; set; } = string.Empty;
    public string DecisionId { get; set; } = string.Empty;
    public string TargetSubsystem { get; set; } = string.Empty;
    public string DirectiveType { get; set; } = string.Empty;
    public string PayloadJson { get; set; } = "{}";
    public string IdempotencyKey { get; set; } = string.Empty;
    public string Status { get; set; } = "PENDING";
    public string ResponseJson { get; set; } = "{}";
    public bool IsReversible { get; set; }
    public string RollbackPayloadJson { get; set; } = "{}";
    public string Signature { get; set; } = string.Empty;
    public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public bool IsSimulation { get; set; }
    public DateTime? RolledBackAt { get; set; }
}

public sealed class SystemicIncident
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string IncidentId { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = "LOW";
    public string ControlLoop { get; set; } = string.Empty;
    public string RelatedDecisionIds { get; set; } = "[]";
    public string RelatedDirectiveIds { get; set; } = "[]";
    public string AffectedEntities { get; set; } = "[]";
    public string Status { get; set; } = "OPEN";
    public string ResolutionNotes { get; set; } = string.Empty;
    public string EvidencePacketId { get; set; } = string.Empty;
    public DateTime OpenedAt { get; set; } = DateTime.UtcNow;
    public bool IsSimulation { get; set; }
    public DateTime? ResolvedAt { get; set; }
}

public sealed class SystemicEvidencePacket
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string PacketId { get; set; } = string.Empty;
    public string PacketType { get; set; } = string.Empty;
    public string TriggerEvent { get; set; } = string.Empty;
    public string ContentJson { get; set; } = "{}";
    public string ContentHash { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public string RelatedSignalIds { get; set; } = "[]";
    public string RelatedDecisionIds { get; set; } = "[]";
    public string RelatedDirectiveIds { get; set; } = "[]";
    public string RelatedIncidentIds { get; set; } = "[]";
    public string ModeAtGeneration { get; set; } = string.Empty;
    public double SriAtGeneration { get; set; }
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public bool IsSimulation { get; set; }
    public DateTime RetainUntil { get; set; } = DateTime.UtcNow.AddDays(2555);
}

/// <summary>Persisted stability report record (reporting persistence).</summary>
public sealed class GsscStabilityReportRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string ReportId { get; set; } = string.Empty;
    public string ReportType { get; set; } = string.Empty;
    public string Period { get; set; } = string.Empty;
    public string PayloadJson { get; set; } = "{}";
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>Persisted report subscription record (reporting persistence).</summary>
public sealed class GsscReportSubscriptionRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string SubscriptionId { get; set; } = string.Empty;
    public string SubscriberId { get; set; } = string.Empty;
    public string ReportType { get; set; } = string.Empty;
    public string Frequency { get; set; } = string.Empty;
    public string DeliveryChannel { get; set; } = string.Empty;
    public string DeliveryTarget { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public bool IsActive { get; set; } = true;
}
