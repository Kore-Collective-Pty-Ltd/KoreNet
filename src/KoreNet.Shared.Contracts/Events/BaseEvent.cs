using KoreNet.Shared.Contracts.Tracing;
using System.Security.Cryptography;

namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Base class for all KoreNet domain events.
/// Provides common properties for event tracking and correlation.
/// </summary>
public abstract class BaseEvent
{
    /// <summary>
    /// Unique event ID.
    /// </summary>
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");

    /// <summary>
    /// Event type name (derived from class name).
    /// </summary>
    public string EventType => GetType().Name;

    /// <summary>
    /// Correlation ID for distributed tracing.
    /// </summary>
    public string CorrelationId { get; set; } = CorrelationContext.GenerateCorrelationId();

    /// <summary>
    /// Epoch ID (when relevant for genesis operations).
    /// </summary>
    public string? EpochId { get; set; }

    /// <summary>
    /// Bank profile code (when relevant for bank-specific operations).
    /// </summary>
    public string? BankProfile { get; set; }

    /// <summary>
    /// Timestamp when the event occurred.
    /// </summary>
    public DateTimeOffset OccurredAt { get; set; } = DateTimeOffset.UtcNow;

    /// <summary>
    /// Service that generated the event.
    /// </summary>
    public string? SourceService { get; set; }

    /// <summary>
    /// Event version for schema evolution.
    /// </summary>
    public string Version { get; set; } = "1.0.0";

    /// <summary>
    /// Additional metadata for the event.
    /// </summary>
    public Dictionary<string, string> Metadata { get; set; } = new();
}
