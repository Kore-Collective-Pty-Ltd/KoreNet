namespace KoreGuard.Module.Models;

public class ThreatIndicator
{
    public string Type { get; set; } = string.Empty;
    public string ThreatType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public double Severity { get; set; }
    public double Confidence { get; set; }
    public string Source { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public string FirstSeen { get; set; } = string.Empty;
    public string LastSeen { get; set; } = string.Empty;
}
