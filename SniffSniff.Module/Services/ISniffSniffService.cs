namespace SniffSniff.Module.Services;

public interface ISniffSniffService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();

    // Trace operations
    Task<CreateTraceResult> CreateTraceAsync(CreateTraceRequest request, CancellationToken ct = default);
    Task<GetTraceResult> GetTraceAsync(string traceId, CancellationToken ct = default);
    Task<QueryTracesResult> QueryTracesAsync(QueryTracesRequest request, CancellationToken ct = default);

    // Span operations
    Task<StartSpanResult> StartSpanAsync(StartSpanRequest request, CancellationToken ct = default);
    Task<EndSpanResult> EndSpanAsync(EndSpanRequest request, CancellationToken ct = default);
    Task<AddSpanEventResult> AddSpanEventAsync(AddSpanEventRequest request, CancellationToken ct = default);

    // Route tracking
    Task<TrackRouteResult> TrackRouteAsync(TrackRouteRequest request, CancellationToken ct = default);
    Task<GetRouteTraceResult> GetRouteTraceAsync(string routeId, CancellationToken ct = default);

    // Performance analysis
    Task<GetPerformanceMetricsResult> GetPerformanceMetricsAsync(GetPerformanceMetricsRequest request, CancellationToken ct = default);
    Task<AnalyzeBottlenecksResult> AnalyzeBottlenecksAsync(AnalyzeBottlenecksRequest request, CancellationToken ct = default);

    // Alerting
    Task<CreateAlertResult> CreateAlertAsync(CreateAlertRequest request, CancellationToken ct = default);
    Task<GetActiveAlertsResult> GetActiveAlertsAsync(GetActiveAlertsRequest request, CancellationToken ct = default);

    Task<ScanTelemetryResult> ScanTelemetryAsync(double windowMinutes, double threshold, CancellationToken ct = default);
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

// Trace records
public record CreateTraceRequest(string ServiceName, string OperationName, Dictionary<string, string>? Metadata = null);
public record CreateTraceResult(bool Success, string TraceId, string Status, DateTime CreatedAt, string? ErrorMessage);
public record GetTraceResult(bool Success, string TraceId, string ServiceName, string OperationName, string Status, DateTime StartTime, DateTime? EndTime, int SpanCount, string? ErrorMessage);
public record QueryTracesRequest(string? ServiceName = null, string? OperationName = null, int Limit = 100);
public record QueryTracesResult(bool Success, int Count, List<TraceSummary> Traces, string? ErrorMessage);
public record TraceSummary(string TraceId, string ServiceName, string OperationName, string Status, DateTime StartTime);

// Span records
public record StartSpanRequest(string TraceId, string? ParentSpanId, string OperationName, Dictionary<string, string>? Attributes = null);
public record StartSpanResult(bool Success, string SpanId, string TraceId, string Status, DateTime StartTime, string? ErrorMessage);
public record EndSpanRequest(string SpanId, string? Status = null);
public record EndSpanResult(bool Success, string SpanId, string Status, DateTime StartTime, DateTime? EndTime, string? ErrorMessage);
public record AddSpanEventRequest(string SpanId, string EventName, Dictionary<string, string> Attributes);
public record AddSpanEventResult(bool Success, string EventId, string SpanId, DateTime Timestamp, string? ErrorMessage);

// Route tracking records
public record TrackRouteRequest(string RouteName, string SourceService, string DestinationService, Dictionary<string, string>? Metadata = null);
public record TrackRouteResult(bool Success, string RouteId, string Status, DateTime TrackedAt, string? ErrorMessage);
public record GetRouteTraceResult(bool Success, string RouteId, string RouteName, string SourceService, string DestinationService, string Status, List<string> Hops, string? ErrorMessage);

// Performance records
public record GetPerformanceMetricsRequest(string ServiceName, string? OperationName = null);
public record GetPerformanceMetricsResult(bool Success, string ServiceName, int TraceCount, double AvgLatencyMs, int ErrorCount, double Availability, string? ErrorMessage);
public record AnalyzeBottlenecksRequest(string ServiceName);
public record AnalyzeBottlenecksResult(bool Success, string ServiceName, List<BottleneckInfo> Bottlenecks, DateTime AnalyzedAt, string? ErrorMessage);
public record BottleneckInfo(string SpanId, string OperationName, double DurationMs, string Recommendation);

// Alert records
public record CreateAlertRequest(string AlertName, string Severity, string Message, Dictionary<string, string>? Context = null);
public record CreateAlertResult(bool Success, string AlertId, string Status, DateTime CreatedAt, string? ErrorMessage);
public record GetActiveAlertsRequest(string? Severity = null);
public record GetActiveAlertsResult(bool Success, int Count, List<AlertSummary> Alerts, string? ErrorMessage);
public record AlertSummary(string AlertId, string AlertName, string Severity, string Message, string Status, DateTime CreatedAt, Dictionary<string, string>? Context = null);

public record ScanTelemetryResult(bool Success, int ScannedTraceCount, List<ScanTelemetryAnomaly> Anomalies, string? ErrorMessage);
public record ScanTelemetryAnomaly(Guid Id, string Type, string Description, double Severity, DateTime DetectedAt, Dictionary<string, object> Data);
