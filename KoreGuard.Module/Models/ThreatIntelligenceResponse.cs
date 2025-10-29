namespace KoreGuard.Module.Models;

public class ThreatIntelligenceResponse
{
    public string RequestId { get; set; } = string.Empty;
    public List<ThreatIndicator> Threats { get; set; } = new();
    public double OverallRiskScore { get; set; }
    public string Recommendation { get; set; } = string.Empty;
    public DateTime AnalyzedAt { get; set; } = DateTime.UtcNow;
}

namespace KoreGuard.Module.Models
{
    public class ThreatIntelligenceResponse
    {
        public string AccountKoreId { get; set; } = string.Empty;
        public double ThreatScore { get; set; }
        public string ThreatLevel { get; set; } = string.Empty;
        public List<ThreatIndicator> Indicators { get; set; } = new List<ThreatIndicator>();
        public string Assessment { get; set; } = string.Empty;
    }
}
