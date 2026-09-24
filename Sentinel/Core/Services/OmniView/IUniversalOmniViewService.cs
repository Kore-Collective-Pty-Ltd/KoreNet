using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.OmniView;

/// <summary>
/// Universal OmniView — Total Global Visibility Layer
/// Real-time cross-system audit, fleet visibility, sovereign intelligence feed
/// Codename: OMNIVIEW-INFINITY — KoreNet Supreme Monitoring Architecture
/// </summary>
public interface IUniversalOmniViewService
{
    Task<OmniViewSnapshot> CaptureGlobalSnapshotAsync(CancellationToken ct = default);
    Task<FleetStatusMatrix> GetFullFleetStatusAsync(CancellationToken ct = default);
    Task<AuditUniverseResult> QueryAuditUniverseAsync(AuditUniverseQuery query, CancellationToken ct = default);
    Task<CrossSystemTraceResult> TraceAcrossSystemsAsync(string correlationId, CancellationToken ct = default);
    Task<RealTimeAlertMatrix> GetRealTimeAlertMatrixAsync(CancellationToken ct = default);
    Task<SovereignIntelFeed> GetSovereignIntelligenceFeedAsync(string jurisdictionCode, CancellationToken ct = default);
    Task<SymbolicAuditResult> RunSymbolicAuditAsync(SymbolicAuditRequest request, CancellationToken ct = default);
    Task<ComplianceUniverseSnapshot> GetComplianceUniverseAsync(CancellationToken ct = default);
    Task<EntityGraphResult> BuildEntityRelationshipGraphAsync(string rootEntityId, int depth = 5, CancellationToken ct = default);
    Task<OmegaHealthReport> GetOmegaSystemHealthAsync(CancellationToken ct = default);
    Task<ParallelScanResult> ExecuteParallelSystemScanAsync(ParallelScanConfig config, CancellationToken ct = default);
    Task<GlobalAuditTrail> GetGlobalAuditTrailAsync(GlobalAuditQuery query, CancellationToken ct = default);
    Task<ThreatIntelMatrix> GetThreatIntelligenceMatrixAsync(CancellationToken ct = default);
    Task<FinancialVisibilityReport> GetGlobalFinancialVisibilityAsync(CancellationToken ct = default);
    Task<AgentActivityFeed> GetAgentActivityFeedAsync(string? agentId = null, CancellationToken ct = default);
    Task<PersonaActivityReport> GetPersonaActivityReportAsync(string personaType, CancellationToken ct = default);
    Task<OmniViewStreamSession> OpenLiveStreamAsync(OmniViewStreamConfig config, CancellationToken ct = default);
    Task<ChainVisibilityReport> GetChainVisibilityReportAsync(string chainId, CancellationToken ct = default);
    Task<UniversalMetricsDashboard> GetUniversalMetricsDashboardAsync(CancellationToken ct = default);
    Task<AuditProofPackage> GenerateAuditProofPackageAsync(string entityId, DateTime from, DateTime to, CancellationToken ct = default);
}

public interface IGlobalAuditService
{
    Task<ImmutableAuditRecord> RecordAuditEventAsync(AuditEvent evt, CancellationToken ct = default);
    Task<ImmutableAuditRecord[]> BatchRecordAuditEventsAsync(AuditEvent[] events, CancellationToken ct = default);
    Task<AuditVerificationResult> VerifyAuditIntegrityAsync(string auditId, CancellationToken ct = default);
    Task<AuditSearchResult> SearchAuditRecordsAsync(AuditSearchQuery query, CancellationToken ct = default);
    Task<AuditSummaryReport> GenerateSummaryReportAsync(string entityId, DateTime from, DateTime to, CancellationToken ct = default);
    Task<CrossBorderAuditReport> GenerateCrossBorderAuditAsync(string[] jurisdictions, DateTime from, DateTime to, CancellationToken ct = default);
    Task<RegulatorySubmissionPackage> PrepareRegulatorySubmissionAsync(RegulatorySubmissionRequest req, CancellationToken ct = default);
    Task<AuditAlertResult> TriggerAuditAlertAsync(string auditId, string alertType, CancellationToken ct = default);
    Task<ChainAuditMap> MapAuditChainAsync(string entityId, CancellationToken ct = default);
    Task<AuditArchiveResult> ArchiveAuditRecordsAsync(AuditArchiveRequest req, CancellationToken ct = default);
}

