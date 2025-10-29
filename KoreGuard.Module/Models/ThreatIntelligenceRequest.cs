namespace KoreGuard.Module.Models;

public class ThreatIntelligenceRequest
{
    public string RequestId { get; set; } = Guid.NewGuid().ToString();
    public string SourceIp { get; set; } = string.Empty;
    public string TargetIp { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public List<string> Indicators { get; set; } = new();
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
}
