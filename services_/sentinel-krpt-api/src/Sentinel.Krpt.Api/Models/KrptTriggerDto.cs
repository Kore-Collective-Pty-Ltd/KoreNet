namespace Sentinel.Krpt.Api.Models;

/// <summary>
/// DTO for incoming KRPT triggers from OmniView.
/// Matches the JSON shape of OmniView.Krpt.Models.KrptTrigger.
/// </summary>
public sealed class KrptTriggerDto
{
    public string Name { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; }
    public string SourceSystem { get; set; } = "OmniView";
    public string PayloadJson { get; set; } = "{}";
}
