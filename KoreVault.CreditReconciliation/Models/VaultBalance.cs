namespace KoreVault.CreditReconciliation.Models;

public class VaultBalance
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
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