// ═══════════════════════════════════════════════════════════════════
// OMNIVIEW CORE MODELS
// ═══════════════════════════════════════════════════════════════════

public class OmniViewSnapshot
{
    public string SnapshotId { get; set; } = Guid.NewGuid().ToString();
    public DateTime CapturedAt { get; set; } = DateTime.UtcNow;
    public int TotalActiveAgents { get; set; }
    public int TotalActiveSessions { get; set; }
    public int TotalAlerts { get; set; }
    public int TotalTransactionsInFlight { get; set; }
    public decimal TotalValueInFlight { get; set; }
    public string PrimaryHealthStatus { get; set; } = string.Empty;
    public Dictionary<string, SystemNodeStatus> NodeStatuses { get; set; } = new();
    public Dictionary<string, int> ActiveFleetsByType { get; set; } = new();
    public List<string> CriticalAlerts { get; set; } = new();
    public SovereignStateSnapshot SovereignState { get; set; } = new();
    public OmniViewMetrics Metrics { get; set; } = new();
}

public class SovereignStateSnapshot
{
    public string SovereignAuthorityId { get; set; } = string.Empty;
    public string SovereignLevel { get; set; } = "OMEGA";
    public bool IsGolive { get; set; }
    public int ActiveJurisdictions { get; set; }
    public string LICKStatus { get; set; } = string.Empty;
    public DateTime LastSovereignValidation { get; set; }
}

public class OmniViewMetrics
{
    public double GlobalThroughputTps { get; set; }
    public double GlobalLatencyMs { get; set; }
    public double GlobalAvailability { get; set; }
    public double ComplianceScore { get; set; }
    public double SecurityScore { get; set; }
    public double QuantumReadinessScore { get; set; }
}

