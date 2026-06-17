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
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

// Trace records
public record CreateTraceRequest(string TraceType, string TransactionId, string SourceService, string TargetService, int TraceLevel, Dictionary<string, string> Metadata);
public record CreateTraceResult(bool Success, string TraceId, DateTime CreatedAt, string? ErrorMessage);

public record GetTraceResult(bool Success, string TraceId, string TraceType, string TransactionId, string SourceService, string TargetService, int TraceLevel, string Status, List<SpanDto> Spans, DateTime CreatedAt, DateTime? CompletedAt, string? ErrorMessage);

public record QueryTracesRequest(string? TransactionId, string? SourceService, string? TargetService, int? TraceLevel, DateTime? StartTime, DateTime? EndTime, int PageSize, string? PageToken);
public record QueryTracesResult(bool Success, List<TraceSummaryDto> Traces, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record TraceSummaryDto(string TraceId, string TraceType, string TransactionId, string SourceService, string TargetService, int TraceLevel, string Status, int SpanCount, long DurationMs, DateTime CreatedAt);

// Span records
public record SpanDto(string SpanId, string SpanName, string ParentSpanId, string ServiceName, string OperationName, string Status, long DurationMs, DateTime StartTime, DateTime? EndTime, List<SpanEventDto> Events, Dictionary<string, string> Attributes);
public record SpanEventDto(string EventName, DateTime Timestamp, Dictionary<string, string> Attributes);

public record StartSpanRequest(string TraceId, string SpanName, string? ParentSpanId, string ServiceName, string OperationName, Dictionary<string, string> Attributes);
public record StartSpanResult(bool Success, string SpanId, DateTime StartTime, string? ErrorMessage);

public record EndSpanRequest(string SpanId, string Status, Dictionary<string, string> Attributes);
public record EndSpanResult(bool Success, string SpanId, long DurationMs, DateTime EndTime, string? ErrorMessage);

public record AddSpanEventRequest(string SpanId, string EventName, Dictionary<string, string> Attributes);
public record AddSpanEventResult(bool Success, string EventId, DateTime Timestamp, string? ErrorMessage);

// Route tracking records
public record TrackRouteRequest(string TransactionId, string RouteType, List<RouteHopDto> Hops, Dictionary<string, string> Metadata);
public record RouteHopDto(string HopId, string ServiceName, string Endpoint, int Sequence, long LatencyMs, string Status);
public record TrackRouteResult(bool Success, string RouteId, int TotalHops, long TotalLatencyMs, DateTime TrackedAt, string? ErrorMessage);

public record GetRouteTraceResult(bool Success, string RouteId, string TransactionId, string RouteType, List<RouteHopDto> Hops, int TotalHops, long TotalLatencyMs, DateTime TrackedAt, string? ErrorMessage);

// Performance records
public record GetPerformanceMetricsRequest(string ServiceName, string? OperationName, DateTime StartTime, DateTime EndTime);
public record GetPerformanceMetricsResult(bool Success, string ServiceName, double AvgLatencyMs, double P50LatencyMs, double P95LatencyMs, double P99LatencyMs, long TotalRequests, double ErrorRate, string? ErrorMessage);

public record AnalyzeBottlenecksRequest(string TraceId);
public record AnalyzeBottlenecksResult(bool Success, string TraceId, List<BottleneckDto> Bottlenecks, string? ErrorMessage);
public record BottleneckDto(string SpanId, string ServiceName, string OperationName, long DurationMs, double PercentOfTotal, string Recommendation);

// Alert records
public record CreateAlertRequest(string AlertType, string Severity, string ServiceName, string Message, Dictionary<string, string> Context);
public record CreateAlertResult(bool Success, string AlertId, DateTime CreatedAt, string? ErrorMessage);

public record GetActiveAlertsRequest(string? ServiceName, string? Severity, int PageSize, string? PageToken);
public record GetActiveAlertsResult(bool Success, List<AlertDto> Alerts, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record AlertDto(string AlertId, string AlertType, string Severity, string ServiceName, string Message, string Status, DateTime CreatedAt, DateTime? AcknowledgedAt);
