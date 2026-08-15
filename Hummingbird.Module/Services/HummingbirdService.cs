using System.Collections.Concurrent;
using System.Globalization;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace Hummingbird.Module.Services;

public class HummingbirdService : IHummingbirdService
{
    private readonly ILogger<HummingbirdService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly ConcurrentDictionary<string, TraceInfo> _traces = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, SpanInfo> _spans = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, ApiTraceInfo> _apiTraces = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, string> _apiSpanTraceIds = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, LevelTraceInfo> _levelTraces = new(StringComparer.Ordinal);
    private long _completedTraceCount;

    public HummingbirdService(ILogger<HummingbirdService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public Task<HealthCheckResult> GetHealthAsync() => Task.FromResult(new HealthCheckResult(
        true, "7.7.7", DateTime.UtcNow, _traces.Values.LongCount(x => x.EndTime is null), Interlocked.Read(ref _completedTraceCount)));

    public async Task<TraceResult> CreateTraceAsync(CreateTraceRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Required(request.TransactionId, nameof(request.TransactionId));
        Required(request.ServiceName, nameof(request.ServiceName));
        Required(request.OperationType, nameof(request.OperationType));
        var now = DateTime.UtcNow;
        var id = Id("TRC");
        var trace = new TraceInfo(id, request.TransactionId, request.ServiceName, request.OperationType, now, null,
            "Active", null, Copy(request.Metadata), Array.Empty<SpanInfo>());
        if (!_traces.TryAdd(id, trace)) return new TraceResult(false, string.Empty, now, "Trace identifier collision");
        await Record("Hummingbird.Trace.Created", new { traceId = id, request.TransactionId, request.ServiceName, request.OperationType });
        return new TraceResult(true, id, now, null);
    }

    public Task<TraceInfo> GetTraceAsync(string traceId) => Task.FromResult(Snapshot(Trace(traceId)));

    public Task<IEnumerable<TraceInfo>> QueryTracesAsync(TraceQueryRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        var result = _traces.Values
            .Where(x => request.TransactionId is null || Same(x.TransactionId, request.TransactionId))
            .Where(x => request.ServiceName is null || Same(x.ServiceName, request.ServiceName))
            .Where(x => request.Status is null || Same(x.Status, request.Status))
            .Where(x => request.From is null || x.StartTime >= request.From)
            .Where(x => request.To is null || x.StartTime <= request.To)
            .OrderByDescending(x => x.StartTime).Skip(Math.Max(0, request.Offset)).Take(Math.Clamp(request.Limit, 1, 1000))
            .Select(Snapshot).ToArray();
        return Task.FromResult<IEnumerable<TraceInfo>>(result);
    }

    public async Task<bool> CompleteTraceAsync(string traceId, TraceCompletionData data)
    {
        ArgumentNullException.ThrowIfNull(data);
        Required(data.Status, nameof(data.Status));
        var now = DateTime.UtcNow;
        if (!Update(_traces, traceId, x => x.EndTime is not null ? x : x with
            { EndTime = now, Status = data.Status, Duration = now - x.StartTime, Metadata = Merge(x.Metadata, data.FinalMetadata, data.ErrorMessage) }, out var changed) || !changed)
            return false;
        Interlocked.Increment(ref _completedTraceCount);
        await Record("Hummingbird.Trace.Completed", new { traceId, data.Status, data.ErrorMessage });
        return true;
    }

    public async Task<SpanResult> StartSpanAsync(StartSpanRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        _ = Trace(request.TraceId);
        Required(request.SpanName, nameof(request.SpanName));
        if (request.ParentSpanId is not null && !Same(Span(request.ParentSpanId).TraceId, request.TraceId))
            throw new ArgumentException("Parent span belongs to another trace", nameof(request));
        var now = DateTime.UtcNow;
        var id = Id("SPN");
        var span = new SpanInfo(id, request.TraceId, request.SpanName, request.ParentSpanId, now, null,
            "Active", null, Copy(request.Attributes), Array.Empty<SpanEvent>());
        if (!_spans.TryAdd(id, span)) return new SpanResult(false, string.Empty, now, "Span identifier collision");
        await Record("Hummingbird.Span.Started", new { spanId = id, request.TraceId, request.SpanName });
        return new SpanResult(true, id, now, null);
    }

    public async Task<bool> EndSpanAsync(string spanId, SpanEndData data)
    {
        ArgumentNullException.ThrowIfNull(data);
        Required(data.Status, nameof(data.Status));
        var now = DateTime.UtcNow;
        if (!Update(_spans, spanId, x => x.EndTime is not null ? x : x with
            { EndTime = now, Status = data.Status, Duration = now - x.StartTime, Attributes = Merge(x.Attributes, data.FinalAttributes, data.ErrorMessage) }, out var changed) || !changed)
            return false;
        if (_apiSpanTraceIds.TryGetValue(spanId, out var traceId) && _apiTraces.TryGetValue(traceId, out var api) && _spans.TryGetValue(spanId, out var ended))
            _apiTraces[traceId] = api with { StatusCode = StatusCode(ended.Attributes), Duration = ended.Duration ?? TimeSpan.Zero, ErrorMessage = data.ErrorMessage };
        await Record("Hummingbird.Span.Ended", new { spanId, data.Status, data.ErrorMessage });
        return true;
    }

    public Task<SpanInfo> GetSpanAsync(string spanId) => Task.FromResult(Clone(Span(spanId)));
    public Task<IEnumerable<SpanInfo>> GetSpansForTraceAsync(string traceId) { _ = Trace(traceId); return Task.FromResult<IEnumerable<SpanInfo>>(Spans(traceId)); }

    public async Task<bool> AddSpanEventAsync(string spanId, SpanEvent spanEvent)
    {
        ArgumentNullException.ThrowIfNull(spanEvent);
        Required(spanEvent.Name, nameof(spanEvent.Name));
        if (!Update(_spans, spanId, x => x with { Events = x.Events.Append(spanEvent with { Attributes = Copy(spanEvent.Attributes) }).ToArray() }, out _)) return false;
        await Record("Hummingbird.Span.EventAdded", new { spanId, spanEvent.Name, spanEvent.Timestamp });
        return true;
    }

    public async Task<ApiTraceResult> TraceApiRequestAsync(ApiTraceRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Required(request.Endpoint, nameof(request.Endpoint)); Required(request.Method, nameof(request.Method)); Required(request.RequestId, nameof(request.RequestId));
        var trace = await CreateTraceAsync(new(request.RequestId, "API", $"{request.Method.ToUpperInvariant()} {request.Endpoint}", new()
        {
            ["endpoint"] = request.Endpoint, ["method"] = request.Method.ToUpperInvariant(), ["requestId"] = request.RequestId,
            ["clientIp"] = request.ClientIp ?? string.Empty, ["headers"] = new Dictionary<string, string>(request.Headers, StringComparer.OrdinalIgnoreCase)
        }));
        if (!trace.Success) return new(false, string.Empty, string.Empty, trace.StartTime, trace.ErrorMessage);
        var span = await StartSpanAsync(new(trace.TraceId, "HTTP request"));
        if (!span.Success) return new(false, trace.TraceId, string.Empty, span.StartTime, span.ErrorMessage);
        _apiTraces[trace.TraceId] = new(trace.TraceId, request.Endpoint, request.Method.ToUpperInvariant(), 0, TimeSpan.Zero, trace.StartTime, null);
        _apiSpanTraceIds[span.SpanId] = trace.TraceId;
        return new(true, trace.TraceId, span.SpanId, trace.StartTime, null);
    }

    public async Task<GatewayTraceResult> TraceGatewayRequestAsync(GatewayTraceRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Required(request.GatewayId, nameof(request.GatewayId)); Required(request.RequestId, nameof(request.RequestId));
        Required(request.UpstreamService, nameof(request.UpstreamService)); Required(request.DownstreamService, nameof(request.DownstreamService));
        var metadata = Copy(request.RoutingInfo); metadata["upstream"] = request.UpstreamService; metadata["downstream"] = request.DownstreamService;
        var trace = await CreateTraceAsync(new(request.RequestId, request.GatewayId, "GatewayRoute", metadata));
        if (!trace.Success) return new(false, string.Empty, string.Empty, trace.StartTime, trace.ErrorMessage);
        var span = await StartSpanAsync(new(trace.TraceId, $"{request.UpstreamService}->{request.DownstreamService}"));
        return new(span.Success, trace.TraceId, span.SpanId, trace.StartTime, span.ErrorMessage);
    }

    public Task<IEnumerable<ApiTraceInfo>> GetApiTracesAsync(string endpoint, DateTime? from = null, DateTime? to = null)
    {
        Required(endpoint, nameof(endpoint));
        return Task.FromResult<IEnumerable<ApiTraceInfo>>(_apiTraces.Values.Where(x => Same(x.Endpoint, endpoint))
            .Where(x => from is null || x.Timestamp >= from).Where(x => to is null || x.Timestamp <= to).OrderByDescending(x => x.Timestamp).ToArray());
    }

    public async Task<LevelTraceResult> CreateLevelTraceAsync(int level, LevelTraceRequest request)
    {
        Level(level); ArgumentNullException.ThrowIfNull(request);
        if (request.ParentTraceId is not null) _ = Trace(request.ParentTraceId);
        var result = await CreateTraceAsync(new(request.TransactionId, request.ServiceName, request.Operation, request.Data));
        if (!result.Success) return new(false, string.Empty, level, result.StartTime, result.ErrorMessage);
        _levelTraces[result.TraceId] = new(result.TraceId, level, request.TransactionId, request.ServiceName, request.Operation, result.StartTime, Copy(request.Data));
        await Record("Hummingbird.LevelTrace.Created", new { result.TraceId, level, request.TransactionId });
        return new(true, result.TraceId, level, result.StartTime, null);
    }

    public Task<IEnumerable<LevelTraceInfo>> GetLevelTracesAsync(string transactionId, int? level = null)
    {
        Required(transactionId, nameof(transactionId)); if (level is not null) Level(level.Value);
        return Task.FromResult<IEnumerable<LevelTraceInfo>>(_levelTraces.Values.Where(x => Same(x.TransactionId, transactionId))
            .Where(x => level is null || x.Level == level).OrderBy(x => x.Level).ThenBy(x => x.Timestamp).ToArray());
    }

    public Task<DetailedLevelTrace> GetDetailedLevelTraceAsync(string traceId, int level)
    {
        Level(level);
        if (!_levelTraces.TryGetValue(traceId, out var info) || info.Level != level) throw new KeyNotFoundException($"Level {level} trace '{traceId}' was not found");
        var trace = Trace(traceId); var spans = Spans(traceId);
        var steps = spans.Select((x, i) => new TraceStep(i + 1, x.SpanName, x.StartTime, x.Status, Copy(x.Attributes))).ToArray();
        if (steps.Length == 0) steps = [new(1, info.Operation, info.Timestamp, trace.Status, Copy(info.Data))];
        return Task.FromResult(new DetailedLevelTrace(traceId, level, info.TransactionId, steps, Copy(info.Data), trace.StartTime, trace.EndTime, trace.Duration));
    }

    public Task<PerformanceMetrics> GetPerformanceMetricsAsync(string? endpoint = null, DateTime? from = null, DateTime? to = null)
    {
        var end = to ?? DateTime.UtcNow; var start = from ?? DateTime.MinValue;
        if (end < start) throw new ArgumentException("End must not precede start", nameof(to));
        var rows = _apiTraces.Values.Where(x => endpoint is null || Same(x.Endpoint, endpoint)).Where(x => x.Timestamp >= start && x.Timestamp <= end)
            .Where(x => x.Duration > TimeSpan.Zero).ToArray();
        var values = rows.Select(x => x.Duration.TotalMilliseconds).Order().ToArray(); var errors = rows.LongCount(x => x.StatusCode >= 400 || x.ErrorMessage is not null);
        var actualStart = from ?? (rows.Length == 0 ? end : rows.Min(x => x.Timestamp));
        return Task.FromResult(new PerformanceMetrics(endpoint, actualStart, end, values.Length == 0 ? 0 : values.Average(), P(values, .5), P(values, .95), P(values, .99),
            rows.LongLength, errors, rows.Length == 0 ? 0 : (double)errors / rows.Length, rows.Length / Math.Max(1, (end - actualStart).TotalSeconds)));
    }

    public Task<LatencyAnalysis> AnalyzeLatencyAsync(string traceId)
    {
        var trace = Trace(traceId); var spans = Spans(traceId).Where(x => x.Duration is not null).ToArray();
        var total = trace.Duration ?? TimeSpan.FromTicks(spans.Sum(x => x.Duration!.Value.Ticks));
        var breakdown = spans.Select(x => new LatencyBreakdown(x.SpanName, x.Duration!.Value, total.Ticks == 0 ? 0 : x.Duration.Value.TotalMilliseconds / total.TotalMilliseconds * 100)).ToArray();
        return Task.FromResult(new LatencyAnalysis(traceId, total, breakdown, breakdown.OrderByDescending(x => x.Duration).FirstOrDefault()?.SpanName));
    }

    public Task<IEnumerable<BottleneckInfo>> IdentifyBottlenecksAsync(BottleneckQueryRequest request)
    {
        ArgumentNullException.ThrowIfNull(request); if (request.ThresholdMs < 0) throw new ArgumentOutOfRangeException(nameof(request.ThresholdMs));
        var result = _spans.Values.Where(x => x.Duration is not null).Where(x => request.From is null || x.StartTime >= request.From).Where(x => request.To is null || x.StartTime <= request.To)
            .Select(x => (Span: x, Trace: _traces.GetValueOrDefault(x.TraceId))).Where(x => x.Trace is not null && (request.ServiceName is null || Same(x.Trace.ServiceName, request.ServiceName)))
            .GroupBy(x => new { x.Trace!.ServiceName, x.Span.SpanName }).Select(g => new { g.Key.ServiceName, Operation = g.Key.SpanName, Average = g.Average(x => x.Span.Duration!.Value.TotalMilliseconds), Count = g.Count() })
            .Where(x => x.Average >= request.ThresholdMs).OrderByDescending(x => x.Average)
            .Select(x => new BottleneckInfo(x.ServiceName, x.Operation, x.Average, x.Count, x.Average >= request.ThresholdMs * 4 ? "Critical" : x.Average >= request.ThresholdMs * 2 ? "High" : "Medium")).ToArray();
        return Task.FromResult<IEnumerable<BottleneckInfo>>(result);
    }

    public Task<BehavioralAnalysis> AnalyzeBehaviorAsync(string transactionId)
    {
        Required(transactionId, nameof(transactionId)); var rows = _traces.Values.Where(x => Same(x.TransactionId, transactionId)).ToArray();
        if (rows.Length == 0) throw new KeyNotFoundException($"Transaction '{transactionId}' has no traces");
        var done = rows.Where(x => x.EndTime is not null).ToArray(); var failures = done.Count(x => Failed(x.Status)); var rate = done.Length == 0 ? 0 : (double)failures / done.Length;
        BehaviorIndicator[] indicators = [new("traceCount", rows.Length.ToString(CultureInfo.InvariantCulture), .2), new("serviceCount", rows.Select(x => x.ServiceName).Distinct(StringComparer.OrdinalIgnoreCase).Count().ToString(CultureInfo.InvariantCulture), .2),
            new("errorRate", rate.ToString("F4", CultureInfo.InvariantCulture), .4), new("averageLatencyMs", (done.Length == 0 ? 0 : done.Average(x => x.Duration?.TotalMilliseconds ?? 0)).ToString("F2", CultureInfo.InvariantCulture), .2)];
        return Task.FromResult(new BehavioralAnalysis(transactionId, failures == 0 ? "Successful" : failures == done.Length ? "ConsistentlyFailing" : "Mixed", Math.Min(1, rows.Length / 10.0), indicators, rate >= .5 ? "High" : rate >= .2 ? "Medium" : "Low"));
    }

    public Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request)
    {
        ArgumentNullException.ThrowIfNull(request); if (request.SensitivityThreshold is < 0 or > 1) throw new ArgumentOutOfRangeException(nameof(request.SensitivityThreshold));
        var rows = _traces.Values.Where(x => x.Duration is not null).Where(x => request.ServiceName is null || Same(x.ServiceName, request.ServiceName))
            .Where(x => request.From is null || x.StartTime >= request.From).Where(x => request.To is null || x.StartTime <= request.To).ToArray();
        if (rows.Length < 2) return Task.FromResult(new AnomalyDetectionResult(false, Array.Empty<AnomalyInfo>()));
        var values = rows.Select(x => x.Duration!.Value.TotalMilliseconds).ToArray(); var mean = values.Average(); var deviation = Math.Sqrt(values.Sum(x => Math.Pow(x - mean, 2)) / values.Length);
        var threshold = mean + (.5 + request.SensitivityThreshold * 2.5) * deviation;
        var anomalies = rows.Where(x => Failed(x.Status) || x.Duration!.Value.TotalMilliseconds > threshold).Select(x => new AnomalyInfo(x.TraceId, Failed(x.Status) ? "Failure" : "Latency",
            Failed(x.Status) ? 1 : Math.Min(1, x.Duration!.Value.TotalMilliseconds / Math.Max(threshold, 1)), x.EndTime ?? x.StartTime,
            Failed(x.Status) ? $"Trace completed with status {x.Status}" : $"Latency {x.Duration.Value.TotalMilliseconds:F2}ms exceeded {threshold:F2}ms")).ToArray();
        return Task.FromResult(new AnomalyDetectionResult(anomalies.Length > 0, anomalies));
    }

