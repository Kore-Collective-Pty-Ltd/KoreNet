namespace Hummingbird.Module.Services;

public interface IHummingbirdService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Trace Operations
    Task<TraceResult> CreateTraceAsync(CreateTraceRequest request);
    Task<TraceInfo> GetTraceAsync(string traceId);
    Task<IEnumerable<TraceInfo>> QueryTracesAsync(TraceQueryRequest request);
    Task<bool> CompleteTraceAsync(string traceId, TraceCompletionData data);
    
    // Span Operations
    Task<SpanResult> StartSpanAsync(StartSpanRequest request);
    Task<bool> EndSpanAsync(string spanId, SpanEndData data);
    Task<SpanInfo> GetSpanAsync(string spanId);
    Task<IEnumerable<SpanInfo>> GetSpansForTraceAsync(string traceId);
    Task<bool> AddSpanEventAsync(string spanId, SpanEvent spanEvent);
    
    // API/Gateway Tracing (Hummingbird specialization)
    Task<ApiTraceResult> TraceApiRequestAsync(ApiTraceRequest request);
    Task<GatewayTraceResult> TraceGatewayRequestAsync(GatewayTraceRequest request);
    Task<IEnumerable<ApiTraceInfo>> GetApiTracesAsync(string endpoint, DateTime? from = null, DateTime? to = null);
    
    // Level-based Tracing (L1-L6)
    Task<LevelTraceResult> CreateLevelTraceAsync(int level, LevelTraceRequest request);
    Task<IEnumerable<LevelTraceInfo>> GetLevelTracesAsync(string transactionId, int? level = null);
    Task<DetailedLevelTrace> GetDetailedLevelTraceAsync(string traceId, int level);
    
    // Performance Metrics
    Task<PerformanceMetrics> GetPerformanceMetricsAsync(string? endpoint = null, DateTime? from = null, DateTime? to = null);
    Task<LatencyAnalysis> AnalyzeLatencyAsync(string traceId);
    Task<IEnumerable<BottleneckInfo>> IdentifyBottlenecksAsync(BottleneckQueryRequest request);
    
    // Behavioral Analysis
    Task<BehavioralAnalysis> AnalyzeBehaviorAsync(string transactionId);
    Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request);
    
    // Export & Reporting
    Task<TraceExportResult> ExportTracesAsync(TraceExportRequest request);
    Task<TraceReport> GenerateTraceReportAsync(string transactionId, ReportOptions options);
}

// Request/Response Records
public record CreateTraceRequest(string TransactionId, string ServiceName, string OperationType, Dictionary<string, object>? Metadata = null);
public record TraceResult(bool Success, string TraceId, DateTime StartTime, string? ErrorMessage);
public record TraceInfo(string TraceId, string TransactionId, string ServiceName, string OperationType, DateTime StartTime, DateTime? EndTime, string Status, TimeSpan? Duration, Dictionary<string, object> Metadata, IEnumerable<SpanInfo> Spans);
public record TraceQueryRequest(string? TransactionId = null, string? ServiceName = null, DateTime? From = null, DateTime? To = null, string? Status = null, int Limit = 100, int Offset = 0);
public record TraceCompletionData(string Status, Dictionary<string, object>? FinalMetadata = null, string? ErrorMessage = null);

public record StartSpanRequest(string TraceId, string SpanName, string? ParentSpanId = null, Dictionary<string, object>? Attributes = null);
public record SpanResult(bool Success, string SpanId, DateTime StartTime, string? ErrorMessage);
public record SpanEndData(string Status, Dictionary<string, object>? FinalAttributes = null, string? ErrorMessage = null);
public record SpanInfo(string SpanId, string TraceId, string SpanName, string? ParentSpanId, DateTime StartTime, DateTime? EndTime, string Status, TimeSpan? Duration, Dictionary<string, object> Attributes, IEnumerable<SpanEvent> Events);
public record SpanEvent(string Name, DateTime Timestamp, Dictionary<string, object>? Attributes = null);

public record ApiTraceRequest(string Endpoint, string Method, string RequestId, Dictionary<string, string> Headers, string? RequestBody = null, string? ClientIp = null);
public record ApiTraceResult(bool Success, string TraceId, string SpanId, DateTime Timestamp, string? ErrorMessage);
public record ApiTraceInfo(string TraceId, string Endpoint, string Method, int StatusCode, TimeSpan Duration, DateTime Timestamp, string? ErrorMessage);

public record GatewayTraceRequest(string GatewayId, string UpstreamService, string DownstreamService, string RequestId, Dictionary<string, object>? RoutingInfo = null);
public record GatewayTraceResult(bool Success, string TraceId, string GatewaySpanId, DateTime Timestamp, string? ErrorMessage);

public record LevelTraceRequest(string TransactionId, string ServiceName, string Operation, Dictionary<string, object> Data, string? ParentTraceId = null);
public record LevelTraceResult(bool Success, string TraceId, int Level, DateTime Timestamp, string? ErrorMessage);
public record LevelTraceInfo(string TraceId, int Level, string TransactionId, string ServiceName, string Operation, DateTime Timestamp, Dictionary<string, object> Data);
public record DetailedLevelTrace(string TraceId, int Level, string TransactionId, IEnumerable<TraceStep> Steps, Dictionary<string, object> FullData, DateTime StartTime, DateTime? EndTime, TimeSpan? Duration);
public record TraceStep(int StepNumber, string Operation, DateTime Timestamp, string Status, Dictionary<string, object> Data);

public record PerformanceMetrics(string? Endpoint, DateTime From, DateTime To, double AvgLatencyMs, double P50LatencyMs, double P95LatencyMs, double P99LatencyMs, long TotalRequests, long ErrorCount, double ErrorRate, double Throughput);
public record LatencyAnalysis(string TraceId, TimeSpan TotalDuration, IEnumerable<LatencyBreakdown> Breakdown, string? Bottleneck);
public record LatencyBreakdown(string SpanName, TimeSpan Duration, double PercentageOfTotal);

public record BottleneckQueryRequest(string? ServiceName = null, DateTime? From = null, DateTime? To = null, double ThresholdMs = 1000);
public record BottleneckInfo(string ServiceName, string Operation, double AvgLatencyMs, int OccurrenceCount, string Severity);

public record BehavioralAnalysis(string TransactionId, string Pattern, double Confidence, IEnumerable<BehaviorIndicator> Indicators, string RiskLevel);
public record BehaviorIndicator(string Name, string Value, double Weight);
public record AnomalyDetectionRequest(string? ServiceName = null, DateTime? From = null, DateTime? To = null, double SensitivityThreshold = 0.8);
public record AnomalyDetectionResult(bool AnomaliesDetected, IEnumerable<AnomalyInfo> Anomalies);
public record AnomalyInfo(string TraceId, string Type, double Score, DateTime DetectedAt, string Description);

public record TraceExportRequest(IEnumerable<string>? TraceIds = null, DateTime? From = null, DateTime? To = null, string Format = "json");
public record TraceExportResult(bool Success, string? FilePath, byte[]? Data, string Format, int TraceCount, string? ErrorMessage);
public record ReportOptions(bool IncludeSpans = true, bool IncludeMetrics = true, bool IncludeBehavioralAnalysis = true, string Format = "pdf");
public record TraceReport(string TransactionId, string ReportId, byte[] Content, string Format, DateTime GeneratedAt);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, long ActiveTraces, long TotalTracesProcessed);
