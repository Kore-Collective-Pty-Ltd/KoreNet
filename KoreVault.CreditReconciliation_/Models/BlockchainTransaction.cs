namespace KoreVault.CreditReconciliation.Models;

public class BlockchainTransaction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string TxHash { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public int Confirmations { get; set; }
    public bool IsCredited { get; set; }
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public DateTime? CreditedAt { get; set; }
    public string? VaultId { get; set; }
    public string? UserId { get; set; }
    public string Status { get; set; } = "PENDING";
    public string? ErrorMessage { get; set; }
    public long BlockNumber { get; set; }
    public DateTime BlockTimestamp { get; set; }
    public string? ContractAddress { get; set; }
    public int RetryCount { get; set; }
    public DateTime? LastRetryAt { get; set; }
}
