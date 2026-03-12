using System.Security.Cryptography;

namespace KoreNet.Shared.Contracts.Tracing;

/// <summary>
/// Correlation context for distributed tracing across KoreNet services.
/// Provides consistent correlation IDs and trace context for all operations.
/// </summary>
public class CorrelationContext
{
    /// <summary>
    /// Unique correlation ID for tracking requests across services.
    /// Format: KORE-{timestamp}-{guid}
    /// </summary>
    public string CorrelationId { get; set; } = GenerateCorrelationId();

    /// <summary>
    /// KoreID associated with this operation (if applicable).
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Epoch ID for genesis-related operations.
    /// </summary>
    public string? EpochId { get; set; }

    /// <summary>
    /// Bank profile code for bank-specific operations.
    /// </summary>
    public string? BankProfile { get; set; }

    /// <summary>
    /// Vault ID for vault-related operations.
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// UETR (Unique End-to-End Transaction Reference) for SWIFT operations.
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Parent span ID for distributed tracing.
    /// </summary>
    public string? ParentSpanId { get; set; }

    /// <summary>
    /// Current span ID for distributed tracing.
    /// </summary>
    public string SpanId { get; set; } = GenerateSpanId();

    /// <summary>
    /// Trace ID for distributed tracing (W3C Trace Context compatible).
    /// </summary>
    public string TraceId { get; set; } = GenerateTraceId();

    /// <summary>
    /// Timestamp when the correlation context was created.
    /// </summary>
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;

    /// <summary>
    /// Service name that created this context.
    /// </summary>
    public string? OriginService { get; set; }

    /// <summary>
    /// User or system that initiated the operation.
    /// </summary>
    public string? InitiatedBy { get; set; }

    /// <summary>
    /// Generates a new correlation ID.
    /// </summary>
    public static string GenerateCorrelationId()
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        var guid = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..12].ToUpper();
        return $"KORE-{timestamp}-{guid}";
    }

    /// <summary>
    /// Generates a new span ID (16 hex characters).
    /// </summary>
    public static string GenerateSpanId()
    {
        return new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16];
    }

    /// <summary>
    /// Generates a new trace ID (32 hex characters, W3C compatible).
    /// </summary>
    public static string GenerateTraceId()
    {
        return new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
    }

    /// <summary>
    /// Creates a child context for nested operations.
    /// </summary>
    public CorrelationContext CreateChild(string? serviceName = null)
    {
        return new CorrelationContext
        {
            CorrelationId = CorrelationId,
            KoreId = KoreId,
            EpochId = EpochId,
            BankProfile = BankProfile,
            VaultId = VaultId,
            Uetr = Uetr,
            ParentSpanId = SpanId,
            TraceId = TraceId,
            OriginService = serviceName ?? OriginService,
            InitiatedBy = InitiatedBy
        };
    }

    /// <summary>
    /// Converts to dictionary for logging and message headers.
    /// </summary>
    public Dictionary<string, string> ToDictionary()
    {
        var dict = new Dictionary<string, string>
        {
            ["correlation_id"] = CorrelationId,
            ["trace_id"] = TraceId,
            ["span_id"] = SpanId,
            ["created_at"] = CreatedAt.ToString("O")
        };

        if (!string.IsNullOrEmpty(KoreId)) dict["kore_id"] = KoreId;
        if (!string.IsNullOrEmpty(EpochId)) dict["epoch_id"] = EpochId;
        if (!string.IsNullOrEmpty(BankProfile)) dict["bank_profile"] = BankProfile;
        if (!string.IsNullOrEmpty(VaultId)) dict["vault_id"] = VaultId;
        if (!string.IsNullOrEmpty(Uetr)) dict["uetr"] = Uetr;
        if (!string.IsNullOrEmpty(ParentSpanId)) dict["parent_span_id"] = ParentSpanId;
        if (!string.IsNullOrEmpty(OriginService)) dict["origin_service"] = OriginService;
        if (!string.IsNullOrEmpty(InitiatedBy)) dict["initiated_by"] = InitiatedBy;

        return dict;
    }

    /// <summary>
    /// Creates from dictionary (e.g., from message headers).
    /// </summary>
    public static CorrelationContext FromDictionary(Dictionary<string, string> dict)
    {
        var context = new CorrelationContext();

        if (dict.TryGetValue("correlation_id", out var correlationId))
            context.CorrelationId = correlationId;
        if (dict.TryGetValue("trace_id", out var traceId))
            context.TraceId = traceId;
        if (dict.TryGetValue("span_id", out var spanId))
            context.SpanId = spanId;
        if (dict.TryGetValue("kore_id", out var koreId))
            context.KoreId = koreId;
        if (dict.TryGetValue("epoch_id", out var epochId))
            context.EpochId = epochId;
        if (dict.TryGetValue("bank_profile", out var bankProfile))
            context.BankProfile = bankProfile;
        if (dict.TryGetValue("vault_id", out var vaultId))
            context.VaultId = vaultId;
        if (dict.TryGetValue("uetr", out var uetr))
            context.Uetr = uetr;
        if (dict.TryGetValue("parent_span_id", out var parentSpanId))
            context.ParentSpanId = parentSpanId;
        if (dict.TryGetValue("origin_service", out var originService))
            context.OriginService = originService;
        if (dict.TryGetValue("initiated_by", out var initiatedBy))
            context.InitiatedBy = initiatedBy;
        if (dict.TryGetValue("created_at", out var createdAt) && DateTimeOffset.TryParse(createdAt, out var parsed))
            context.CreatedAt = parsed;

        return context;
    }
}