    public Task<TraceExportResult> ExportTracesAsync(TraceExportRequest request)
    {
        ArgumentNullException.ThrowIfNull(request); var ids = request.TraceIds?.ToHashSet(StringComparer.Ordinal);
        var rows = _traces.Values.Where(x => ids is null || ids.Contains(x.TraceId)).Where(x => request.From is null || x.StartTime >= request.From)
            .Where(x => request.To is null || x.StartTime <= request.To).OrderBy(x => x.StartTime).Select(Snapshot).ToArray(); var format = request.Format.Trim().ToLowerInvariant();
        byte[]? data = format switch { "json" => JsonSerializer.SerializeToUtf8Bytes(rows, JsonOptions), "csv" => CsvReport(rows), _ => null };
        return Task.FromResult(data is null ? new TraceExportResult(false, null, null, request.Format, 0, "Supported formats are json and csv") : new(true, null, data, format, rows.Length, null));
    }

    public async Task<TraceReport> GenerateTraceReportAsync(string transactionId, ReportOptions options)
    {
        Required(transactionId, nameof(transactionId)); ArgumentNullException.ThrowIfNull(options);
        var rows = _traces.Values.Where(x => Same(x.TransactionId, transactionId)).OrderBy(x => x.StartTime).Select(Snapshot).ToArray();
        if (rows.Length == 0) throw new KeyNotFoundException($"Transaction '{transactionId}' has no traces");
        var format = options.Format.Trim().ToLowerInvariant(); object? behavior = options.IncludeBehavioralAnalysis ? await AnalyzeBehaviorAsync(transactionId) : null;
        var report = new { transactionId, generatedAt = DateTime.UtcNow, traces = options.IncludeSpans ? rows : rows.Select(x => x with { Spans = Array.Empty<SpanInfo>() }), metrics = options.IncludeMetrics ? new { total = rows.Length, failed = rows.Count(x => Failed(x.Status)) } : null, behavior };
        var content = format switch { "json" => JsonSerializer.SerializeToUtf8Bytes(report, JsonOptions), "csv" => CsvReport(rows), "pdf" => Pdf(transactionId, rows), _ => throw new ArgumentException("Supported report formats are json, csv and pdf", nameof(options)) };
        var id = Id("RPT"); await Record("Hummingbird.Report.Generated", new { reportId = id, transactionId, format, traceCount = rows.Length });
        return new(transactionId, id, content, format, DateTime.UtcNow);
    }

