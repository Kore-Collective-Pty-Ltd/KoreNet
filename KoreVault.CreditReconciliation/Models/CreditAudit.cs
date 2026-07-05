namespace KoreVault.CreditReconciliation.Models;

public class CreditAudit
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TransactionId { get; set; }
    public string Action { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string? Details { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string? UserId { get; set; }
    public string? VaultId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? ErrorMessage { get; set; }
    public int ProcessingTimeMs { get; set; }
    public string? NotificationChannel { get; set; }
    public bool NotificationSent { get; set; }
}
