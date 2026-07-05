namespace KoreVault.CreditReconciliation.Models;

public class VaultBalance
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string VaultId { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public decimal PendingCredits { get; set; }
    public decimal PendingDebits { get; set; }
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    public bool IsLocked { get; set; }
    public string? LockReason { get; set; }
    public int Version { get; set; }
}
