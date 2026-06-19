using System;
using System.Collections.Generic;

namespace KoreNet.JPM.VisibilityGodMode.Models
{
    public enum VisibilityLevel
    {
        None,
        Limited,
        Standard,
        Full,
        GodMode
    }

    public enum APOState
    {
        PENDING = 0,
        VISIBLE = 1,
        DEPENDABLE = 2,
        AVAILABLE = 3,
        SPENDABLE = 4
    }

    public enum StageStatus
    {
        Pending,
        InProgress,
        Completed,
        Failed
    }

    public class TransactionVisibility
    {
        public string TransactionId { get; set; } = string.Empty;
        public VisibilityLevel Level { get; set; }
        public APOState APOState { get; set; }
        public List<string> ViewableBy { get; set; } = new();
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public TimeSpan ProcessingTime { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastUpdated { get; set; }
        public AllTracesResult? Traces { get; set; }
    }

    public class VisibilityResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public TransactionVisibility? Visibility { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class VisibilitySearchQuery
    {
        public string? AccountId { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public VisibilityLevel? Level { get; set; }
        public APOState? APOState { get; set; }
        public int? Limit { get; set; }
    }

    public class VisibilitySearchResult
    {
        public bool Success { get; set; }
        public List<TransactionVisibility>? Results { get; set; }
        public int TotalCount { get; set; }
        public VisibilitySearchQuery? Query { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class TimelineEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Description { get; set; } = string.Empty;
        public Dictionary<string, object>? Details { get; set; }
    }

    public class VisibilityTimelineResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public List<TimelineEvent>? Events { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AggregateQuery
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string? AccountId { get; set; }
    }

