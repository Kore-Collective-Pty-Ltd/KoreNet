namespace GSSC.Module.Entities;

public sealed class StabilityReportRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string ReportId { get; set; } = string.Empty;
    public string ReportType { get; set; } = string.Empty;
    public string Period { get; set; } = string.Empty;
    public string PayloadJson { get; set; } = "{}";
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
}

public sealed class ReportSubscriptionRecord
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string SubscriptionId { get; set; } = string.Empty;
    public string SubscriberId { get; set; } = string.Empty;
    public string ReportType { get; set; } = string.Empty;
    public string Frequency { get; set; } = string.Empty;
    public string DeliveryChannel { get; set; } = string.Empty;
    public string DeliveryTarget { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public bool IsActive { get; set; } = true;
}
