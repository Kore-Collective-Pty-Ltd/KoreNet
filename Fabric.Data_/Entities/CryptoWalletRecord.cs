using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("crypto_wallets")]
    public class CryptoWalletRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("wallet_id")]
        [MaxLength(100)]
        public string WalletId { get; set; } = string.Empty;

        [Required]
        [Column("user_id")]
        [MaxLength(100)]
        public string UserId { get; set; } = string.Empty;

        [Required]
        [Column("wallet_name")]
        [MaxLength(255)]
        public string WalletName { get; set; } = string.Empty;

        [Column("wallet_type")]
        [MaxLength(50)]
        public string WalletType { get; set; } = "Standard";

        [Column("chain_id")]
        [MaxLength(50)]
        public string ChainId { get; set; } = "ETH";

        [Column("address")]
        [MaxLength(255)]
        public string Address { get; set; } = string.Empty;

        [Column("supported_networks")]
        public string? SupportedNetworks { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "Active";

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("vault_id")]
        [MaxLength(100)]
        public string? VaultId { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    [Table("crypto_transactions")]
    public class CryptoTransactionRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("transaction_id")]
        [MaxLength(100)]
        public string TransactionId { get; set; } = string.Empty;

        [Column("tx_hash")]
        [MaxLength(255)]
        public string? TxHash { get; set; }

        [Required]
        [Column("wallet_id")]
        [MaxLength(100)]
        public string WalletId { get; set; } = string.Empty;

        [Required]
        [Column("transaction_type")]
        [MaxLength(50)]
        public string TransactionType { get; set; } = string.Empty;

        [Column("amount")]
        public decimal Amount { get; set; }

        [Column("symbol")]
        [MaxLength(20)]
        public string Symbol { get; set; } = string.Empty;

        [Column("network")]
        [MaxLength(50)]
        public string Network { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "Pending";

        [Column("from_address")]
        [MaxLength(255)]
        public string? FromAddress { get; set; }

        [Column("to_address")]
        [MaxLength(255)]
        public string? ToAddress { get; set; }

        [Column("fee")]
        public decimal Fee { get; set; }

        [Column("confirmations")]
        public int Confirmations { get; set; }

        [Column("block_number")]
        public long? BlockNumber { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("confirmed_at")]
        public DateTime? ConfirmedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    [Table("crypto_balances")]
    public class CryptoBalanceRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("wallet_id")]
        [MaxLength(100)]
        public string WalletId { get; set; } = string.Empty;

        [Required]
        [Column("symbol")]
        [MaxLength(20)]
        public string Symbol { get; set; } = string.Empty;

        [Column("network")]
        [MaxLength(50)]
        public string Network { get; set; } = string.Empty;

        [Column("total_balance")]
        public decimal TotalBalance { get; set; }

        [Column("available_balance")]
        public decimal AvailableBalance { get; set; }

        [Column("pending_balance")]
        public decimal PendingBalance { get; set; }

        [Column("staked_balance")]
        public decimal StakedBalance { get; set; }

        [Column("usd_value")]
        public decimal UsdValue { get; set; }

        [Required]
        [Column("last_updated")]
        public DateTime LastUpdated { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    [Table("crypto_deposit_addresses")]
    public class CryptoDepositAddressRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("wallet_id")]
        [MaxLength(100)]
        public string WalletId { get; set; } = string.Empty;

        [Required]
        [Column("address")]
        [MaxLength(255)]
        public string Address { get; set; } = string.Empty;

        [Required]
        [Column("network")]
        [MaxLength(50)]
        public string Network { get; set; } = string.Empty;

        [Column("memo")]
        [MaxLength(255)]
        public string? Memo { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    [Table("crypto_exchange_quotes")]
    public class CryptoExchangeQuoteRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("quote_id")]
        [MaxLength(100)]
        public string QuoteId { get; set; } = string.Empty;

        [Required]
        [Column("from_symbol")]
        [MaxLength(20)]
        public string FromSymbol { get; set; } = string.Empty;

        [Required]
        [Column("to_symbol")]
        [MaxLength(20)]
        public string ToSymbol { get; set; } = string.Empty;

        [Column("from_amount")]
        public decimal FromAmount { get; set; }

        [Column("to_amount")]
        public decimal ToAmount { get; set; }

        [Column("exchange_rate")]
        public decimal ExchangeRate { get; set; }

        [Column("fee")]
        public decimal Fee { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "Pending";

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("expires_at")]
        public DateTime ExpiresAt { get; set; }

        [Column("executed_at")]
        public DateTime? ExecutedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    [Table("crypto_staking_records")]
    public class CryptoStakingRecord
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("staking_id")]
        [MaxLength(100)]
        public string StakingId { get; set; } = string.Empty;

        [Required]
        [Column("wallet_id")]
        [MaxLength(100)]
        public string WalletId { get; set; } = string.Empty;

        [Required]
        [Column("symbol")]
        [MaxLength(20)]
        public string Symbol { get; set; } = string.Empty;

        [Column("amount")]
        public decimal Amount { get; set; }

        [Column("apy")]
        public decimal Apy { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "Active";

        [Required]
        [Column("staked_at")]
        public DateTime StakedAt { get; set; }

        [Column("unlock_at")]
        public DateTime UnlockAt { get; set; }

        [Column("unstaked_at")]
        public DateTime? UnstakedAt { get; set; }

        [Column("rewards_earned")]
        public decimal RewardsEarned { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
