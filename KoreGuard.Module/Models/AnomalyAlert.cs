namespace KoreGuard.Module.Models;

public class AnomalyAlert
{
    public string AlertId { get; set; } = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    public string Type { get; set; } = string.Empty;
    public string AnomalyType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public double Severity { get; set; }
    public double Confidence { get; set; }
    public string TransactionId { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Metadata { get; set; } = new();
    public List<string> Evidence { get; set; } = new();
}
