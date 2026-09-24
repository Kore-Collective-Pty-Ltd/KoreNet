namespace OmniView.Krpt.Models;

public sealed class KrptTrigger
{
    public string Name { get; set; } = string.Empty;
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; } = DateTime.UtcNow;
    public string SourceSystem { get; set; } = "OmniView";
    public string PayloadJson { get; set; } = "{}";
}
