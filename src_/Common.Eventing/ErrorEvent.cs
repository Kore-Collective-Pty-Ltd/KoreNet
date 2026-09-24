namespace KoreNet.Common.Eventing;

/// <summary>
/// Typed error event published to Service Bus on every exception / error path.
/// </summary>
public sealed record ErrorEvent
{
    public required string ErrorCode { get; init; }
    public required string Message { get; init; }
    public required string Component { get; init; }
    public ErrorSeverity Severity { get; init; } = ErrorSeverity.Error;
    public string? Stack { get; init; }
    public string? RouteDecisionId { get; init; }
    public string? TxId { get; init; }
    public string? CorrelationId { get; init; }
    public Dictionary<string, string> Metadata { get; init; } = [];
    public DateTimeOffset OccurredAt { get; init; } = DateTimeOffset.UtcNow;
}

public enum ErrorSeverity
{
    Warning,
    Error,
    Critical
}