    private TraceInfo Trace(string id) => _traces.TryGetValue(id, out var value) ? value : throw new KeyNotFoundException($"Trace '{id}' was not found");
    private SpanInfo Span(string id) => _spans.TryGetValue(id, out var value) ? value : throw new KeyNotFoundException($"Span '{id}' was not found");
    private TraceInfo Snapshot(TraceInfo trace) => trace with { Metadata = Copy(trace.Metadata), Spans = Spans(trace.TraceId) };
    private static SpanInfo Clone(SpanInfo span) => span with { Attributes = Copy(span.Attributes), Events = span.Events.Select(x => x with { Attributes = Copy(x.Attributes) }).ToArray() };
    private SpanInfo[] Spans(string traceId) => _spans.Values.Where(x => Same(x.TraceId, traceId)).OrderBy(x => x.StartTime).Select(Clone).ToArray();
    private async Task Record(string action, object data) { await _auditTrail.LogAsync(action, data); await _structuredLogger.LogInformationAsync(action, data); _logger.LogDebug("{Action} recorded", action); }

    private static bool Update<T>(ConcurrentDictionary<string, T> store, string key, Func<T, T> change, out bool changed) where T : class
    {
        while (store.TryGetValue(key, out var current)) { var next = change(current); changed = !ReferenceEquals(current, next); if (!changed || store.TryUpdate(key, next, current)) return true; }
        changed = false; return false;
    }

