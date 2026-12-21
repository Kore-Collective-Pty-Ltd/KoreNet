using KoreNet.Common.Enums;

namespace KoreNet.Common.Models;

/// <summary>
/// Vault record for KoreNet vault management
/// </summary>
public class VaultRecord : KoreEntity
{
    public string Name { get; set; } = string.Empty;
    public string? Description { get; set; }
    public string Institution { get; set; } = string.Empty;
    public decimal NominalValue { get; set; }
    public decimal AvailableBalance { get; set; }
    public decimal PendingBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public VaultStatus Status { get; set; } = VaultStatus.Active;
    public JurisdictionType Jurisdiction { get; set; } = JurisdictionType.International;
    public int ActiveRails { get; set; }
    public int Jurisdictions { get; set; }
    public List<string> AuthorizedSigners { get; set; } = new();
    public List<PairedWallet> PairedWallets { get; set; } = new();
    public decimal WeeklyLimit { get; set; }
    public decimal DailyLimit { get; set; }
    public string? EncryptedOwnerId { get; set; }
}

/// <summary>
/// Paired wallet for blockchain integration
/// </summary>
public class PairedWallet
{
    public string Address { get; set; } = string.Empty;
    public BlockchainNetwork Network { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime PairedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Vault summary for dashboard display
/// </summary>
public class VaultSummary
{
    public string Name { get; set; } = string.Empty;
    public string Institution { get; set; } = string.Empty;
    public decimal NominalValue { get; set; }
    public string Currency { get; set; } = "USD";
    public int ActiveRails { get; set; }
    public int Jurisdictions { get; set; }
}