public class SystemNodeStatus
{
    public string NodeId { get; set; } = string.Empty;
    public string NodeType { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double HealthScore { get; set; }
    public DateTime LastHeartbeat { get; set; }
    public Dictionary<string, string> Labels { get; set; } = new();
}

public class FleetStatusMatrix
{
    public string MatrixId { get; set; } = Guid.NewGuid().ToString();
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public List<FleetUnit> AllFleets { get; set; } = new();
    public Dictionary<string, int> FleetCountByType { get; set; } = new();
    public Dictionary<string, double> FleetHealthByType { get; set; } = new();
    public List<string> DegradedFleets { get; set; } = new();
    public FleetCapacityReport CapacityReport { get; set; } = new();
}

public class FleetUnit
{
    public string FleetId { get; set; } = Guid.NewGuid().ToString();
    public string FleetType { get; set; } = string.Empty;
    public string FleetName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public int ActiveAgents { get; set; }
    public int TotalCapacity { get; set; }
    public double Utilization { get; set; }
    public string Region { get; set; } = string.Empty;
    public string SovereignAuthority { get; set; } = string.Empty;
    public List<string> Capabilities { get; set; } = new();
    public DateTime DeployedAt { get; set; }
    public DateTime LastActivity { get; set; }
}

public class FleetCapacityReport
{
    public int TotalAgentSlots { get; set; }
    public int UsedAgentSlots { get; set; }
    public double GlobalUtilization { get; set; }
    public List<string> OverloadedFleets { get; set; } = new();
    public List<string> IdleFleets { get; set; } = new();
}

public class AuditUniverseQuery
{
    public DateTime From { get; set; } = DateTime.UtcNow.AddDays(-30);
    public DateTime To { get; set; } = DateTime.UtcNow;
    public List<string> EntityIds { get; set; } = new();
    public List<string> EventTypes { get; set; } = new();
    public List<string> Jurisdictions { get; set; } = new();
    public string? SearchText { get; set; }
    public int PageSize { get; set; } = 100;
    public int PageOffset { get; set; }
    public bool IncludeChainProof { get; set; }
}

public class AuditUniverseResult
{
    public long TotalRecords { get; set; }
    public List<UniversalAuditRecord> Records { get; set; } = new();
    public Dictionary<string, int> RecordsByType { get; set; } = new();
    public Dictionary<string, int> RecordsByJurisdiction { get; set; } = new();
    public bool IsComplete { get; set; }
    public string? ContinuationToken { get; set; }
}

public class UniversalAuditRecord
{
    public string AuditId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string SubjectId { get; set; } = string.Empty;
    public string ActorId { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string ImmutableHash { get; set; } = string.Empty;
    public string? BlockchainProof { get; set; }
    public Dictionary<string, object> Details { get; set; } = new();
    public string SovereignSignature { get; set; } = string.Empty;
    public string LICKHash { get; set; } = string.Empty;
}

public class CrossSystemTraceResult
{
    public string CorrelationId { get; set; } = string.Empty;
    public List<TraceHop> Hops { get; set; } = new();
    public TimeSpan TotalDuration { get; set; }
    public List<string> SystemsCrossed { get; set; } = new();
    public Dictionary<string, string> PerSystemStatus { get; set; } = new();
    public bool IsComplete { get; set; }
    public string? AnomalyDetected { get; set; }
}

public class TraceHop
{
    public string HopId { get; set; } = string.Empty;
    public string SystemName { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Operation { get; set; } = string.Empty;
    public DateTime EnteredAt { get; set; }
    public DateTime? ExitedAt { get; set; }
    public TimeSpan Duration { get; set; }
    public string Status { get; set; } = string.Empty;
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class RealTimeAlertMatrix
{
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public int CriticalCount { get; set; }
    public int HighCount { get; set; }
    public int MediumCount { get; set; }
    public int LowCount { get; set; }
    public List<LiveAlert> CriticalAlerts { get; set; } = new();
    public List<LiveAlert> HighAlerts { get; set; } = new();
    public Dictionary<string, int> AlertsBySystem { get; set; } = new();
    public bool EscalationRequired { get; set; }
    public string? SovereignNotificationStatus { get; set; }
}

public class LiveAlert
{
    public string AlertId { get; set; } = Guid.NewGuid().ToString();
    public string Severity { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public string AffectedSystem { get; set; } = string.Empty;
    public string? AffectedEntityId { get; set; }
    public DateTime TriggeredAt { get; set; }
    public bool RequiresSovereignAction { get; set; }
    public string? AutoRemediationStatus { get; set; }
}

public class SovereignIntelFeed
{
    public string JurisdictionCode { get; set; } = string.Empty;
    public DateTime FeedTimestamp { get; set; } = DateTime.UtcNow;
    public List<SovereignIntelItem> Items { get; set; } = new();
    public Dictionary<string, string> JurisdictionalAlerts { get; set; } = new();
    public string RegulatoryStatus { get; set; } = string.Empty;
    public List<string> ActiveSanctions { get; set; } = new();
    public string SovereignComplianceScore { get; set; } = string.Empty;
}

public class SovereignIntelItem
{
    public string ItemId { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Headline { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public string RegulatoryBody { get; set; } = string.Empty;
    public DateTime PublishedAt { get; set; }
    public string Severity { get; set; } = string.Empty;
    public string ActionRequired { get; set; } = string.Empty;
}

public class SymbolicAuditRequest
{
    public string AuditSubject { get; set; } = string.Empty;
    public string SymbolicLanguage { get; set; } = "KoreSymbolic-v3";
    public List<string> AuditRules { get; set; } = new();
    public DateTime From { get; set; } = DateTime.UtcNow.AddDays(-90);
    public DateTime To { get; set; } = DateTime.UtcNow;
    public bool IncludeQuantumProof { get; set; } = true;
    public bool IncludeSovereignAttestation { get; set; } = true;
}

public class SymbolicAuditResult
{
    public string AuditId { get; set; } = Guid.NewGuid().ToString();
    public string AuditSubject { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public double ComplianceScore { get; set; }
    public List<SymbolicRuleResult> RuleResults { get; set; } = new();
    public string SymbolicProof { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
}

public class SymbolicRuleResult
{
    public string RuleId { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public string Evidence { get; set; } = string.Empty;
    public string SymbolicExpression { get; set; } = string.Empty;
}

public class ComplianceUniverseSnapshot
{
    public DateTime SnapshotAt { get; set; } = DateTime.UtcNow;
    public double GlobalComplianceScore { get; set; }
    public Dictionary<string, double> ComplianceByFramework { get; set; } = new();
    public Dictionary<string, double> ComplianceByJurisdiction { get; set; } = new();
    public int TotalEntitiesMonitored { get; set; }
    public int EntitiesFullyCompliant { get; set; }
    public int EntitiesRequiringAttention { get; set; }
    public List<string> CriticalNonCompliances { get; set; } = new();
    public string NextRegulatoryDeadline { get; set; } = string.Empty;
}

public class EntityGraphResult
{
    public string RootEntityId { get; set; } = string.Empty;
    public int TotalNodes { get; set; }
    public int TotalEdges { get; set; }
    public List<EntityGraphNode> Nodes { get; set; } = new();
    public List<EntityGraphEdge> Edges { get; set; } = new();
    public List<string> HighRiskConnections { get; set; } = new();
    public string SanctionsExposure { get; set; } = string.Empty;
}

public class EntityGraphNode
{
    public string NodeId { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    public string DisplayName { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public bool IsSanctioned { get; set; }
    public Dictionary<string, string> Attributes { get; set; } = new();
}

public class EntityGraphEdge
{
    public string FromId { get; set; } = string.Empty;
    public string ToId { get; set; } = string.Empty;
    public string RelationshipType { get; set; } = string.Empty;
    public double Weight { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class OmegaHealthReport
{
    public DateTime ReportAt { get; set; } = DateTime.UtcNow;
    public string OverallStatus { get; set; } = "OPTIMAL";
    public double SystemHealthScore { get; set; }
    public double QuantumLayerHealth { get; set; }
    public double SovereignLayerHealth { get; set; }
    public double BlockchainLayerHealth { get; set; }
    public double AILayerHealth { get; set; }
    public double ComplianceLayerHealth { get; set; }
    public Dictionary<string, double> LayerScores { get; set; } = new();
    public List<string> DegradedComponents { get; set; } = new();
    public string MaintenanceWindow { get; set; } = string.Empty;
}

public class ParallelScanConfig
{
    public int ParallelThreads { get; set; } = 20;
    public int RepeatCount { get; set; } = 40;
    public List<string> TargetSystems { get; set; } = new();
    public string ScanDepth { get; set; } = "DEEP";
    public bool IncludeQuantumLayers { get; set; } = true;
    public bool IncludeBlockchainLayers { get; set; } = true;
    public bool IncludeComplianceLayers { get; set; } = true;
    public TimeSpan ScanTimeout { get; set; } = TimeSpan.FromMinutes(30);
}

public class ParallelScanResult
{
    public string ScanId { get; set; } = Guid.NewGuid().ToString();
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public int SystemsScanned { get; set; }
    public int IssuesFound { get; set; }
    public int CriticalIssues { get; set; }
    public List<ScanFinding> Findings { get; set; } = new();
    public Dictionary<string, ScanSystemResult> PerSystemResults { get; set; } = new();
    public double CoveragePercent { get; set; }
}

public class ScanFinding
{
    public string FindingId { get; set; } = Guid.NewGuid().ToString();
    public string System { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string RemediationAction { get; set; } = string.Empty;
    public bool AutoRemediable { get; set; }
}

public class ScanSystemResult
{
    public string SystemId { get; set; } = string.Empty;
    public bool Healthy { get; set; }
    public int FindingsCount { get; set; }
    public double ScanDurationMs { get; set; }
}

public class GlobalAuditQuery
{
    public DateTime From { get; set; } = DateTime.UtcNow.AddDays(-7);
    public DateTime To { get; set; } = DateTime.UtcNow;
    public List<string> ActorIds { get; set; } = new();
    public List<string> EventCategories { get; set; } = new();
    public string? Severity { get; set; }
    public bool OnlyAnomalies { get; set; }
    public int Limit { get; set; } = 1000;
}

public class GlobalAuditTrail
{
    public long TotalEvents { get; set; }
    public List<UniversalAuditRecord> Events { get; set; } = new();
    public string ChainRootHash { get; set; } = string.Empty;
    public bool Tampered { get; set; }
    public Dictionary<string, long> EventsByCategory { get; set; } = new();
}

public class ThreatIntelMatrix
{
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string ThreatLevel { get; set; } = "MODERATE";
    public List<ThreatVector> ActiveThreats { get; set; } = new();
    public List<string> BlockedActors { get; set; } = new();
    public Dictionary<string, int> ThreatsByCountry { get; set; } = new();
    public Dictionary<string, int> ThreatsByCategory { get; set; } = new();
    public string QuantumThreatStatus { get; set; } = string.Empty;
    public List<string> SovereignAdvisories { get; set; } = new();
}

public class ThreatVector
{
    public string ThreatId { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string OriginCountry { get; set; } = string.Empty;
    public string TargetSystem { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public string MitigationStatus { get; set; } = string.Empty;
}

public class FinancialVisibilityReport
{
    public DateTime ReportAt { get; set; } = DateTime.UtcNow;
    public decimal TotalAssetsUnderView { get; set; }
    public decimal TotalTransactionsToday { get; set; }
    public Dictionary<string, decimal> BalancesByCurrency { get; set; } = new();
    public Dictionary<string, decimal> FlowsByRail { get; set; } = new();
    public Dictionary<string, decimal> ExposureByCounterparty { get; set; } = new();
    public List<string> LargeExposureAlerts { get; set; } = new();
    public double NostroUtilization { get; set; }
}

public class AgentActivityFeed
{
    public DateTime FeedAt { get; set; } = DateTime.UtcNow;
    public List<AgentActivity> Activities { get; set; } = new();
    public Dictionary<string, int> ActivityCountByAgent { get; set; } = new();
    public int TotalActiveAgents { get; set; }
}

public class AgentActivity
{
    public string AgentId { get; set; } = string.Empty;
    public string AgentType { get; set; } = string.Empty;
    public string Persona { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Target { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Status { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
}

public class PersonaActivityReport
{
    public string PersonaType { get; set; } = string.Empty;
    public DateTime ReportAt { get; set; } = DateTime.UtcNow;
    public int TotalPersonas { get; set; }
    public int ActivePersonas { get; set; }
    public List<PersonaStatus> Personas { get; set; } = new();
    public Dictionary<string, int> ActionsByType { get; set; } = new();
}

public class PersonaStatus
{
    public string PersonaId { get; set; } = string.Empty;
    public string PersonaType { get; set; } = string.Empty;
    public string DisplayName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string CurrentTask { get; set; } = string.Empty;
    public double EfficiencyScore { get; set; }
    public DateTime LastActive { get; set; }
}

public class OmniViewStreamConfig
{
    public List<string> SubscribeToSystems { get; set; } = new();
    public List<string> EventFilters { get; set; } = new();
    public string MinSeverity { get; set; } = "LOW";
    public bool IncludeAuditEvents { get; set; } = true;
    public bool IncludeTelemetry { get; set; } = true;
    public bool IncludeSovereignFeed { get; set; } = true;
}

public class OmniViewStreamSession
{
    public string SessionId { get; set; } = Guid.NewGuid().ToString();
    public string StreamEndpoint { get; set; } = string.Empty;
    public string AuthToken { get; set; } = string.Empty;
    public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddHours(8);
    public List<string> SubscribedSystems { get; set; } = new();
}

public class ChainVisibilityReport
{
    public string ChainId { get; set; } = string.Empty;
    public DateTime ReportAt { get; set; } = DateTime.UtcNow;
    public long BlockHeight { get; set; }
    public double TpsLast24h { get; set; }
    public decimal TotalValueLocked { get; set; }
    public int ActiveContracts { get; set; }
    public int ActiveValidators { get; set; }
    public List<string> RecentAnomalies { get; set; } = new();
    public string NetworkHealth { get; set; } = string.Empty;
    public Dictionary<string, object> ChainMetrics { get; set; } = new();
}

public class UniversalMetricsDashboard
{
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, double> KpiScores { get; set; } = new();
    public Dictionary<string, long> CountMetrics { get; set; } = new();
    public Dictionary<string, decimal> FinancialMetrics { get; set; } = new();
    public Dictionary<string, string> StatusMetrics { get; set; } = new();
    public List<MetricAlert> MetricAlerts { get; set; } = new();
}

public class MetricAlert
{
    public string MetricName { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public double CurrentValue { get; set; }
    public double Threshold { get; set; }
    public string Message { get; set; } = string.Empty;
}

public class AuditProofPackage
{
    public string PackageId { get; set; } = Guid.NewGuid().ToString();
    public string EntityId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public string MerkleRoot { get; set; } = string.Empty;
    public string BlockchainAnchorHash { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public int TotalRecords { get; set; }
    public byte[] PackageBytes { get; set; } = Array.Empty<byte>();
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string LICKHash { get; set; } = string.Empty;
}

// ═══════════════════════════════════════════════════════════════════
// GLOBAL AUDIT MODELS
// ═══════════════════════════════════════════════════════════════════

public class AuditEvent
{
    public string EventId { get; set; } = Guid.NewGuid().ToString();
    public string EventType { get; set; } = string.Empty;
    public string ActorId { get; set; } = string.Empty;
    public string ActorRole { get; set; } = string.Empty;
    public string SubjectId { get; set; } = string.Empty;
    public string SubjectType { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Outcome { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public string IPAddress { get; set; } = string.Empty;
    public string SystemId { get; set; } = string.Empty;
    public Dictionary<string, object> Payload { get; set; } = new();
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    public string? ParentEventId { get; set; }
    public string? CorrelationId { get; set; }
}

public class ImmutableAuditRecord
{
    public string RecordId { get; set; } = Guid.NewGuid().ToString();
    public AuditEvent Event { get; set; } = new();
    public string ImmutableHash { get; set; } = string.Empty;
    public string PreviousHash { get; set; } = string.Empty;
    public string BlockchainTxHash { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public long SequenceNumber { get; set; }
    public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
}

public class AuditVerificationResult
{
    public string AuditId { get; set; } = string.Empty;
    public bool IsIntact { get; set; }
    public bool BlockchainVerified { get; set; }
    public bool QuantumSignatureValid { get; set; }
    public string VerificationHash { get; set; } = string.Empty;
    public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
    public string? TamperEvidence { get; set; }
}

public class AuditSearchQuery
{
    public string? Text { get; set; }
    public DateTime? From { get; set; }
    public DateTime? To { get; set; }
    public List<string> ActorIds { get; set; } = new();
    public List<string> SubjectIds { get; set; } = new();
    public List<string> EventTypes { get; set; } = new();
    public List<string> Outcomes { get; set; } = new();
    public int Limit { get; set; } = 100;
    public int Offset { get; set; }
}

public class AuditSearchResult
{
    public long TotalFound { get; set; }
    public List<ImmutableAuditRecord> Records { get; set; } = new();
    public string? NextPageToken { get; set; }
}

public class AuditSummaryReport
{
    public string EntityId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalEvents { get; set; }
    public Dictionary<string, long> EventsByType { get; set; } = new();
    public Dictionary<string, long> EventsByActor { get; set; } = new();
    public Dictionary<string, long> EventsByOutcome { get; set; } = new();
    public List<string> AnomaliesDetected { get; set; } = new();
    public double ComplianceScore { get; set; }
    public string AuditChainRootHash { get; set; } = string.Empty;
}

public class CrossBorderAuditReport
{
    public string[] Jurisdictions { get; set; } = Array.Empty<string>();
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalCrossJurisdictionEvents { get; set; }
    public Dictionary<string, long> EventsByJurisdiction { get; set; } = new();
    public List<CrossBorderAuditEntry> Entries { get; set; } = new();
    public bool FATFCompliant { get; set; }
    public bool BaselIIICompliant { get; set; }
}

public class CrossBorderAuditEntry
{
    public string EntryId { get; set; } = string.Empty;
    public string OriginJurisdiction { get; set; } = string.Empty;
    public string DestinationJurisdiction { get; set; } = string.Empty;
    public decimal Value { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string ComplianceStatus { get; set; } = string.Empty;
}

public class RegulatorySubmissionRequest
{
    public string RegulatoryBodyCode { get; set; } = string.Empty;
    public string SubmissionType { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public DateTime ReportingPeriodStart { get; set; }
    public DateTime ReportingPeriodEnd { get; set; }
    public Dictionary<string, object> AdditionalData { get; set; } = new();
}

public class RegulatorySubmissionPackage
{
    public string SubmissionId { get; set; } = Guid.NewGuid().ToString();
    public string RegulatoryBody { get; set; } = string.Empty;
    public string Format { get; set; } = string.Empty;
    public byte[] PackageBytes { get; set; } = Array.Empty<byte>();
    public string DigitalSignature { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string SubmissionReference { get; set; } = string.Empty;
}

public class AuditAlertResult
{
    public string AlertId { get; set; } = Guid.NewGuid().ToString();
    public string AuditId { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public List<string> NotifiedParties { get; set; } = new();
    public DateTime TriggeredAt { get; set; } = DateTime.UtcNow;
    public bool EscalatedToSovereign { get; set; }
}

public class ChainAuditMap
{
    public string EntityId { get; set; } = string.Empty;
    public List<ChainAuditNode> Chain { get; set; } = new();
    public string RootHash { get; set; } = string.Empty;
    public string TailHash { get; set; } = string.Empty;
    public bool ChainIntact { get; set; }
    public long ChainLength { get; set; }
}

public class ChainAuditNode
{
    public string NodeHash { get; set; } = string.Empty;
    public string PreviousHash { get; set; } = string.Empty;
    public string EventId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Summary { get; set; } = string.Empty;
}

public class AuditArchiveRequest
{
    public string EntityId { get; set; } = string.Empty;
    public DateTime ArchiveBefore { get; set; }
    public string StorageDestination { get; set; } = "COLD_VAULT";
    public bool MaintainProofs { get; set; } = true;
}

public class AuditArchiveResult
{
    public string ArchiveId { get; set; } = Guid.NewGuid().ToString();
    public long RecordsArchived { get; set; }
    public string StorageLocation { get; set; } = string.Empty;
    public string ArchiveMerkleRoot { get; set; } = string.Empty;
    public DateTime ArchivedAt { get; set; } = DateTime.UtcNow;
}
