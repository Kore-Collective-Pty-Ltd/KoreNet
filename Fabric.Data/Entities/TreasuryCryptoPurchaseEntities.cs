using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Treasury Crypto Purchase Workflow Entities
    /// Implements: Citi NY Treasury USD -> KoreNet -> Market Buy USDT -> Withdraw ERC20
    /// Version: 77777.7.7 - Production-grade, auditable, compliance-first
    /// </summary>

    #region State Machine Enums

    /// <summary>
    /// TreasuryPaymentIntent state machine (hard enforced):
    /// INITIATED -> APPROVAL_PENDING -> APPROVED -> FEDWIRE_SUBMITTED -> FEDWIRE_ACKED -> SETTLED -> CREDITED -> COMPLETED
    /// </summary>
    public enum TreasuryPaymentIntentStatus
    {
        INITIATED = 0,
        APPROVAL_PENDING = 1,
        APPROVED = 2,
        FEDWIRE_SUBMITTED = 3,
        FEDWIRE_ACKED = 4,
        SETTLED = 5,
        CREDITED = 6,
        COMPLETED = 7,
        FAILED = 99,
        CANCELLED = 98
    }

    /// <summary>
    /// MarketOrder state machine (hard enforced):
    /// ORDER_SUBMITTED -> FILLED -> CONFIRMED
    /// </summary>
    public enum MarketOrderStatus
    {
        ORDER_SUBMITTED = 0,
        PARTIALLY_FILLED = 1,
        FILLED = 2,
        CONFIRMED = 3,
        FAILED = 99,
        CANCELLED = 98
    }

    /// <summary>
    /// CryptoWithdrawal state machine (hard enforced):
    /// WITHDRAWAL_SUBMITTED -> TXID_ASSIGNED -> CONFIRMED_ONCHAIN -> COMPLETE
    /// </summary>
    public enum CryptoWithdrawalStatus
    {
        WITHDRAWAL_SUBMITTED = 0,
        TXID_ASSIGNED = 1,
        PENDING_CONFIRMATIONS = 2,
        CONFIRMED_ONCHAIN = 3,
        COMPLETE = 4,
        FAILED = 99,
        CANCELLED = 98
    }

    #endregion

    #region Core Entities

    /// <summary>
    /// TreasuryPaymentIntent - Core entity for the crypto purchase workflow.
    /// Tracks the entire lifecycle from USD debit to USDT withdrawal.
    /// </summary>
    [Table("TreasuryPaymentIntents")]
    public class TreasuryPaymentIntentEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        [StringLength(100)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal AmountUsd { get; set; }

        [Required]
        [StringLength(200)]
        public string SourceBank { get; set; } = "Citibank N.A. - New York (Treasury)";

        [Required]
        [StringLength(20)]
        public string Rail { get; set; } = "FEDWIRE";

        [Required]
        [StringLength(20)]
        public string Asset { get; set; } = "USDT";

        [Required]
        [StringLength(20)]
        public string OrderType { get; set; } = "MARKET";

        [Required]
        [StringLength(20)]
        public string WithdrawalNetwork { get; set; } = "ERC20";

        [Required]
        [StringLength(42)]
        public string DestinationWalletErc20 { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string RequestedByKoreId { get; set; } = string.Empty;

        [StringLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        public DateTime DeadlineUtc { get; set; }

        [StringLength(500)]
        public string? Memo { get; set; }

        [Required]
        public TreasuryPaymentIntentStatus Status { get; set; } = TreasuryPaymentIntentStatus.INITIATED;

        [Required]
        public int RequiredApprovers { get; set; } = 2;

        public int CurrentApprovers { get; set; } = 0;

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? UpdatedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        [StringLength(1000)]
        public string? ErrorMessage { get; set; }

        [StringLength(50)]
        public string? ErrorCode { get; set; }

        public string? Metadata { get; set; }
    }

    /// <summary>
    /// FedwireDetails - Stores Fedwire acknowledgement details.
    /// IMAD is mandatory, OMAD captured when available.
    /// </summary>
    [Table("TreasuryFedwireDetails")]
    public class FedwireDetailsEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryPaymentIntentId { get; set; }

        [ForeignKey(nameof(TreasuryPaymentIntentId))]
        public TreasuryPaymentIntentEntity? TreasuryPaymentIntent { get; set; }

        [Required]
        [StringLength(50)]
        public string IMAD { get; set; } = string.Empty;

        [StringLength(50)]
        public string? OMAD { get; set; }

        [Required]
        [StringLength(200)]
        public string Sender { get; set; } = "Citibank N.A. - New York";

        [Required]
        [StringLength(11)]
        public string SenderABA { get; set; } = "021000089";

        [StringLength(200)]
        public string? Receiver { get; set; }

        [StringLength(11)]
        public string? ReceiverABA { get; set; }

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "PENDING";

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(3)]
        public string Currency { get; set; } = "USD";

        [StringLength(100)]
        public string? FedReference { get; set; }

        public DateTime? AckAt { get; set; }

        public DateTime? SettledAt { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string? RawAckPayload { get; set; }
    }

    /// <summary>
    /// TreasuryLiquidityCredit - Tracks credit to KoreNet internal treasury liquidity balance.
    /// </summary>
    [Table("TreasuryLiquidityCredits")]
    public class TreasuryLiquidityCreditEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryPaymentIntentId { get; set; }

        [ForeignKey(nameof(TreasuryPaymentIntentId))]
        public TreasuryPaymentIntentEntity? TreasuryPaymentIntent { get; set; }

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal AmountUsd { get; set; }

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "PENDING";

        [Required]
        [StringLength(100)]
        public string LiquidityPoolId { get; set; } = "KORENET-TREASURY-USD-POOL";

        [Column(TypeName = "decimal(38,2)")]
        public decimal? BalanceBefore { get; set; }

        [Column(TypeName = "decimal(38,2)")]
        public decimal? BalanceAfter { get; set; }

        public DateTime? CreditedAt { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [StringLength(128)]
        public string? LedgerEntryHash { get; set; }

        [StringLength(100)]
        public string? CreditReference { get; set; }
    }

    /// <summary>
    /// MarketOrder - Tracks the MARKET BUY of USDT using KoreNet's internal liquidity/exchange adapter.
    /// </summary>
    [Table("TreasuryMarketOrders")]
    public class MarketOrderEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid LiquidityCreditId { get; set; }

        [ForeignKey(nameof(LiquidityCreditId))]
        public TreasuryLiquidityCreditEntity? LiquidityCredit { get; set; }

        [Required]
        [StringLength(20)]
        public string Asset { get; set; } = "USDT";

        [Required]
        [StringLength(10)]
        public string Side { get; set; } = "BUY";

        [Required]
        [StringLength(10)]
        public string Type { get; set; } = "MARKET";

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal QuoteAmountUsd { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? FilledAmount { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? AvgPrice { get; set; }

        [StringLength(100)]
        public string? ExternalRef { get; set; }

        [StringLength(50)]
        public string? Exchange { get; set; }

        [Required]
        public MarketOrderStatus Status { get; set; } = MarketOrderStatus.ORDER_SUBMITTED;

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? FilledAt { get; set; }

        public DateTime? ConfirmedAt { get; set; }

        [StringLength(1000)]
        public string? ErrorMessage { get; set; }

        public string? RawOrderResponse { get; set; }
    }

    /// <summary>
    /// CryptoWithdrawal - Tracks USDT withdrawal on Ethereum (ERC20) to whitelisted destination wallet.
    /// </summary>
    [Table("TreasuryCryptoPurchaseWithdrawals")]
    public class TreasuryCryptoPurchaseWithdrawalEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid MarketOrderId { get; set; }

        [ForeignKey(nameof(MarketOrderId))]
        public MarketOrderEntity? MarketOrder { get; set; }

        [Required]
        [StringLength(20)]
        public string Asset { get; set; } = "USDT";

        [Required]
        [StringLength(20)]
        public string Network { get; set; } = "ERC20";

        [Required]
        [Column(TypeName = "decimal(38,8)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(42)]
        public string DestinationAddress { get; set; } = string.Empty;

        [StringLength(66)]
        public string? TxId { get; set; }

        [Required]
        public CryptoWithdrawalStatus Status { get; set; } = CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED;

        [Column(TypeName = "decimal(38,8)")]
        public decimal? EstimatedGasUsd { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? ActualGasUsd { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? GasPriceGwei { get; set; }

        public int? GasLimit { get; set; }

        public int RequiredConfirmations { get; set; } = 12;

        public int CurrentConfirmations { get; set; } = 0;

        public long? BlockNumber { get; set; }

        [StringLength(66)]
        public string? BlockHash { get; set; }

        [StringLength(100)]
        public string? WithdrawalId { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? TxIdAssignedAt { get; set; }

        public DateTime? ConfirmedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        [StringLength(1000)]
        public string? ErrorMessage { get; set; }

        public string? RawWithdrawalResponse { get; set; }
    }

    /// <summary>
    /// ApprovalRecord - Tracks dual-control approvals with LICK signing.
    /// </summary>
    [Table("TreasuryApprovalRecords")]
    public class TreasuryApprovalRecordEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryPaymentIntentId { get; set; }

        [ForeignKey(nameof(TreasuryPaymentIntentId))]
        public TreasuryPaymentIntentEntity? TreasuryPaymentIntent { get; set; }

        [Required]
        [StringLength(100)]
        public string ApproverKoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string SignatureType { get; set; } = "LICK-HMAC-SHA256";

        [Required]
        public DateTime ApprovedAt { get; set; } = DateTime.UtcNow;

        [StringLength(500)]
        public string? ApprovalComment { get; set; }

        [StringLength(50)]
        public string? IpAddress { get; set; }

        [StringLength(200)]
        public string? UserAgent { get; set; }

        [Required]
        [StringLength(128)]
        public string PayloadHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// AuditTrail - Immutable audit records for the entire workflow.
    /// </summary>
    [Table("TreasuryCryptoPurchaseAuditTrail")]
    public class TreasuryCryptoPurchaseAuditTrailEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [StringLength(100)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        public string PayloadJson { get; set; } = "{}";

        [Required]
        [StringLength(128)]
        public string SignedHash { get; set; } = string.Empty;

        [StringLength(128)]
        public string? PreviousHash { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [StringLength(100)]
        public string? KoreId { get; set; }

        [StringLength(50)]
        public string? IMAD { get; set; }

        [StringLength(50)]
        public string? OMAD { get; set; }

        [StringLength(100)]
        public string? OrderId { get; set; }

        [StringLength(100)]
        public string? WithdrawalId { get; set; }

        [StringLength(66)]
        public string? TxId { get; set; }
    }

    /// <summary>
    /// WhitelistedWallet - Stores whitelisted ERC20 destination addresses.
    /// </summary>
    [Table("TreasuryWhitelistedWallets")]
    public class WhitelistedWalletEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        [StringLength(42)]
        public string Address { get; set; } = string.Empty;

        [Required]
        [StringLength(20)]
        public string Network { get; set; } = "ERC20";

        [Required]
        [StringLength(200)]
        public string Label { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string AddedByKoreId { get; set; } = string.Empty;

        [Required]
        public DateTime AddedAt { get; set; } = DateTime.UtcNow;

        public bool IsActive { get; set; } = true;

        public DateTime? DeactivatedAt { get; set; }

        [StringLength(100)]
        public string? DeactivatedByKoreId { get; set; }

        [StringLength(500)]
        public string? Notes { get; set; }

        public bool SanctionsScreened { get; set; } = false;

        public DateTime? LastSanctionsCheckAt { get; set; }
    }

    #endregion
}
