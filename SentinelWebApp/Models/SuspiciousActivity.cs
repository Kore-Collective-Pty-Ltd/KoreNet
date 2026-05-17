namespace Sentinel.Core.Models;

public class SuspiciousActivity
{
    public string ActivityType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
}
