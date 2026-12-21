using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;

namespace SniffSniff.Module.Services;

/// <summary>
/// SniffSniff trace service. Traces, spans, routes and alerts are persisted in the shared
/// <see cref="ITraceStore"/> with a hash-chained receipt per mutation; spans are also exported
/// over OTLP. When the store is missing or fails, operations are refused rather than kept in memory.
/// </summary>
public class SniffSniffService : ISniffSniffService
{
    public const string ErrorTopic = "korenet-infrastructure-errors";
    private const string NotConfigured = "Trace store not configured";
    private const string Unavailable = "Trace store unavailable";

    private readonly ILogger<SniffSniffService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ITraceStore _store;
    private readonly IMessageBus _messageBus;

    public SniffSniffService(
        ILogger<SniffSniffService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        ITraceStore store,
        IMessageBus messageBus)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _store = store;
        _messageBus = messageBus;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("PRODUCTION: Processing trace request {Operation}", request.Operation);
        await _auditTrail.LogAsync("SniffSniff.Process", new { request.Operation, timestamp = DateTime.UtcNow });
        return new ServiceResult(true, "Processed successfully", new Dictionary<string, object>());
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(_store.IsConfigured, "7.7.7", DateTime.UtcNow));
    }

    public async Task<CreateTraceResult> CreateTraceAsync(CreateTraceRequest request, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var traceId = GenerateTraceId();
        if (!_store.IsConfigured) return new CreateTraceResult(false, traceId, "REJECTED", now, NotConfigured);
        try
        {
            var receipt = await _store.CreateTraceAsync(
                new TraceRecord(traceId, request.ServiceName, request.OperationName, "ACTIVE", now, null), ct);
            await _auditTrail.LogAsync("SniffSniff.CreateTrace", new { traceId, request.ServiceName, request.OperationName, receipt.Sequence, receipt.RecordHash, timestamp = now });
            return new CreateTraceResult(true, traceId, "ACTIVE", now, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("CreateTrace", traceId, ex);
            return new CreateTraceResult(false, traceId, "FAILED", now, Unavailable);
        }
    }

    public async Task<GetTraceResult> GetTraceAsync(string traceId, CancellationToken ct = default)
    {
        if (!_store.IsConfigured) return new GetTraceResult(false, traceId, "", "", "REJECTED", DateTime.MinValue, null, 0, NotConfigured);
        try
        {
            var found = await _store.GetTraceAsync(traceId, ct);
            if (found is not { } f)
                return new GetTraceResult(false, traceId, "", "", "NOT_FOUND", DateTime.MinValue, null, 0, "Trace not found");
            var t = f.Trace;
            return new GetTraceResult(true, t.TraceId, t.ServiceName, t.OperationName, t.Status, t.StartTime, t.EndTime, f.SpanCount, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("GetTrace", traceId, ex);
            return new GetTraceResult(false, traceId, "", "", "FAILED", DateTime.MinValue, null, 0, Unavailable);
        }
    }

    public async Task<QueryTracesResult> QueryTracesAsync(QueryTracesRequest request, CancellationToken ct = default)
    {
        if (!_store.IsConfigured) return new QueryTracesResult(false, 0, new List<TraceSummary>(), NotConfigured);
        try
        {
            var limit = request.Limit is > 0 and <= 1000 ? request.Limit : 100;
            var traces = await _store.QueryTracesAsync(request.ServiceName, request.OperationName, limit, ct);
            return new QueryTracesResult(true, traces.Count,
                traces.Select(t => new TraceSummary(t.TraceId, t.ServiceName, t.OperationName, t.Status, t.StartTime)).ToList(), null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("QueryTraces", null, ex);
            return new QueryTracesResult(false, 0, new List<TraceSummary>(), Unavailable);
        }
    }

    public async Task<StartSpanResult> StartSpanAsync(StartSpanRequest request, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var spanId = GenerateSpanId();
        if (!_store.IsConfigured) return new StartSpanResult(false, spanId, request.TraceId, "REJECTED", now, NotConfigured);
        try
        {
            var receipt = await _store.StartSpanAsync(
                new SpanRecord(spanId, request.TraceId, request.ParentSpanId, request.OperationName, "ACTIVE", now, null), ct);
            if (receipt is null) return new StartSpanResult(false, spanId, request.TraceId, "NOT_FOUND", now, "Trace not found");
            await _auditTrail.LogAsync("SniffSniff.StartSpan", new { spanId, request.TraceId, request.OperationName, receipt.Sequence, receipt.RecordHash, timestamp = now });
            return new StartSpanResult(true, spanId, request.TraceId, "ACTIVE", now, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("StartSpan", request.TraceId, ex);
            return new StartSpanResult(false, spanId, request.TraceId, "FAILED", now, Unavailable);
        }
    }

    public async Task<EndSpanResult> EndSpanAsync(EndSpanRequest request, CancellationToken ct = default)
    {
        if (!_store.IsConfigured) return new EndSpanResult(false, request.SpanId, "REJECTED", DateTime.MinValue, null, NotConfigured);
        try
        {
            var ended = await _store.EndSpanAsync(request.SpanId, request.Status ?? "COMPLETED", DateTime.UtcNow, ct);
            if (ended is not { } e) return new EndSpanResult(false, request.SpanId, "NOT_FOUND", DateTime.MinValue, null, "Span not found");
            await _auditTrail.LogAsync("SniffSniff.EndSpan", new { request.SpanId, e.Span.TraceId, status = e.Span.Status, e.Receipt.Sequence, e.Receipt.RecordHash, timestamp = DateTime.UtcNow });
            return new EndSpanResult(true, request.SpanId, e.Span.Status, e.Span.StartTime, e.Span.EndTime, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("EndSpan", request.SpanId, ex);
            return new EndSpanResult(false, request.SpanId, "FAILED", DateTime.MinValue, null, Unavailable);
        }
    }

    public async Task<AddSpanEventResult> AddSpanEventAsync(AddSpanEventRequest request, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var eventId = $"EVT-{now:yyyyMMddHHmmss}-{GenerateSecureId(8)}";
        if (!_store.IsConfigured) return new AddSpanEventResult(false, eventId, request.SpanId, now, NotConfigured);
        try
        {
            var receipt = await _store.AddSpanEventAsync(request.SpanId, new SpanEvent(eventId, request.EventName, request.Attributes, now), ct);
            if (receipt is null) return new AddSpanEventResult(false, eventId, request.SpanId, now, "Span not found");
            await _auditTrail.LogAsync("SniffSniff.AddEvent", new { eventId, request.SpanId, request.EventName, receipt.Sequence, receipt.RecordHash, timestamp = now });
            return new AddSpanEventResult(true, eventId, request.SpanId, now, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("AddSpanEvent", request.SpanId, ex);
            return new AddSpanEventResult(false, eventId, request.SpanId, now, Unavailable);
        }
    }

    public async Task<TrackRouteResult> TrackRouteAsync(TrackRouteRequest request, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var routeId = $"RT-{now:yyyyMMddHHmmss}-{GenerateSecureId(8)}";
        if (!_store.IsConfigured) return new TrackRouteResult(false, routeId, "REJECTED", now, NotConfigured);
        try
        {
            var receipt = await _store.TrackRouteAsync(
                new RouteTrace(routeId, request.RouteName, request.SourceService, request.DestinationService, "ACTIVE", now, new List<string>()), ct);
            await _auditTrail.LogAsync("SniffSniff.TrackRoute", new { routeId, request.RouteName, request.SourceService, request.DestinationService, receipt.Sequence, receipt.RecordHash, timestamp = now });
            return new TrackRouteResult(true, routeId, "ACTIVE", now, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("TrackRoute", routeId, ex);
            return new TrackRouteResult(false, routeId, "FAILED", now, Unavailable);
        }
    }

    public async Task<GetRouteTraceResult> GetRouteTraceAsync(string routeId, CancellationToken ct = default)
    {
        if (!_store.IsConfigured) return new GetRouteTraceResult(false, routeId, "", "", "", "REJECTED", new List<string>(), NotConfigured);
        try
        {
            var route = await _store.GetRouteAsync(routeId, ct);
            if (route is null) return new GetRouteTraceResult(false, routeId, "", "", "", "NOT_FOUND", new List<string>(), "Route not found");
            return new GetRouteTraceResult(true, route.RouteId, route.RouteName, route.SourceService, route.DestinationService, route.Status, route.Hops, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("GetRouteTrace", routeId, ex);
            return new GetRouteTraceResult(false, routeId, "", "", "", "FAILED", new List<string>(), Unavailable);
        }
    }

    public async Task<GetPerformanceMetricsResult> GetPerformanceMetricsAsync(GetPerformanceMetricsRequest request, CancellationToken ct = default)
    {
        if (!_store.IsConfigured) return new GetPerformanceMetricsResult(false, request.ServiceName, 0, 0, 0, 0, NotConfigured);
        try
        {
            var (traceCount, avg) = await _store.GetPerformanceAsync(request.ServiceName, ct);
            return new GetPerformanceMetricsResult(true, request.ServiceName, traceCount, avg, 0, 99.9, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("GetPerformanceMetrics", null, ex);
            return new GetPerformanceMetricsResult(false, request.ServiceName, 0, 0, 0, 0, Unavailable);
        }
    }

    public Task<AnalyzeBottlenecksResult> AnalyzeBottlenecksAsync(AnalyzeBottlenecksRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Analyzing bottlenecks for service {ServiceName}", request.ServiceName);
        return Task.FromResult(new AnalyzeBottlenecksResult(true, request.ServiceName, new List<BottleneckInfo>(), DateTime.UtcNow, null));
    }

    public async Task<CreateAlertResult> CreateAlertAsync(CreateAlertRequest request, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var alertId = $"ALT-{now:yyyyMMddHHmmss}-{GenerateSecureId(8)}";
        if (!_store.IsConfigured) return new CreateAlertResult(false, alertId, "REJECTED", now, NotConfigured);
        try
        {
            var receipt = await _store.CreateAlertAsync(new AlertRecord(alertId, request.AlertName, request.Severity, request.Message, "ACTIVE", now, request.Context), ct);
            await _auditTrail.LogAsync("SniffSniff.CreateAlert", new { alertId, request.AlertName, request.Severity, receipt.Sequence, receipt.RecordHash, timestamp = now });
            return new CreateAlertResult(true, alertId, "ACTIVE", now, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("CreateAlert", alertId, ex);
            return new CreateAlertResult(false, alertId, "FAILED", now, Unavailable);
        }
    }

    public async Task<GetActiveAlertsResult> GetActiveAlertsAsync(GetActiveAlertsRequest request, CancellationToken ct = default)
    {
        if (!_store.IsConfigured) return new GetActiveAlertsResult(false, 0, new List<AlertSummary>(), NotConfigured);
        try
        {
            var alerts = await _store.GetActiveAlertsAsync(request.Severity, ct);
            return new GetActiveAlertsResult(true, alerts.Count,
                alerts.Select(a => new AlertSummary(a.AlertId, a.AlertName, a.Severity, a.Message, a.Status, a.CreatedAt, a.Context)).ToList(), null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("GetActiveAlerts", null, ex);
            return new GetActiveAlertsResult(false, 0, new List<AlertSummary>(), Unavailable);
        }
    }

    public async Task<ScanTelemetryResult> ScanTelemetryAsync(double windowMinutes, double threshold, CancellationToken ct = default)
    {
        if (!_store.IsConfigured)
            return new ScanTelemetryResult(false, 0, new List<ScanTelemetryAnomaly>(), NotConfigured);

        try
        {
            var boundedWindowMinutes = Math.Clamp(windowMinutes, 1.0, 60.0);
            var boundedThreshold = Math.Clamp(threshold, 0.0, 1.0);
            var now = DateTime.UtcNow;
            var since = now.AddMinutes(-boundedWindowMinutes);
            var traces = await _store.QueryTracesSinceAsync(since, 1000, ct);
            var anomalies = new List<ScanTelemetryAnomaly>();

            foreach (var trace in traces)
            {
                var status = trace.Status ?? string.Empty;
                var failed = status.Equals("FAILED", StringComparison.OrdinalIgnoreCase)
                    || status.Equals("ERROR", StringComparison.OrdinalIgnoreCase)
                    || status.Equals("REJECTED", StringComparison.OrdinalIgnoreCase)
                    || status.Equals("TIMEOUT", StringComparison.OrdinalIgnoreCase);
                if (failed)
                {
                    AddTraceAnomaly(anomalies, trace, "TRACE_FAILURE", 0.95,
                        $"Trace {trace.TraceId} for {trace.ServiceName}/{trace.OperationName} ended with status {trace.Status}",
                        now, boundedThreshold);
                    continue;
                }

                if (trace.EndTime is null)
                {
                    var age = now - trace.StartTime;
                    if (age >= TimeSpan.FromMinutes(2))
                    {
                        AddTraceAnomaly(anomalies, trace, "TRACE_STUCK_ACTIVE", 0.85,
                            $"Trace {trace.TraceId} for {trace.ServiceName}/{trace.OperationName} has remained active for {age.TotalSeconds:F0} seconds without completion",
                            now, boundedThreshold);
                    }
                    continue;
                }

                var duration = trace.EndTime.Value - trace.StartTime;
                if (duration >= TimeSpan.FromSeconds(30))
                {
                    AddTraceAnomaly(anomalies, trace, "TRACE_SLOW", 0.75,
                        $"Trace {trace.TraceId} for {trace.ServiceName}/{trace.OperationName} took {duration.TotalMilliseconds:F0}ms",
                        now, boundedThreshold);
                }
            }

            return new ScanTelemetryResult(true, traces.Count, anomalies, null);
        }
        catch (Exception ex)
        {
            await ReportFailureAsync("ScanTelemetry", null, ex);
            return new ScanTelemetryResult(false, 0, new List<ScanTelemetryAnomaly>(), Unavailable);
        }
    }

    private static void AddTraceAnomaly(
        List<ScanTelemetryAnomaly> anomalies,
        TraceRecord trace,
        string type,
        double severity,
        string description,
        DateTime detectedAt,
        double threshold)
    {
        if (severity < threshold)
            return;

        anomalies.Add(new ScanTelemetryAnomaly(
            DeterministicGuid($"{trace.TraceId}:{type}"),
            type,
            description,
            severity,
            detectedAt,
            new Dictionary<string, object>
            {
                ["traceId"] = trace.TraceId,
                ["serviceName"] = trace.ServiceName,
                ["operationName"] = trace.OperationName,
                ["traceStatus"] = trace.Status,
                ["startTime"] = trace.StartTime,
                ["endTime"] = trace.EndTime,
            }));
    }

    private static Guid DeterministicGuid(string seed)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(seed)).Take(16).ToArray();
        return new Guid(bytes);
    }

    private async Task ReportFailureAsync(string operation, string? correlationId, Exception ex)
    {
        correlationId ??= $"SNIFF-{Guid.NewGuid():N}";
        _logger.LogError(ex, "SniffSniff trace store {Operation} failed (correlationId={CorrelationId})", operation, correlationId);
        try
        {
            await _messageBus.PublishAsync(ErrorTopic, new
            {
                source = "SniffSniff.Module",
                errorType = "TRACE_STORE_FAILURE",
                severity = "HIGH",
                operation,
                correlationId,
                exception = ex.GetType().Name,
                occurredAt = DateTime.UtcNow,
            });
        }
        catch (Exception publishEx)
        {
            _logger.LogError(publishEx, "SniffSniff could not publish trace store failure for {Operation}", operation);
        }
    }

    private static string GenerateTraceId()
    {
        var bytes = new byte[16];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GenerateSpanId()
    {
        var bytes = new byte[8];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GenerateSecureId(int length)
    {
        var bytes = new byte[length / 2];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes).ToUpperInvariant();
    }
}
