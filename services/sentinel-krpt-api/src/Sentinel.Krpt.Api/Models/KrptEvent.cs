namespace Sentinel.Krpt.Api.Models;

/// <summary>
/// Represents a KRPT event stored in the ingestion store.
/// </summary>
public sealed class KrptEvent
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Name { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; } = DateTime.UtcNow;
    public string SourceSystem { get; set; } = "OmniView";
    public string PayloadJson { get; set; } = "{}";
    public DateTime IngestedAtUtc { get; set; } = DateTime.UtcNow;
}
