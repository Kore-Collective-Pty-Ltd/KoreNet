using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace SniffSniff.Module.Services;

public class SniffSniffService : ISniffSniffService
{
    private readonly ILogger<SniffSniffService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    
    private readonly ConcurrentDictionary<string, TraceRecord> _traces = new();
    private readonly ConcurrentDictionary<string, SpanRecord> _spans = new();
    private readonly ConcurrentDictionary<string, RouteRecord> _routes = new();
    private readonly ConcurrentDictionary<string, AlertRecord> _alerts = new();

    public SniffSniffService(
        ILogger<SniffSniffService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("SniffSniff.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "ai-persona",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("SniffSniff.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("SniffSniff.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<CreateTraceResult> CreateTraceAsync(CreateTraceRequest request, CancellationToken ct = default)
    {
        try
        {
            var traceId = $"TR-{Guid.NewGuid():N}";
            var createdAt = DateTime.UtcNow;

            var trace = new TraceRecord(traceId, request.TraceType, request.TransactionId, request.SourceService,
                request.TargetService, request.TraceLevel, "active", new List<string>(), createdAt, null);
            _traces[traceId] = trace;

            await _auditTrail.LogAsync("SniffSniff.CreateTrace", new { traceId, request.TransactionId, request.TraceLevel });
            _logger.LogInformation("Created trace {TraceId} for transaction {TransactionId}", traceId, request.TransactionId);

            return new CreateTraceResult(true, traceId, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create trace");
            return new CreateTraceResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetTraceResult> GetTraceAsync(string traceId, CancellationToken ct = default)
    {
        if (_traces.TryGetValue(traceId, out var trace))
        {
            var spans = trace.SpanIds.Select(id => _spans.TryGetValue(id, out var s) ? ToSpanDto(s) : null)
                .Where(s => s != null).Cast<SpanDto>().ToList();
            return Task.FromResult(new GetTraceResult(true, trace.TraceId, trace.TraceType, trace.TransactionId,
                trace.SourceService, trace.TargetService, trace.TraceLevel, trace.Status, spans, trace.CreatedAt, trace.CompletedAt, null));
        }
        return Task.FromResult(new GetTraceResult(false, traceId, string.Empty, string.Empty, string.Empty, string.Empty,
            0, "not_found", new List<SpanDto>(), DateTime.MinValue, null, "Trace not found"));
    }

    public Task<QueryTracesResult> QueryTracesAsync(QueryTracesRequest request, CancellationToken ct = default)
    {
        var query = _traces.Values.AsEnumerable();

        if (!string.IsNullOrEmpty(request.TransactionId))
            query = query.Where(t => t.TransactionId == request.TransactionId);
        if (!string.IsNullOrEmpty(request.SourceService))
            query = query.Where(t => t.SourceService == request.SourceService);
        if (!string.IsNullOrEmpty(request.TargetService))
            query = query.Where(t => t.TargetService == request.TargetService);
        if (request.TraceLevel.HasValue)
            query = query.Where(t => t.TraceLevel == request.TraceLevel.Value);
        if (request.StartTime.HasValue)
            query = query.Where(t => t.CreatedAt >= request.StartTime.Value);
        if (request.EndTime.HasValue)
            query = query.Where(t => t.CreatedAt <= request.EndTime.Value);

        var totalCount = query.Count();
        var traces = query.OrderByDescending(t => t.CreatedAt).Take(request.PageSize)
            .Select(t => new TraceSummaryDto(t.TraceId, t.TraceType, t.TransactionId, t.SourceService, t.TargetService,
                t.TraceLevel, t.Status, t.SpanIds.Count, CalculateTraceDuration(t), t.CreatedAt)).ToList();

        return Task.FromResult(new QueryTracesResult(true, traces, null, totalCount, null));
    }

    public async Task<StartSpanResult> StartSpanAsync(StartSpanRequest request, CancellationToken ct = default)
    {
        try
        {
            var spanId = $"SP-{Guid.NewGuid():N}";
            var startTime = DateTime.UtcNow;

            var span = new SpanRecord(spanId, request.SpanName, request.ParentSpanId ?? string.Empty, request.ServiceName,
                request.OperationName, "in_progress", startTime, null, new List<SpanEventRecord>(), request.Attributes);
            _spans[spanId] = span;

            if (_traces.TryGetValue(request.TraceId, out var trace))
            {
                trace.SpanIds.Add(spanId);
            }

            await _auditTrail.LogAsync("SniffSniff.StartSpan", new { spanId, request.TraceId, request.SpanName });
            _logger.LogInformation("Started span {SpanId} for trace {TraceId}", spanId, request.TraceId);

            return new StartSpanResult(true, spanId, startTime, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to start span");
            return new StartSpanResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<EndSpanResult> EndSpanAsync(EndSpanRequest request, CancellationToken ct = default)
    {
        try
        {
            if (_spans.TryGetValue(request.SpanId, out var span))
            {
                var endTime = DateTime.UtcNow;
                var durationMs = (long)(endTime - span.StartTime).TotalMilliseconds;
                
                var updatedSpan = span with { Status = request.Status, EndTime = endTime };
                _spans[request.SpanId] = updatedSpan;

                await _auditTrail.LogAsync("SniffSniff.EndSpan", new { request.SpanId, request.Status, durationMs });
                _logger.LogInformation("Ended span {SpanId} with status {Status}, duration {DurationMs}ms", request.SpanId, request.Status, durationMs);

                return new EndSpanResult(true, request.SpanId, durationMs, endTime, null);
            }
            return new EndSpanResult(false, request.SpanId, 0, DateTime.UtcNow, "Span not found");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to end span {SpanId}", request.SpanId);
            return new EndSpanResult(false, request.SpanId, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<AddSpanEventResult> AddSpanEventAsync(AddSpanEventRequest request, CancellationToken ct = default)
    {
        try
        {
            if (_spans.TryGetValue(request.SpanId, out var span))
            {
                var eventId = $"EV-{Guid.NewGuid():N}";
                var timestamp = DateTime.UtcNow;
                
                span.Events.Add(new SpanEventRecord(eventId, request.EventName, timestamp, request.Attributes));

                await _auditTrail.LogAsync("SniffSniff.AddSpanEvent", new { eventId, request.SpanId, request.EventName });
                return new AddSpanEventResult(true, eventId, timestamp, null);
            }
            return new AddSpanEventResult(false, string.Empty, DateTime.UtcNow, "Span not found");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to add span event");
            return new AddSpanEventResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<TrackRouteResult> TrackRouteAsync(TrackRouteRequest request, CancellationToken ct = default)
    {
        try
        {
            var routeId = $"RT-{Guid.NewGuid():N}";
            var trackedAt = DateTime.UtcNow;
            var totalLatencyMs = request.Hops.Sum(h => h.LatencyMs);

            var route = new RouteRecord(routeId, request.TransactionId, request.RouteType, request.Hops, trackedAt);
            _routes[routeId] = route;

            await _auditTrail.LogAsync("SniffSniff.TrackRoute", new { routeId, request.TransactionId, hopCount = request.Hops.Count, totalLatencyMs });
            _logger.LogInformation("Tracked route {RouteId} with {HopCount} hops, total latency {TotalLatencyMs}ms", routeId, request.Hops.Count, totalLatencyMs);

            return new TrackRouteResult(true, routeId, request.Hops.Count, totalLatencyMs, trackedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to track route");
            return new TrackRouteResult(false, string.Empty, 0, 0, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetRouteTraceResult> GetRouteTraceAsync(string routeId, CancellationToken ct = default)
    {
        if (_routes.TryGetValue(routeId, out var route))
        {
            var totalLatencyMs = route.Hops.Sum(h => h.LatencyMs);
            return Task.FromResult(new GetRouteTraceResult(true, route.RouteId, route.TransactionId, route.RouteType,
                route.Hops, route.Hops.Count, totalLatencyMs, route.TrackedAt, null));
        }
        return Task.FromResult(new GetRouteTraceResult(false, routeId, string.Empty, string.Empty, new List<RouteHopDto>(), 0, 0, DateTime.MinValue, "Route not found"));
    }

    public Task<GetPerformanceMetricsResult> GetPerformanceMetricsAsync(GetPerformanceMetricsRequest request, CancellationToken ct = default)
    {
        var spans = _spans.Values.Where(s => s.ServiceName == request.ServiceName && s.EndTime.HasValue)
            .Where(s => s.StartTime >= request.StartTime && s.StartTime <= request.EndTime).ToList();

        if (spans.Count == 0)
        {
            return Task.FromResult(new GetPerformanceMetricsResult(true, request.ServiceName, 0, 0, 0, 0, 0, 0, null));
        }

        var durations = spans.Select(s => (s.EndTime!.Value - s.StartTime).TotalMilliseconds).OrderBy(d => d).ToList();
        var avgLatency = durations.Average();
        var p50 = durations[(int)(durations.Count * 0.5)];
        var p95 = durations[(int)(durations.Count * 0.95)];
        var p99 = durations[(int)(durations.Count * 0.99)];
        var errorRate = spans.Count(s => s.Status == "error") / (double)spans.Count;

        return Task.FromResult(new GetPerformanceMetricsResult(true, request.ServiceName, avgLatency, p50, p95, p99, spans.Count, errorRate, null));
    }

    public Task<AnalyzeBottlenecksResult> AnalyzeBottlenecksAsync(AnalyzeBottlenecksRequest request, CancellationToken ct = default)
    {
        if (!_traces.TryGetValue(request.TraceId, out var trace))
        {
            return Task.FromResult(new AnalyzeBottlenecksResult(false, request.TraceId, new List<BottleneckDto>(), "Trace not found"));
        }

        var spans = trace.SpanIds.Select(id => _spans.TryGetValue(id, out var s) ? s : null).Where(s => s != null && s.EndTime.HasValue).ToList();
        var totalDuration = spans.Sum(s => (s!.EndTime!.Value - s.StartTime).TotalMilliseconds);

        var bottlenecks = spans.Where(s => s != null)
            .Select(s => {
                var duration = (long)(s!.EndTime!.Value - s.StartTime).TotalMilliseconds;
                var percent = totalDuration > 0 ? (duration / totalDuration) * 100 : 0;
                return new BottleneckDto(s.SpanId, s.ServiceName, s.OperationName, duration, percent,
                    percent > 50 ? "Critical bottleneck - optimize this operation" : percent > 25 ? "Significant latency - consider optimization" : "Normal latency");
            })
            .OrderByDescending(b => b.DurationMs)
            .Take(5)
            .ToList();

        return Task.FromResult(new AnalyzeBottlenecksResult(true, request.TraceId, bottlenecks, null));
    }

    public async Task<CreateAlertResult> CreateAlertAsync(CreateAlertRequest request, CancellationToken ct = default)
    {
        try
        {
            var alertId = $"AL-{Guid.NewGuid():N}";
            var createdAt = DateTime.UtcNow;

            var alert = new AlertRecord(alertId, request.AlertType, request.Severity, request.ServiceName, request.Message, "active", createdAt, null);
            _alerts[alertId] = alert;

            await _auditTrail.LogAsync("SniffSniff.CreateAlert", new { alertId, request.AlertType, request.Severity, request.ServiceName });
            _logger.LogWarning("Alert created: {AlertId} - {Severity} - {Message}", alertId, request.Severity, request.Message);

            return new CreateAlertResult(true, alertId, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create alert");
            return new CreateAlertResult(false, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetActiveAlertsResult> GetActiveAlertsAsync(GetActiveAlertsRequest request, CancellationToken ct = default)
    {
        var query = _alerts.Values.Where(a => a.Status == "active");

        if (!string.IsNullOrEmpty(request.ServiceName))
            query = query.Where(a => a.ServiceName == request.ServiceName);
        if (!string.IsNullOrEmpty(request.Severity))
            query = query.Where(a => a.Severity == request.Severity);

        var totalCount = query.Count();
        var alerts = query.OrderByDescending(a => a.CreatedAt).Take(request.PageSize)
            .Select(a => new AlertDto(a.AlertId, a.AlertType, a.Severity, a.ServiceName, a.Message, a.Status, a.CreatedAt, a.AcknowledgedAt)).ToList();

        return Task.FromResult(new GetActiveAlertsResult(true, alerts, null, totalCount, null));
    }

    private static SpanDto ToSpanDto(SpanRecord s) => new SpanDto(s.SpanId, s.SpanName, s.ParentSpanId, s.ServiceName, s.OperationName,
        s.Status, s.EndTime.HasValue ? (long)(s.EndTime.Value - s.StartTime).TotalMilliseconds : 0, s.StartTime, s.EndTime,
        s.Events.Select(e => new SpanEventDto(e.EventName, e.Timestamp, e.Attributes)).ToList(), s.Attributes);

    private long CalculateTraceDuration(TraceRecord trace)
    {
        var spans = trace.SpanIds.Select(id => _spans.TryGetValue(id, out var s) ? s : null).Where(s => s != null && s.EndTime.HasValue).ToList();
        return spans.Count > 0 ? (long)spans.Max(s => (s!.EndTime!.Value - s.StartTime).TotalMilliseconds) : 0;
    }

    private record TraceRecord(string TraceId, string TraceType, string TransactionId, string SourceService, string TargetService, int TraceLevel, string Status, List<string> SpanIds, DateTime CreatedAt, DateTime? CompletedAt);
    private record SpanRecord(string SpanId, string SpanName, string ParentSpanId, string ServiceName, string OperationName, string Status, DateTime StartTime, DateTime? EndTime, List<SpanEventRecord> Events, Dictionary<string, string> Attributes);
    private record SpanEventRecord(string EventId, string EventName, DateTime Timestamp, Dictionary<string, string> Attributes);
    private record RouteRecord(string RouteId, string TransactionId, string RouteType, List<RouteHopDto> Hops, DateTime TrackedAt);
    private record AlertRecord(string AlertId, string AlertType, string Severity, string ServiceName, string Message, string Status, DateTime CreatedAt, DateTime? AcknowledgedAt);
}
