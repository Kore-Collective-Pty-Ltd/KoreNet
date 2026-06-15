using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreCardOrchestrator.Module.Data;

/// <summary>
/// Database entity for persistent card storage
/// </summary>
[Table("cards")]
public class CardEntity
{
    [Key]
    [Column("id")]
    public string Id { get; set; } = string.Empty;

    [Column("user_id")]
    [MaxLength(100)]
    public string UserId { get; set; } = string.Empty;

    [Column("masked_pan")]
    [MaxLength(50)]
    public string MaskedPan { get; set; } = string.Empty;

    [Column("card_type")]
    [MaxLength(50)]
    public string CardType { get; set; } = string.Empty;

    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = string.Empty;

    [Column("currency")]
    [MaxLength(10)]
    public string Currency { get; set; } = string.Empty;

    [Column("issued_at")]
    public DateTime IssuedAt { get; set; }

    [Column("expires_at")]
    public DateTime ExpiresAt { get; set; }

    [Column("daily_limit")]
    public decimal DailyLimit { get; set; }

    [Column("monthly_limit")]
    public decimal MonthlyLimit { get; set; }

    [Column("transaction_limit")]
    public decimal TransactionLimit { get; set; }

    [Column("max_transactions_per_day")]
    public int MaxTransactionsPerDay { get; set; }

    [Column("online_enabled")]
    public bool OnlineEnabled { get; set; }

    [Column("international_enabled")]
    public bool InternationalEnabled { get; set; }

    [Column("contactless_enabled")]
    public bool ContactlessEnabled { get; set; }

    [Column("metadata", TypeName = "jsonb")]
    public string MetadataJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Database entity for persistent card transaction storage
/// </summary>
[Table("card_transactions")]
public class CardTransactionEntity
{
    [Key]
    [Column("id")]
    public string Id { get; set; } = string.Empty;

    [Column("card_id")]
    [MaxLength(100)]
    public string CardId { get; set; } = string.Empty;

    [Column("timestamp")]
    public DateTime Timestamp { get; set; }

    [Column("transaction_type")]
    [MaxLength(50)]
    public string TransactionType { get; set; } = string.Empty;

    [Column("amount")]
    public decimal Amount { get; set; }

    [Column("currency")]
    [MaxLength(10)]
    public string Currency { get; set; } = string.Empty;

    [Column("merchant_name")]
    [MaxLength(200)]
    public string MerchantName { get; set; } = string.Empty;

    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = string.Empty;

    [Column("auth_code")]
    [MaxLength(50)]
    public string? AuthCode { get; set; }

    [Column("decline_reason")]
    [MaxLength(500)]
    public string? DeclineReason { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    // Navigation property
    public CardEntity? Card { get; set; }
}
