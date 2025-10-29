namespace KoreGuard.Module.Models;

public class ThreatIntelligenceResponse
{
    public string RequestId { get; set; } = string.Empty;
    public List<ThreatIndicator> Threats { get; set; } = new();
    public double OverallRiskScore { get; set; }
    public string Recommendation { get; set; } = string.Empty;
    public DateTime AnalyzedAt { get; set; } = DateTime.UtcNow;
}
