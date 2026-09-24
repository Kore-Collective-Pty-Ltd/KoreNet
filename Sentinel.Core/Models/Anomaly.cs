using System.Text.Json;

namespace Sentinel.Core.Models;

public class Anomaly
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ANOMALY_ID"), out var anomalyId) ? anomalyId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_ANOMALY_ID"), out var fallbackAnomalyId) ? fallbackAnomalyId : new Guid("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee");
    public Guid? TriggerId { get; set; }
    public string Type { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public double Severity { get; set; }
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public JsonElement Data { get; set; }
}
