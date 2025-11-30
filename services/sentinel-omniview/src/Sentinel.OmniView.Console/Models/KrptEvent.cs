namespace Sentinel.OmniView.Console.Models;

/// <summary>
/// Represents a KRPT event from the Sentinel KRPT API.
/// </summary>
public sealed class KrptEvent
{
    public Guid Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; }
    public string SourceSystem { get; set; } = "OmniView";
    public string PayloadJson { get; set; } = "{}";
    public DateTime IngestedAtUtc { get; set; }
}