    private static Dictionary<string, object> Copy(IReadOnlyDictionary<string, object>? source) => source is null ? new(StringComparer.OrdinalIgnoreCase) : new(source, StringComparer.OrdinalIgnoreCase);
    private static Dictionary<string, object> Merge(IReadOnlyDictionary<string, object> current, IReadOnlyDictionary<string, object>? additions, string? error)
    { var result = Copy(current); if (additions is not null) foreach (var item in additions) result[item.Key] = item.Value; if (!string.IsNullOrWhiteSpace(error)) result["errorMessage"] = error; return result; }
    private static int StatusCode(IReadOnlyDictionary<string, object> values) => values.TryGetValue("statusCode", out var value) && int.TryParse(value?.ToString(), out var code) ? code : 0;
    private static double P(double[] values, double percentile) { if (values.Length == 0) return 0; var position = (values.Length - 1) * percentile; var low = (int)Math.Floor(position); var high = (int)Math.Ceiling(position); return low == high ? values[low] : values[low] + (values[high] - values[low]) * (position - low); }
    private static byte[] CsvReport(IEnumerable<TraceInfo> rows) { var text = new StringBuilder("traceId,transactionId,service,operation,status,durationMs,spanCount\n"); foreach (var x in rows) text.Append(Csv(x.TraceId)).Append(',').Append(Csv(x.TransactionId)).Append(',').Append(Csv(x.ServiceName)).Append(',').Append(Csv(x.OperationType)).Append(',').Append(Csv(x.Status)).Append(',').Append(x.Duration?.TotalMilliseconds.ToString("F3", CultureInfo.InvariantCulture) ?? "").Append(',').Append(x.Spans.Count()).Append('\n'); return Encoding.UTF8.GetBytes(text.ToString()); }
    private static byte[] Pdf(string transactionId, IReadOnlyCollection<TraceInfo> rows)
    {
        var lines = new[] { "Hummingbird Trace Report", $"Transaction: {transactionId}", $"Generated: {DateTime.UtcNow:O}", $"Trace count: {rows.Count}" }.Concat(rows.Take(30).Select(x => $"{x.TraceId} | {x.ServiceName} | {x.OperationType} | {x.Status}"));
        var body = "BT /F1 10 Tf 40 760 Td 12 TL " + string.Join("", lines.Select(x => $"({PdfEscape(x)}) Tj T* ")) + "ET";
        var objects = new[] { "<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>", "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>", $"<< /Length {Encoding.ASCII.GetByteCount(body)} >>\nstream\n{body}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>" };
        using var output = new MemoryStream(); Write(output, "%PDF-1.4\n"); var offsets = new List<long>();
        for (var i = 0; i < objects.Length; i++) { offsets.Add(output.Position); Write(output, $"{i + 1} 0 obj\n{objects[i]}\nendobj\n"); }
        var xref = output.Position; Write(output, $"xref\n0 {objects.Length + 1}\n0000000000 65535 f \n"); foreach (var offset in offsets) Write(output, $"{offset:D10} 00000 n \n");
        Write(output, $"trailer\n<< /Size {objects.Length + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"); return output.ToArray();
    }
    private static void Write(Stream stream, string text) { var bytes = Encoding.ASCII.GetBytes(text); stream.Write(bytes); }
    private static string PdfEscape(string value) => value.Replace("\\", "\\\\").Replace("(", "\\(").Replace(")", "\\)");
    private static string Csv(string value) => $"\"{value.Replace("\"", "\"\"")}\"";
    private static string Id(string type) => $"HUM-{type}-{Guid.NewGuid():N}".ToUpperInvariant();
    private static bool Same(string left, string right) => string.Equals(left, right, StringComparison.OrdinalIgnoreCase);
    private static bool Failed(string status) => Same(status, "Failed") || Same(status, "Error") || Same(status, "Cancelled");
    private static void Required(string? value, string name) { if (string.IsNullOrWhiteSpace(value)) throw new ArgumentException("Value is required", name); }
    private static void Level(int level) { if (level is < 1 or > 6) throw new ArgumentOutOfRangeException(nameof(level), "Trace level must be between 1 and 6"); }
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web) { WriteIndented = true };
}