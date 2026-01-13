namespace KoreNet.Shared.Contracts.Tracing;

/// <summary>
/// Correlation context for distributed tracing across KoreNet services.
/// Provides consistent trace correlation for all service-to-service communication.
/// </summary>
public class CorrelationContext
{
    /// <summary>
    /// Unique correlation ID for tracing requests across services.
    /// Format: CORR-{timestamp}-{guid}
    /// </summary>
    public string CorrelationId { get; set; } = GenerateCorrelationId();

    /// <summary>
    /// Parent span ID for distributed tracing hierarchy.
    /// </summary>
    public string? ParentSpanId { get; set; }

    /// <summary>
    /// Current span ID for this operation.
    /// </summary>
    public string SpanId { get; set; } = Guid.NewGuid().ToString("N")[..16];

    /// <summary>
    /// Trace ID for W3C trace context compatibility.
    /// </summary>
    public string TraceId { get; set; } = Guid.NewGuid().ToString("N");

    /// <summary>
    /// Epoch ID when operating within a genesis epoch context.
    /// </summary>
    public string? EpochId { get; set; }

    /// <summary>
    /// Bank profile code when operating within a bank context.
    /// </summary>
    public string? BankProfile { get; set; }

    /// <summary>
    /// KoreID of the initiating entity.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Vault ID when operating within a vault context.
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// User or service that initiated the operation.
    /// </summary>
    public string? InitiatedBy { get; set; }

    /// <summary>
    /// Timestamp when the correlation context was created.
    /// </summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Additional metadata for tracing.
    /// </summary>
    public Dictionary<string, string> Metadata { get; set; } = new();

    /// <summary>
    /// Generates a new correlation ID with timestamp prefix.
    /// </summary>
    public static string GenerateCorrelationId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var guid = Guid.NewGuid().ToString("N")[..12].ToUpper();
        return $"CORR-{timestamp}-{guid}";
    }

    /// <summary>
    /// Creates a child context for nested operations.
    /// </summary>
    public CorrelationContext CreateChild()
    {
        return new CorrelationContext
        {
            CorrelationId = CorrelationId,
            ParentSpanId = SpanId,
            TraceId = TraceId,
            EpochId = EpochId,
            BankProfile = BankProfile,
            KoreId = KoreId,
            VaultId = VaultId,
            InitiatedBy = InitiatedBy,
            Metadata = new Dictionary<string, string>(Metadata)
        };
    }

    /// <summary>
    /// Converts to W3C traceparent header format.
    /// </summary>
    public string ToTraceParent()
    {
        return $"00-{TraceId}-{SpanId}-01";
    }
}
