namespace KoreNet.Common.Interfaces;

/// <summary>
/// Sovereign structured logger for the KoreNet ecosystem.
/// All production paths MUST use this interface — no Console.WriteLine, no raw ILogger.
/// Every log entry carries correlationId, severity, timestamp, and source.
/// </summary>
public interface IKoreSovereignLogger
{
    /// <summary>Logs an informational event with structured fields.</summary>
    void LogInfo(string message, string operation, object? context = null);

    /// <summary>Logs a warning event.</summary>
    void LogWarning(string message, string operation, object? context = null);

    /// <summary>Logs an error event and publishes to the error event bus.</summary>
    Task LogErrorAsync(string message, string operation, Exception? ex = null, object? context = null);

    /// <summary>Logs a critical event requiring immediate attention.</summary>
    Task LogCriticalAsync(string message, string operation, Exception? ex = null, object? context = null);

    /// <summary>Logs an immutable audit trail entry (financial/compliance operations).</summary>
    void LogAudit(
        string action,
        string resource,
        string outcome,
        string? actorId = null,
        string? koreId = null,
        object? metadata = null);

    /// <summary>Logs a KoreChain/ESC event publication.</summary>
    void LogChainEvent(string eventType, string eventId, object? payload = null);

    /// <summary>Returns the current correlation ID.</summary>
    string CorrelationId { get; }
}

/// <summary>
/// Audit log entry — immutable record of a financial or compliance operation.
/// </summary>
public sealed record KoreAuditEntry
{
    public string AuditId { get; init; } = Guid.NewGuid().ToString("N");
    public string CorrelationId { get; init; } = string.Empty;
    public string Action { get; init; } = string.Empty;
    public string Resource { get; init; } = string.Empty;
    public string Outcome { get; init; } = string.Empty;
    public string? ActorId { get; init; }
    public string? KoreId { get; init; }
    public string? Uetr { get; init; }
    public string ServiceName { get; init; } = string.Empty;
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    public Dictionary<string, object?> Metadata { get; init; } = new();
}
