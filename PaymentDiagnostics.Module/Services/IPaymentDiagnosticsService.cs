namespace PaymentDiagnostics.Module.Services;

public interface IPaymentDiagnosticsService
{
    Task<TraceResultDto> TracePaymentAsync(string paymentId, string correlationId, CancellationToken ct = default);
    Task<FailureAnalysisResultDto> AnalyseFailureAsync(FailureAnalysisRequestDto request, CancellationToken ct = default);
    Task<ReconciliationDiffResultDto> GetReconciliationDiffAsync(ReconciliationDiffRequestDto request, CancellationToken ct = default);
    Task<CorridorHealthResultDto> GetCorridorHealthAsync(string corridorId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<CorridorHealthResultDto>> GetAllCorridorHealthAsync(string correlationId, CancellationToken ct = default);
    Task<SlaReportDto> GetSlaReportAsync(SlaReportRequestDto request, CancellationToken ct = default);
    Task<PaymentLatencyProfileDto> GetLatencyProfileAsync(string corridorId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
    Task<ErrorPatternAnalysisDto> AnalyseErrorPatternsAsync(ErrorPatternRequestDto request, CancellationToken ct = default);
    Task<RetryEligibilityResultDto> CheckRetryEligibilityAsync(string paymentId, string correlationId, CancellationToken ct = default);
    Task<DiagnosticsBundleDto> GenerateDiagnosticsBundleAsync(string paymentId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<PaymentHopDto>> GetPaymentHopsAsync(string paymentId, string correlationId, CancellationToken ct = default);
    Task<ThroughputReportDto> GetThroughputReportAsync(ThroughputReportRequestDto request, CancellationToken ct = default);
    Task<AnomalyReportDto> DetectPaymentAnomaliesAsync(AnomalyReportRequestDto request, CancellationToken ct = default);
}

public record TraceResultDto(bool Found, string PaymentId, string Status, IReadOnlyList<PaymentHopDto> Hops, IReadOnlyList<string> Logs, decimal TotalProcessingMs, string? FailureReason);
public record PaymentHopDto(int Sequence, string ServiceName, string Status, DateTime Timestamp, decimal ProcessingMs, string? ErrorCode, string? ErrorMessage);
public record FailureAnalysisRequestDto(string PaymentId, string CorrelationId);
public record FailureAnalysisResultDto(bool Success, string PaymentId, string FailureCategory, string RootCause, IReadOnlyList<string> ContributingFactors, string RecommendedAction, bool IsRetryable, string? ErrorMessage);
public record ReconciliationDiffRequestDto(string CorridorId, DateTime SettlementDate, string CorrelationId);
public record ReconciliationDiffResultDto(bool Success, string CorridorId, DateTime SettlementDate, int TotalRecords, int MatchedRecords, int UnmatchedRecords, IReadOnlyList<ReconciliationDiffEntryDto> Diffs);
public record ReconciliationDiffEntryDto(string PaymentId, string DiffType, decimal ExpectedAmount, decimal ActualAmount, string Currency, string Details);
public record CorridorHealthResultDto(string CorridorId, string Status, decimal SuccessRatePct, decimal AvgProcessingMs, int ActivePayments, int PendingSettlements, DateTime LastChecked);
public record SlaReportRequestDto(string CorridorId, DateTime From, DateTime To, string CorrelationId);
public record SlaReportDto(string CorridorId, decimal SlaTargetMs, decimal P50LatencyMs, decimal P95LatencyMs, decimal P99LatencyMs, decimal SlaCompliancePct, int TotalPayments, int BreachedPayments, DateTime From, DateTime To);
public record PaymentLatencyProfileDto(string CorridorId, IReadOnlyList<LatencyBucketDto> Buckets, decimal P50Ms, decimal P95Ms, decimal P99Ms, decimal MaxMs, DateTime From, DateTime To);
public record LatencyBucketDto(string BucketRange, int Count, decimal Percentage);
public record ErrorPatternRequestDto(string? CorridorId, DateTime From, DateTime To, string CorrelationId);
public record ErrorPatternAnalysisDto(IReadOnlyList<ErrorPatternDto> Patterns, int TotalErrors, DateTime From, DateTime To);
public record ErrorPatternDto(string ErrorCode, string ErrorCategory, int Count, decimal Percentage, DateTime FirstOccurrence, DateTime LastOccurrence, IReadOnlyList<string> AffectedCorridors);
public record RetryEligibilityResultDto(bool IsEligible, string PaymentId, string? IneligibilityReason, int RetryCount, int MaxRetries, DateTime? EarliestRetryAt);
public record DiagnosticsBundleDto(string PaymentId, TraceResultDto Trace, FailureAnalysisResultDto? FailureAnalysis, IReadOnlyList<string> RelatedPayments, IDictionary<string, string> EnvSnapshot, DateTime GeneratedAt);
public record ThroughputReportRequestDto(string? CorridorId, DateTime From, DateTime To, string Granularity, string CorrelationId);
public record ThroughputReportDto(IReadOnlyList<ThroughputDataPointDto> DataPoints, decimal PeakTps, decimal AvgTps, decimal TotalVolume, string Currency, DateTime From, DateTime To);
public record ThroughputDataPointDto(DateTime Timestamp, decimal Tps, decimal Volume, int Count);
public record AnomalyReportRequestDto(string? CorridorId, DateTime From, DateTime To, string CorrelationId);
public record AnomalyReportDto(IReadOnlyList<PaymentAnomalyDto> Anomalies, int TotalAnalyzed, DateTime From, DateTime To);
public record PaymentAnomalyDto(string PaymentId, string AnomalyType, string Severity, string Description, DateTime DetectedAt);
