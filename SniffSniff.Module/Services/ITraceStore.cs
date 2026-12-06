using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;

namespace SniffSniff.Module.Services;

/// <summary>
/// Durable, shared trace store. Every replica reads and writes the same store, so a trace id
/// resolves the same way on any pod, and every mutation is recorded as a hash-chained receipt.
/// </summary>
public interface ITraceStore
{
    bool IsConfigured { get; }

    Task<TraceReceipt> CreateTraceAsync(TraceRecord trace, CancellationToken ct);
    Task<(TraceRecord Trace, int SpanCount)?> GetTraceAsync(string traceId, CancellationToken ct);
    Task<IReadOnlyList<TraceRecord>> QueryTracesAsync(string? serviceName, string? operationName, int limit, CancellationToken ct);
    Task<IReadOnlyList<TraceRecord>> QueryTracesSinceAsync(DateTime sinceUtc, int limit, CancellationToken ct);

    /// <summary>Returns null when the parent trace does not exist.</summary>
    Task<TraceReceipt?> StartSpanAsync(SpanRecord span, CancellationToken ct);

    /// <summary>Returns null when the span does not exist.</summary>
    Task<(SpanRecord Span, TraceReceipt Receipt)?> EndSpanAsync(string spanId, string status, DateTime endTime, CancellationToken ct);

    /// <summary>Returns null when the span does not exist.</summary>
    Task<TraceReceipt?> AddSpanEventAsync(string spanId, SpanEvent spanEvent, CancellationToken ct);

    Task<TraceReceipt> TrackRouteAsync(RouteTrace route, CancellationToken ct);
    Task<RouteTrace?> GetRouteAsync(string routeId, CancellationToken ct);

    Task<(int TraceCount, double AvgSpanDurationMs)> GetPerformanceAsync(string serviceName, CancellationToken ct);

    Task<TraceReceipt> CreateAlertAsync(AlertRecord alert, CancellationToken ct);
    Task<IReadOnlyList<AlertRecord>> GetActiveAlertsAsync(string? severity, CancellationToken ct);

    /// <summary>
    /// Recomputes the receipt chain, checks that every state row matches its latest receipt, and
    /// checks the chain still reaches <paramref name="anchor"/> (an externally held head, e.g. from
    /// the audit trail) and any head this replica has written or verified.
    /// </summary>
    Task<TraceChainVerification> VerifyChainAsync(TraceChainAnchor? anchor, CancellationToken ct);
}

public record TraceRecord(string TraceId, string ServiceName, string OperationName, string Status, DateTime StartTime, DateTime? EndTime);
public record SpanRecord(string SpanId, string TraceId, string? ParentSpanId, string OperationName, string Status, DateTime StartTime, DateTime? EndTime);
public record SpanEvent(string EventId, string EventName, Dictionary<string, string>? Attributes, DateTime Timestamp);
public record RouteTrace(string RouteId, string RouteName, string SourceService, string DestinationService, string Status, DateTime CreatedAt, List<string> Hops);
public record AlertRecord(
    string AlertId,
    string AlertName,
    string Severity,
    string Message,
    string Status,
    DateTime CreatedAt,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] Dictionary<string, string>? Context = null);

public record TraceReceipt(long Sequence, string PreviousHash, string RecordHash, DateTime RecordedAt);
public record TraceChainAnchor(long Sequence, string RecordHash);
public record TraceChainVerification(bool Valid, long ReceiptCount, long? FirstInvalidSequence, string? Reason);

/// <summary>Hash rule for trace receipts: each record hash commits to the previous one.</summary>
public static class TraceChain
{
    public const string GenesisHash = "0000000000000000000000000000000000000000000000000000000000000000";

    public static string Sha256Hex(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    public static string ComputeRecordHash(long sequence, string previousHash, string entityType, string entityId,
        string traceId, string action, string payloadSha256, DateTime recordedAtUtc) =>
        Sha256Hex(string.Join('\n', sequence.ToString(System.Globalization.CultureInfo.InvariantCulture),
            previousHash, entityType, entityId, traceId, action, payloadSha256,
            recordedAtUtc.ToUniversalTime().ToString("O", System.Globalization.CultureInfo.InvariantCulture)));
}
