namespace Sentinel.OmniView.Console.Models;

/// <summary>
/// Represents a KRPT (Kore Repair Protocol) event received from OmniView or other KRPT producers.
/// This model is compatible with OmniView.Krpt.Models.KrptTrigger for seamless integration.
/// </summary>
public sealed class KrptEvent
{
    /// <summary>
    /// Unique identifier for the event. Uses timestamp-based ID for production.
    /// </summary>
    public string Id { get; set; } = $"KRPT-{DateTime.UtcNow:yyyyMMddHHmmssfff}";

    /// <summary>
    /// Name of the KRPT trigger (e.g., "krpt.visibility.repair.v2").
    /// </summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>
    /// Severity level: "info", "warn", or "critical".
    /// </summary>
    public string Severity { get; set; } = "info";

    /// <summary>
    /// UTC timestamp when the event was raised.
    /// </summary>
    public DateTime RaisedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Source system that raised the event (e.g., "OmniView", "KorePulse").
    /// </summary>
    public string SourceSystem { get; set; } = "OmniView";

    /// <summary>
    /// JSON payload containing event-specific data (gaps, repair plan, etc.).
    /// </summary>
    public string PayloadJson { get; set; } = "{}";

    /// <summary>
    /// UTC timestamp when the event was ingested by Sentinel.
    /// </summary>
    public DateTime IngestedAtUtc { get; set; } = DateTime.UtcNow;
}
