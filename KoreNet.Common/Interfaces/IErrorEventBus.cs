using System.Text.Json.Serialization;

namespace KoreNet.Common.Interfaces;

/// <summary>
/// Interface for the sovereign error event bus.
/// All errors MUST be logged and shown. When configured, errors are also sent on the Azure Service Bus event bus.
/// If the connection string is not available, the implementation gracefully degrades to local-only logging.
/// </summary>
public interface IErrorEventBus
{
    /// <summary>
    /// Publishes an error event to the Azure Service Bus error topic.
    /// This method logs the error, displays it, and sends it on the event bus.
    /// </summary>
    Task PublishErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes an error from an exception with context.
    /// </summary>
    Task PublishErrorAsync(Exception exception, string serviceName, string operation, CancellationToken cancellationToken = default);

    /// <summary>
    /// Publishes a critical error that requires immediate attention.
    /// </summary>
    Task PublishCriticalErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default);
}

/// <summary>
/// Represents an error event to be published on the Azure Service Bus event bus.
/// </summary>
public class ErrorEvent
{
    public string ErrorId { get; set; } = Guid.NewGuid().ToString("N");
    public string ServiceName { get; set; } = string.Empty;
    public string Operation { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
    public string? StackTrace { get; set; }
    public string Severity { get; set; } = "Error";
    public string? CorrelationId { get; set; }
    /// <summary>
    /// Causal parent of this error (the correlationId/idempotencyKey of the operation
    /// that triggered it), enabling a replayable causal chain across the fleet. Optional:
    /// null for a root error, populated when the error is emitted within a caused flow.
    /// </summary>
    public string? CausationId { get; set; }
    public string? TransactionId { get; set; }
    public string? VaultId { get; set; }
    public string? KoreId { get; set; }
    public string Environment { get; set; } = "Production";
    public string Region { get; set; } = "southafricanorth";
    public string Cluster { get; set; } = "akskoreneet";
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public Dictionary<string, string> Metadata { get; set; } = new();

    public static ErrorEvent FromException(Exception ex, string serviceName, string operation)
    {
        return new ErrorEvent
        {
            ServiceName = serviceName,
            Operation = operation,
            ErrorMessage = ex.Message,
            StackTrace = ex.StackTrace,
            Severity = ex is InvalidOperationException or ArgumentException ? "Warning" : "Error"
        };
    }

    public static ErrorEvent Critical(string serviceName, string operation, string message)
    {
        return new ErrorEvent
        {
            ServiceName = serviceName,
            Operation = operation,
            ErrorMessage = message,
            Severity = "Critical"
        };
    }
}
