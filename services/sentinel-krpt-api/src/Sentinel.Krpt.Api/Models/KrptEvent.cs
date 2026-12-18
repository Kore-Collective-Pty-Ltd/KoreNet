namespace Sentinel.Krpt.Api.Models;

/// <summary>
/// Represents a KRPT event stored in the ingestion store.
/// </summary>
public sealed class KrptEvent
{
    public Guid Id { get; set; } = Guid.Empty;
    public string Name { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; } = DateTime.UtcNow;
    public string SourceSystem { get; set; } = "OmniView";
    public string PayloadJson { get; set; } = "{}";
    public DateTime IngestedAtUtc { get; set; } = DateTime.UtcNow;
}
