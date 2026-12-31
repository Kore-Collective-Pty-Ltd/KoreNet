using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Registered KMA address ($user@kma.korenet.cloud). The registry assigns
/// KoreIds and is authoritative — previously held in process-local
/// ConcurrentDictionary caches inside KMAAddressRegistryService with only
/// a best-effort remote-API write-through.
/// </summary>
[Table("KmaAddresses")]
public class KmaAddressEntity
{
    /// <summary>Normalised address (no '$', lowercase): user@kma.korenet.cloud</summary>
    [Key][MaxLength(320)]
    public string Address { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string Username { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string Domain { get; set; } = "kma.korenet.cloud";

    [Required][MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [MaxLength(500)]
    public string DisplayName { get; set; } = string.Empty;

    [MaxLength(3)]
    public string PreferredCurrency { get; set; } = "USD";

    public string SupportedCurrenciesJson { get; set; } = "[]";
    public string SupportedCryptosJson { get; set; } = "[]";

    [MaxLength(64)]
    public string VaultId { get; set; } = string.Empty;

    [MaxLength(64)]
    public string InfinityAccountId { get; set; } = string.Empty;

    [MaxLength(64)]
    public string TreasuryId { get; set; } = string.Empty;

    public bool IsVerified { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; }
    public DateTime? LastActivityAtUtc { get; set; }

    /// <summary>Full KMAAddressMetadata serialised as JSON.</summary>
    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// User balance ledger projection — (KoreId, Currency) current amount.
/// Mutated atomically via UPDATE ... WHERE Amount >= :deduct so concurrent
/// replicas cannot overdraw (replaces the process-local UserBalances dict).
/// </summary>
[Table("KmaUserBalances")]
public class KmaUserBalanceEntity
{
    [Required][MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [Required][MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [Column(TypeName = "numeric(38,18)")]
    public decimal Amount { get; set; }

    public DateTime UpdatedAtUtc { get; set; }
}

/// <summary>
/// Linked account (bank, wallet, vault, escrow, bond) per KoreId.
/// </summary>
[Table("KmaLinkedAccounts")]
public class KmaLinkedAccountEntity
{
    [Key][MaxLength(64)]
    public string AccountId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [Required][MaxLength(32)]
    public string AccountType { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string AccountName { get; set; } = string.Empty;

    [MaxLength(256)]
    public string Provider { get; set; } = string.Empty;

    [MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [Column(TypeName = "numeric(38,18)")]
    public decimal Balance { get; set; }

    [MaxLength(32)]
    public string Status { get; set; } = "Active";

    public DateTime LinkedAtUtc { get; set; }
}

/// <summary>
/// Activity feed per KoreId (treasury_pull, infinity_pull, conversion,
/// link_account, link_bond, holding_vault_*, payment_to_linked, kma_initialized).
/// Append-only — replaces the global 100-entry process-local list.
/// </summary>
[Table("KmaRecentActivities")]
public class KmaRecentActivityEntity
{
    [Key][MaxLength(64)]
    public string ActivityId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string Type { get; set; } = string.Empty;

    [Required][MaxLength(2000)]
    public string Description { get; set; } = string.Empty;

    [Column(TypeName = "numeric(38,18)")]
    public decimal Amount { get; set; }

    [MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [MaxLength(32)]
    public string Status { get; set; } = string.Empty;

    public DateTime TimestampUtc { get; set; }
}

/// <summary>
/// Interim holding vault (funds staged between pull and release).
/// Balance mutations are atomic at the row level.
/// </summary>
[Table("KmaHoldingVaults")]
public class KmaHoldingVaultEntity
{
    [Key][MaxLength(64)]
    public string HoldingVaultId { get; set; } = string.Empty;

    [MaxLength(320)]
    public string KmaAddress { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [Column(TypeName = "numeric(38,18)")]
    public decimal Balance { get; set; }

    [MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [MaxLength(32)]
    public string SourceType { get; set; } = string.Empty;

    [MaxLength(64)]
    public string SourceId { get; set; } = string.Empty;

    [MaxLength(32)]
    public string Status { get; set; } = "active";

    public DateTime CreatedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }
    public DateTime? ReleasedAtUtc { get; set; }
}

/// <summary>
/// Cumulative pull totals keyed by (SourceType, SourceId, Currency) —
/// replaces TreasuryPulledAmounts / InfinityPulledAmounts dicts.
/// SourceType: "treasury" | "infinity".
/// </summary>
[Table("KmaPullAggregates")]
public class KmaPullAggregateEntity
{
    [Required][MaxLength(16)]
    public string SourceType { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string SourceId { get; set; } = string.Empty;

    [Required][MaxLength(8)]
    public string Currency { get; set; } = string.Empty;

    [Column(TypeName = "numeric(38,18)")]
    public decimal TotalPulled { get; set; }

    public DateTime LastPullAtUtc { get; set; }
}
