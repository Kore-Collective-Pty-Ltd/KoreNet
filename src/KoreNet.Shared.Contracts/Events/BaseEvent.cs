using KoreNet.Shared.Contracts.Tracing;

namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Base class for all KoreNet domain events.
/// Provides consistent structure for event-driven communication.
/// </summary>
public abstract class BaseEvent
{
    /// <summary>
    /// Unique event ID.
    /// </summary>
    public string EventId { get; set; } = $"EVT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..40];

    /// <summary>
    /// Event type discriminator for deserialization.
    /// </summary>
    public abstract string EventType { get; }

    /// <summary>
    /// Event version for schema evolution.
    /// </summary>
    public string EventVersion { get; set; } = "1.0.0";

    /// <summary>
    /// Timestamp when the event occurred.
    /// </summary>
    public DateTime OccurredAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Correlation context for distributed tracing.
    /// </summary>
    public CorrelationContext Correlation { get; set; } = new();

    /// <summary>
    /// Source service that emitted the event.
    /// </summary>
    public string SourceService { get; set; } = string.Empty;

    /// <summary>
    /// Epoch ID when relevant to genesis operations.
    /// </summary>
    public string? EpochId { get; set; }

    /// <summary>
    /// Bank profile code when relevant to bank operations.
    /// </summary>
    public string? BankProfile { get; set; }

    /// <summary>
    /// Genesis hash for audit trail anchoring.
    /// </summary>
    public string? GenesisHash { get; set; }
}