    public class VisibilityAggregate
    {
        public int TotalTransactions { get; set; }
        public Dictionary<VisibilityLevel, int> ByLevel { get; set; } = new();
        public Dictionary<APOState, int> ByAPOState { get; set; } = new();
        public decimal TotalVolume { get; set; }
        public TimeSpan AverageProcessingTime { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class VisibilityAggregateResult
    {
        public bool Success { get; set; }
        public VisibilityAggregate? Aggregate { get; set; }
        public AggregateQuery? Query { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ExportRequest
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public string? AccountId { get; set; }
        public string Format { get; set; } = "JSON";
        public int? MaxRecords { get; set; }
    }

    public class VisibilityExport
    {
        public string ExportId { get; set; } = string.Empty;
        public string Format { get; set; } = string.Empty;
        public int RecordCount { get; set; }
        public List<TransactionVisibility>? Data { get; set; }
        public DateTime GeneratedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    public class VisibilityExportResult
    {
        public bool Success { get; set; }
        public string ExportId { get; set; } = string.Empty;
        public int RecordCount { get; set; }
        public string? DownloadUrl { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOStateRecord
    {
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastTransitionAt { get; set; }
        public List<APOTransition>? TransitionHistory { get; set; }
    }

    public class APOTransition
    {
        public APOState FromState { get; set; }
        public APOState ToState { get; set; }
        public string? Reason { get; set; }
        public DateTime TransitionedAt { get; set; }
    }

    public class APOStateResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public APOStateRecord? StateRecord { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOPipeline
    {
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public List<APOStage> Stages { get; set; } = new();
        public DateTime EstimatedCompletionTime { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class APOStage
    {
        public APOState State { get; set; }
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public StageStatus Status { get; set; }
        public TimeSpan Duration { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class APOPipelineResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public APOPipeline? Pipeline { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOTransitionResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public APOState FromState { get; set; }
        public APOState ToState { get; set; }
        public DateTime TransitionedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOMetrics
    {
        public string AccountId { get; set; } = string.Empty;
        public int TotalTransactions { get; set; }
        public Dictionary<APOState, int> StateDistribution { get; set; } = new();
        public Dictionary<string, TimeSpan> AverageTransitionTimes { get; set; } = new();
        public decimal TotalPendingAmount { get; set; }
        public decimal TotalVisibleAmount { get; set; }
        public decimal TotalDependableAmount { get; set; }
        public decimal TotalAvailableAmount { get; set; }
        public decimal TotalSpendableAmount { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class APOMetricsResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public APOMetrics? Metrics { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class APOForecast
    {
        public APOState FromState { get; set; }
        public APOState ToState { get; set; }
        public DateTime EstimatedTransitionTime { get; set; }
        public decimal Confidence { get; set; }
    }

    public class APOForecastResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public List<APOForecast>? Forecasts { get; set; }
        public DateTime EstimatedSpendableTime { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class TraceResult
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public List<HummingbirdTrace>? HummingbirdTraces { get; set; }
        public List<SniffSniffTrace>? SniffSniffTraces { get; set; }
        public List<DeepLedgerTrace>? DeepLedgerTraces { get; set; }
        public DownstreamTrace? DownstreamTrace { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AllTracesResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public List<HummingbirdTrace>? HummingbirdTraces { get; set; }
        public List<SniffSniffTrace>? SniffSniffTraces { get; set; }
        public List<DeepLedgerTrace>? DeepLedgerTraces { get; set; }
        public DownstreamTrace? DownstreamTrace { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HummingbirdTrace
    {
        public int Level { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string AnalysisType { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public List<TraceFinding>? Findings { get; set; }
        public int Score { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class SniffSniffTrace
    {
        public int Level { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public string MonitoringType { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public PacketAnalysis? PacketAnalysis { get; set; }
        public NetworkMetrics? NetworkMetrics { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class DeepLedgerTrace
    {
        public int Level { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TraceType { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public List<LedgerTraceEntry>? LedgerEntries { get; set; }
        public string ReconciliationStatus { get; set; } = string.Empty;
        public string AuditHash { get; set; } = string.Empty;
    }

    public class DownstreamTrace
    {
        public string TraceId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public List<TraceHop>? Hops { get; set; }
        public TimeSpan TotalLatency { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class TraceFinding
    {
        public string Category { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public decimal Confidence { get; set; }
    }

    public class PacketAnalysis
    {
        public int TotalPackets { get; set; }
        public int AnalyzedPackets { get; set; }
        public int SuspiciousPackets { get; set; }
        public int DroppedPackets { get; set; }
        public string EncryptionStatus { get; set; } = string.Empty;
        public bool IntegrityVerified { get; set; }
        public Dictionary<string, int> ProtocolBreakdown { get; set; } = new();
    }

    public class NetworkMetrics
    {
        public TimeSpan Latency { get; set; }
        public long Throughput { get; set; }
        public decimal PacketLoss { get; set; }
        public TimeSpan Jitter { get; set; }
    }

    public class LedgerTraceEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string LedgerName { get; set; } = string.Empty;
        public string ServerNode { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class TraceHop
    {
        public int HopNumber { get; set; }
        public string System { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public TimeSpan Latency { get; set; }
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object>? Details { get; set; }
    }

    public class TraceComparisonResult
    {
        public bool Success { get; set; }
        public string TransactionId1 { get; set; } = string.Empty;
        public string TransactionId2 { get; set; } = string.Empty;
        public AllTracesResult? Traces1 { get; set; }
        public AllTracesResult? Traces2 { get; set; }
        public List<TraceDifference>? Differences { get; set; }
        public DateTime ComparedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class TraceDifference
    {
        public string Field { get; set; } = string.Empty;
        public string Value1 { get; set; } = string.Empty;
        public string Value2 { get; set; } = string.Empty;
    }

    public class CinematicReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public List<ReportSection>? Sections { get; set; }
        public ReportMetadata? Metadata { get; set; }
    }

    public class ReportSection
    {
        public string SectionId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public int Order { get; set; }
        public Dictionary<string, object>? Content { get; set; }
    }

    public class ReportMetadata
    {
        public string GeneratedBy { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public string Classification { get; set; } = string.Empty;
        public TimeSpan RetentionPeriod { get; set; }
        public string DigitalSignature { get; set; } = string.Empty;
        public string[]? NotarizedBy { get; set; }
    }

    public class CinematicReportResult
    {
        public bool Success { get; set; }
        public string ReportId { get; set; } = string.Empty;
        public CinematicReport? Report { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CinematicReportSummary
    {
        public string ReportId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public int SectionCount { get; set; }
    }

    public class ComprehensiveReportRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SenderAccount { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string ReceiverName { get; set; } = string.Empty;
        public bool IncludeTransactionCore { get; set; } = true;
        public bool IncludeHummingbird { get; set; } = true;
        public bool IncludeSniffSniff { get; set; } = true;
        public bool IncludeDeepLedger { get; set; } = true;
        public bool IncludeDownstream { get; set; } = true;
        public bool IncludeCompliance { get; set; } = true;
        public bool IncludeMessaging { get; set; } = true;
        public bool IncludeLedgerPostings { get; set; } = true;
        public string? Classification { get; set; }
    }
}
