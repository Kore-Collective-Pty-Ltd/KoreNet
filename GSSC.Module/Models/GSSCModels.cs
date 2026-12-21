namespace GSSC.Module.Models;

public enum StabilityMode
{
    NORMAL,
    ELEVATED,
    HIGH,
    CRITICAL
}

public enum RiskTier
{
    NORMAL,
    ELEVATED,
    HIGH,
    CRITICAL
}

public enum ControlLoop
{
    LiquidityStability,
    SettlementCongestion,
    AssetIntegrity,
    IdentityPrivilege,
    OnboardingRisk,
    SovereignConstraint
}

public enum DirectiveTarget
{
    ALIE,
    RailsRouter,
    AssetEngine,
    OnboardingOrchestrator,
    IAMPolicyEngine,
    MonitoringAlerting
}

public enum SignalCategory
{
    AssetRisk,
    LiquidityHealth,
    RailReliability,
    IdentityAnomaly,
    SovereignConstraint,
    OnboardingPressure,
    SettlementCongestion,
    ReconciliationDrift,
    RedemptionPressure,
    CrossIntegrationDependency,
    IncidentFeed,
    HumanEscalation
}

public enum DecisionStatus
{
    PENDING,
    POLICY_CHECK,
    APPROVED,
    EXECUTING,
    COMPLETED,
    REJECTED,
    ROLLED_BACK
}

public enum DirectiveStatus
{
    PENDING,
    DISPATCHED,
    ACKNOWLEDGED,
    COMPLETED,
    FAILED,
    ROLLED_BACK
}

public sealed record IngestSignalRequest(
    string Source,
    string SignalType,
    string Category,
    double Value,
    string Unit,
    string Severity,
    string? AssetId,
    string? EntityId,
    string? RailId,
    string? Jurisdiction,
    Dictionary<string, object>? Metadata);

public sealed record IngestSignalBatchRequest(List<IngestSignalRequest> Signals);

public sealed record SRISnapshot(
    string IndexId,
    double OverallScore,
    double AssetRiskScore,
    double LiquidityHealthScore,
    double RailReliabilityScore,
    double DependencyFragilityScore,
    double IdentityAnomalyScore,
    double SovereignConstraintScore,
    string RiskTier,
    Dictionary<string, double> Components,
    DateTime ComputedAt);

public sealed record ModeTransitionRequest(
    string TargetMode,
    string Reason,
    string AuthorizedBy);

public sealed record ModeSnapshot(
    string ModeId,
    string Mode,
    string PreviousMode,
    string TriggerReason,
    double SriAtTransition,
    string AuthorizedBy,
    DateTime TransitionedAt);

public sealed record DecisionRecord(
    string DecisionId,
    string DecisionType,
    string ControlLoop,
    string Condition,
    List<string> RecommendedActions,
    string Reasoning,
    string CurrentMode,
    double SriAtDecision,
    bool PolicyApproved,
    bool SovereignValidated,
    bool RollbackFeasible,
    string Status,
    DateTime CreatedAt);

public sealed record DirectiveRecord(
    string DirectiveId,
    string DecisionId,
    string TargetSubsystem,
    string DirectiveType,
    string Status,
    bool IsReversible,
    DateTime IssuedAt,
    DateTime? CompletedAt);

public sealed record IncidentRecord(
    string IncidentId,
    string Title,
    string Severity,
    string ControlLoop,
    string Status,
    DateTime OpenedAt,
    DateTime? ResolvedAt);

public sealed record EvidencePacketRecord(
    string PacketId,
    string PacketType,
    string TriggerEvent,
    string ModeAtGeneration,
    double SriAtGeneration,
    DateTime GeneratedAt);

public sealed record OverrideRequest(
    string Reason,
    string AuthorizedBy,
    string ApproverOne,
    string ApproverTwo,
    int ExpiryMinutes);

public sealed record StabilityDashboard(
    SRISnapshot CurrentSRI,
    ModeSnapshot CurrentMode,
    List<SRISnapshot> SRITimeline,
    List<LiquidityHeatmapEntry> LiquidityHeatmap,
    List<RailCongestionEntry> RailCongestion,
    List<AssetDriftEntry> AssetDrift,
    List<IdentityAnomalyEntry> IdentityAnomalies,
    List<OnboardingGateEntry> OnboardingGates,
    List<SovereignViolationEntry> SovereignViolations,
    int ActiveIncidents,
    int PendingDecisions,
    int ActiveDirectives);

public sealed record LiquidityHeatmapEntry(
    string AssetId,
    string AssetName,
    double Depth,
    double Fragmentation,
    double ConcentrationRisk,
    string HeatLevel);

public sealed record RailCongestionEntry(
    string RailId,
    string RailName,
    double Backlog,
    double Latency,
    double FailureRate,
    bool IsOperational,
    string CongestionLevel);

public sealed record AssetDriftEntry(
    string AssetId,
    double SupplyDrift,
    double ReconciliationVariance,
    double InvalidSignatureRate,
    double RedemptionFailureRate,
    string IntegrityStatus);

public sealed record IdentityAnomalyEntry(
    string EntityId,
    string AnomalyType,
    double RiskScore,
    DateTime DetectedAt);

public sealed record OnboardingGateEntry(
    string GateId,
    string EntityName,
    string GateStatus,
    string Reason);

public sealed record SovereignViolationEntry(
    string ViolationId,
    string Jurisdiction,
    string ViolationType,
    string Status,
    DateTime DetectedAt);

public sealed record StabilityReport(
    string ReportId,
    string ReportType,
    string Period,
    StabilityReportSummary Summary,
    List<string> RiskContributors,
    List<string> InterventionsExecuted,
    List<string> PreventedIncidents,
    List<string> UnresolvedRisks,
    List<string> PolicyViolations,
    DateTime GeneratedAt);

public sealed record StabilityReportSummary(
    double AverageSRI,
    double PeakSRI,
    string DominantMode,
    int TotalSignals,
    int TotalDecisions,
    int TotalDirectives,
    int TotalIncidents,
    int EvidencePacketsGenerated);

public sealed record ReportSubscriptionRequest(
    string SubscriberId,
    string ReportType,
    string Frequency,
    string DeliveryChannel,
    string DeliveryTarget);

public sealed record SimulationScenario(
    string Name,
    string Description,
    List<IngestSignalRequest> Signals,
    string ExpectedMode,
    List<string> ExpectedActions);

public sealed record SimulationResult(
    string ScenarioName,
    bool Passed,
    string ActualMode,
    List<string> ActualActions,
    List<string> DecisionsMade,
    List<string> DirectivesIssued,
    double FinalSRI,
    string FailureReason,
    TimeSpan Duration);

public sealed record InterventionPolicyEntry(
    string Condition,
    string RequiredMode,
    List<string> AllowedActionTypes,
    string Description);

public sealed record GSSCHealthResponse(
    bool IsHealthy,
    string Version,
    string Module,
    string CurrentMode,
    double CurrentSRI,
    string RiskTier,
    int ActiveSignals,
    int PendingDecisions,
    int ActiveDirectives,
    int OpenIncidents,
    DateTime Timestamp);
