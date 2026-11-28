namespace KoreNet.Common.Interfaces;

/// <summary>
/// Sovereign correlation context — tracks request lineage across all KoreNet modules.
/// Every operation must carry a correlationId for audit traceability.
/// </summary>
public interface ICorrelationContext
{
    /// <summary>The primary correlation ID for this request chain.</summary>
    string CorrelationId { get; }

    /// <summary>OpenTelemetry trace ID, if available.</summary>
    string? TraceId { get; }

    /// <summary>OpenTelemetry span ID, if available.</summary>
    string? SpanId { get; }

    /// <summary>The originating service name.</summary>
    string? ServiceName { get; }

    /// <summary>The authenticated user/principal ID.</summary>
    string? UserId { get; }

    /// <summary>The KoreNet KoreID associated with this operation.</summary>
    string? KoreId { get; }

    /// <summary>ISO 8601 timestamp when this request was initiated.</summary>
    DateTime RequestedAt { get; }

    /// <summary>The UETR (Unique End-to-End Transaction Reference) if applicable.</summary>
    string? Uetr { get; }

    /// <summary>The payment corridor identifier if applicable.</summary>
    string? Corridor { get; }
}

/// <summary>
/// Mutable correlation context for DI scoping.
/// </summary>
public interface ICorrelationContextAccessor
{
    ICorrelationContext? Context { get; set; }
}

/// <summary>
/// Default implementation of the correlation context.
/// </summary>
public sealed class CorrelationContext : ICorrelationContext
{
    public string CorrelationId { get; init; } = Guid.NewGuid().ToString("N");
    public string? TraceId { get; init; }
    public string? SpanId { get; init; }
    public string? ServiceName { get; init; }
    public string? UserId { get; init; }
    public string? KoreId { get; init; }
    public DateTime RequestedAt { get; init; } = DateTime.UtcNow;
    public string? Uetr { get; init; }
    public string? Corridor { get; init; }

    /// <summary>Creates a new context with a fresh correlation ID.</summary>
    public static CorrelationContext New(string? serviceName = null) =>
        new() { ServiceName = serviceName, RequestedAt = DateTime.UtcNow };

    /// <summary>Creates a context from an existing correlation ID (header propagation).</summary>
    public static CorrelationContext From(
        string correlationId,
        string? serviceName = null,
        string? userId = null,
        string? koreId = null,
        string? uetr = null,
        string? traceId = null,
        string? spanId = null,
        string? corridor = null) =>
        new()
        {
            CorrelationId = correlationId,
            ServiceName = serviceName,
            UserId = userId,
            KoreId = koreId,
            Uetr = uetr,
            TraceId = traceId,
            SpanId = spanId,
            Corridor = corridor,
            RequestedAt = DateTime.UtcNow
        };
}

/// <summary>
/// Thread-safe accessor for the current correlation context.
/// </summary>
public sealed class CorrelationContextAccessor : ICorrelationContextAccessor
{
    private ICorrelationContext? _context;
    public ICorrelationContext? Context
    {
        get => _context;
        set => _context = value;
    }
}
