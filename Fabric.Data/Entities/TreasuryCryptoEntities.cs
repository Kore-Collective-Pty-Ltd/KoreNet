using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Treasury Crypto Payment Intent - Main orchestration entity for Citi NY Treasury USD -> USDT TRC20 workflow.
    /// Tracks the complete lifecycle from Fedwire initiation through USDT withdrawal.
    /// Version: 77777.7.7 - Production Grade
    /// </summary>
    [Table("TreasuryCryptoPaymentIntents")]
    public class TreasuryCryptoPaymentIntentEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        [StringLength(50)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal AmountUsd { get; set; }

        [Required]
        [StringLength(10)]
        public string SourceCurrency { get; set; } = "USD";

        [Required]
        [StringLength(200)]
        public string SourceBank { get; set; } = "Citibank N.A. – New York (Treasury)";

        [Required]
        [StringLength(20)]
        public string Rail { get; set; } = "FEDWIRE";

        [Required]
        [StringLength(20)]
        public string TargetAsset { get; set; } = "USDT";

        [Required]
        [StringLength(20)]
        public string OrderType { get; set; } = "MARKET";

        [Required]
        [StringLength(20)]
        public string WithdrawalNetwork { get; set; } = "TRC20";

        [Required]
        [StringLength(100)]
        public string DestinationWallet { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string RequestedBy { get; set; } = string.Empty;

        [StringLength(500)]
        public string? Memo { get; set; }

        public DateTime? DeadlineUtc { get; set; }

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "INITIATED";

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
    /// Fedwire Details - Tracks Fedwire transaction details including IMAD/OMAD.
    /// </summary>
    [Table("TreasuryCryptoFedwireDetails")]
    public class TreasuryCryptoFedwireDetailsEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryCryptoPaymentIntentId { get; set; }

        [ForeignKey("TreasuryCryptoPaymentIntentId")]
        public TreasuryCryptoPaymentIntentEntity? PaymentIntent { get; set; }

        [Required]
        [StringLength(50)]
        public string FedwireId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string IMAD { get; set; } = string.Empty;

        [StringLength(50)]
        public string? OMAD { get; set; }

        [Required]
        [StringLength(200)]
        public string Sender { get; set; } = "Citibank N.A. – New York";

        [Required]
        [StringLength(20)]
        public string SenderBic { get; set; } = "CITIUS33";

        [Required]
        [StringLength(20)]
        public string SenderRoutingNumber { get; set; } = "021000089";

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = "USD";

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "SUBMITTED";

        public DateTime? AckAt { get; set; }

        public DateTime? SettledAt { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? UpdatedAt { get; set; }

        [StringLength(500)]
        public string? ErrorMessage { get; set; }

        public string? RawFedwireMessage { get; set; }

        public string? RawAckMessage { get; set; }
    }

    /// <summary>
    /// Treasury Liquidity Credit - Tracks credit to KoreNet internal treasury liquidity balance.
    /// </summary>
    [Table("TreasuryCryptoLiquidityCredits")]
    public class TreasuryCryptoLiquidityCreditEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryCryptoPaymentIntentId { get; set; }

        [ForeignKey("TreasuryCryptoPaymentIntentId")]
        public TreasuryCryptoPaymentIntentEntity? PaymentIntent { get; set; }

        [Required]
        [StringLength(50)]
        public string CreditId { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal AmountUsd { get; set; }

        [Required]
        [StringLength(100)]
        public string LiquidityPoolId { get; set; } = "KORENET-TREASURY-LIQUIDITY";

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "PENDING";

        public DateTime? CreditedAt { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? UpdatedAt { get; set; }

        [StringLength(500)]
        public string? ErrorMessage { get; set; }

        public string? Metadata { get; set; }
    }

    /// <summary>
    /// Market Order - Tracks USDT market buy order execution.
    /// </summary>
    [Table("TreasuryCryptoMarketOrders")]
    public class TreasuryCryptoMarketOrderEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryCryptoLiquidityCreditId { get; set; }

        [ForeignKey("TreasuryCryptoLiquidityCreditId")]
        public TreasuryCryptoLiquidityCreditEntity? LiquidityCredit { get; set; }

        [Required]
        [StringLength(50)]
        public string OrderId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string ExternalOrderId { get; set; } = string.Empty;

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
        [StringLength(20)]
        public string TradingPair { get; set; } = "USDT/USD";

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal QuoteAmountUsd { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? FilledAmount { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? AvgPrice { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? Fee { get; set; }

        [StringLength(20)]
        public string? FeeCurrency { get; set; }

        [Required]
        [StringLength(50)]
        public string Exchange { get; set; } = "BYBIT";

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "ORDER_SUBMITTED";

        public DateTime? FilledAt { get; set; }

        public DateTime? ConfirmedAt { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? UpdatedAt { get; set; }

        [StringLength(500)]
        public string? ErrorMessage { get; set; }

        public string? RawOrderResponse { get; set; }
    }

    /// <summary>
    /// Crypto Withdrawal - Tracks USDT TRC20 withdrawal to destination wallet.
    /// </summary>
    [Table("TreasuryCryptoWithdrawals")]
    public class TreasuryCryptoWithdrawalEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryCryptoMarketOrderId { get; set; }

        [ForeignKey("TreasuryCryptoMarketOrderId")]
        public TreasuryCryptoMarketOrderEntity? MarketOrder { get; set; }

        [Required]
        [StringLength(50)]
        public string WithdrawalId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string ExternalWithdrawalId { get; set; } = string.Empty;

        [Required]
        [StringLength(20)]
        public string Asset { get; set; } = "USDT";

        [Required]
        [StringLength(20)]
        public string Network { get; set; } = "TRC20";

        [Required]
        [Column(TypeName = "decimal(38,8)")]
        public decimal Amount { get; set; }

        [Column(TypeName = "decimal(38,8)")]
        public decimal? Fee { get; set; }

        [Required]
        [StringLength(100)]
        public string DestinationAddress { get; set; } = string.Empty;

        [StringLength(100)]
        public string? TxId { get; set; }

        public int? Confirmations { get; set; }

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "WITHDRAWAL_SUBMITTED";

        public DateTime? TxIdAssignedAt { get; set; }

        public DateTime? ConfirmedOnChainAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? UpdatedAt { get; set; }

        [StringLength(500)]
        public string? ErrorMessage { get; set; }

        public string? RawWithdrawalResponse { get; set; }
    }

    /// <summary>
    /// Approval Record - Tracks LICK-signed approvals for dual-control.
    /// </summary>
    [Table("TreasuryCryptoApprovalRecords")]
    public class TreasuryCryptoApprovalRecordEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryCryptoPaymentIntentId { get; set; }

        [ForeignKey("TreasuryCryptoPaymentIntentId")]
        public TreasuryCryptoPaymentIntentEntity? PaymentIntent { get; set; }

        [Required]
        [StringLength(100)]
        public string ApproverKoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string ApproverName { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string ApprovalType { get; set; } = "LICK_SIGNATURE";

        [Required]
        [StringLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string LickVariant { get; set; } = "standard";

        [Required]
        public long SignatureTimestamp { get; set; }

        [Required]
        public DateTime ApprovedAt { get; set; } = DateTime.UtcNow;

        [StringLength(500)]
        public string? Comments { get; set; }

        public string? Metadata { get; set; }
    }

    /// <summary>
    /// Audit Trail - Immutable audit log for all treasury crypto operations.
    /// </summary>
    [Table("TreasuryCryptoAuditTrail")]
    public class TreasuryCryptoAuditTrailEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [StringLength(50)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string EntityType { get; set; } = string.Empty;

        public Guid? EntityId { get; set; }

        [Required]
        public string PayloadJson { get; set; } = "{}";

        [Required]
        [StringLength(128)]
        public string PayloadHash { get; set; } = string.Empty;

        [StringLength(128)]
        public string? PreviousHash { get; set; }

        [Required]
        [StringLength(128)]
        public string SignedHash { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string SignedBy { get; set; } = "SYSTEM";

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [StringLength(50)]
        public string? IpAddress { get; set; }

        [StringLength(200)]
        public string? UserAgent { get; set; }
    }

    /// <summary>
    /// State transition history for payment intents.
    /// </summary>
    [Table("TreasuryCryptoStateTransitions")]
    public class TreasuryCryptoStateTransitionEntity
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid TreasuryCryptoPaymentIntentId { get; set; }

        [ForeignKey("TreasuryCryptoPaymentIntentId")]
        public TreasuryCryptoPaymentIntentEntity? PaymentIntent { get; set; }

        [Required]
        [StringLength(50)]
        public string FromState { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string ToState { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string Trigger { get; set; } = string.Empty;

        [Required]
        public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;

        [StringLength(100)]
        public string? TransitionedBy { get; set; }

        [StringLength(500)]
        public string? Reason { get; set; }

        public string? Metadata { get; set; }
    }
}
