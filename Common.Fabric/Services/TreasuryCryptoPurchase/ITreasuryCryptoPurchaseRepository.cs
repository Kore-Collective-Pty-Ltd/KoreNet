using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface ITreasuryCryptoPurchaseRepository
    {
        Task<TreasuryPaymentIntentModel?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default);
        Task<TreasuryPaymentIntentModel?> GetIntentByCorrelationIdAsync(string correlationId, CancellationToken ct = default);
        Task<TreasuryPaymentIntentModel?> GetIntentByIdAsync(Guid id, CancellationToken ct = default);
        Task SaveIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default);
        Task UpdateIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default);

        Task<List<TreasuryApprovalRecordModel>> GetApprovalsForIntentAsync(Guid intentId, CancellationToken ct = default);
        Task SaveApprovalAsync(TreasuryApprovalRecordModel approval, CancellationToken ct = default);

        Task<FedwireDetailsModel?> GetFedwireDetailsForIntentAsync(Guid intentId, CancellationToken ct = default);
        Task SaveFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default);
        Task UpdateFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default);

        Task<TreasuryLiquidityCreditModel?> GetLiquidityCreditForIntentAsync(Guid intentId, CancellationToken ct = default);
        Task SaveLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default);
        Task UpdateLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default);

        Task<MarketOrderModel?> GetMarketOrderForCreditAsync(Guid creditId, CancellationToken ct = default);
        Task SaveMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default);
        Task UpdateMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default);

        Task<TreasuryCryptoWithdrawalModel?> GetWithdrawalForOrderAsync(Guid orderId, CancellationToken ct = default);
        Task SaveWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default);
        Task UpdateWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default);

        Task<string?> GetLastAuditHashAsync(string correlationId, CancellationToken ct = default);
        Task SaveAuditEventAsync(TreasuryCryptoPurchaseAuditTrailModel auditEvent, CancellationToken ct = default);
        Task<List<TreasuryCryptoPurchaseAuditTrailModel>> GetAuditEventsAsync(string correlationId, CancellationToken ct = default);

        Task<WhitelistedWalletModel?> GetWhitelistedWalletAsync(string address, string network, CancellationToken ct = default);
        Task SaveWhitelistedWalletAsync(WhitelistedWalletModel wallet, CancellationToken ct = default);
    }

    #region Repository Models

    public class TreasuryPaymentIntentModel
    {
        public Guid Id { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public string SourceBank { get; set; } = "Citibank N.A. – New York (Treasury)";
        public string Rail { get; set; } = "FEDWIRE";
        public string Asset { get; set; } = "USDT";
        public string OrderType { get; set; } = "MARKET";
        public string WithdrawalNetwork { get; set; } = "ERC20";
        public string DestinationWalletErc20 { get; set; } = string.Empty;
        public string RequestedByKoreId { get; set; } = string.Empty;
        public DateTime? DeadlineUtc { get; set; }
        public string? Memo { get; set; }
        public TreasuryPaymentIntentStatus Status { get; set; }
        public string IdempotencyKey { get; set; } = string.Empty;
        public int RequiredApprovers { get; set; } = 2;
        public int CurrentApprovers { get; set; } = 0;
        public string? Metadata { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
    }

    public class TreasuryApprovalRecordModel
    {
        public Guid Id { get; set; }
        public Guid TreasuryPaymentIntentId { get; set; }
        public string ApproverKoreId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string SignatureType { get; set; } = "LICK-HMAC-SHA256";
        public DateTime ApprovedAt { get; set; }
        public string? ApprovalComment { get; set; }
        public string? PayloadHash { get; set; }
    }

    public class FedwireDetailsModel
    {
        public Guid Id { get; set; }
        public Guid TreasuryPaymentIntentId { get; set; }
        public string IMAD { get; set; } = string.Empty;
        public string? OMAD { get; set; }
        public string Sender { get; set; } = "Citi NY";
        public string SenderABA { get; set; } = string.Empty;
        public string Receiver { get; set; } = string.Empty;
        public string ReceiverABA { get; set; } = string.Empty;
        public string Status { get; set; } = "PENDING";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? FedReference { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? AckAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public string? RawAckPayload { get; set; }
    }

    public class TreasuryLiquidityCreditModel
    {
        public Guid Id { get; set; }
        public Guid TreasuryPaymentIntentId { get; set; }
        public decimal AmountUsd { get; set; }
        public DateTime? CreditedAt { get; set; }
        public string Status { get; set; } = "PENDING";
        public string? LiquidityPoolId { get; set; }
        public string? CreditReference { get; set; }
        public decimal? BalanceBefore { get; set; }
        public decimal? BalanceAfter { get; set; }
        public string? LedgerEntryHash { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class MarketOrderModel
    {
        public Guid Id { get; set; }
        public Guid LiquidityCreditId { get; set; }
        public string Asset { get; set; } = "USDT";
        public string Side { get; set; } = "BUY";
        public string Type { get; set; } = "MARKET";
        public decimal QuoteAmountUsd { get; set; }
        public decimal? FilledAmount { get; set; }
        public decimal? AvgPrice { get; set; }
        public string? ExternalRef { get; set; }
        public string? Exchange { get; set; }
        public MarketOrderStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? FilledAt { get; set; }
        public string? RawOrderResponse { get; set; }
    }

    public class TreasuryCryptoWithdrawalModel
    {
        public Guid Id { get; set; }
        public Guid MarketOrderId { get; set; }
        public string Asset { get; set; } = "USDT";
        public string Network { get; set; } = "ERC20";
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string? TxId { get; set; }
        public CryptoWithdrawalStatus Status { get; set; }
        public decimal? EstimatedGasUsd { get; set; }
        public decimal? ActualGasUsd { get; set; }
        public decimal? GasPriceGwei { get; set; }
        public int? GasLimit { get; set; }
        public int? CurrentConfirmations { get; set; }
        public int RequiredConfirmations { get; set; } = 12;
        public long? BlockNumber { get; set; }
        public string? BlockHash { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? TxIdAssignedAt { get; set; }
        public DateTime? ConfirmedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? WithdrawalId { get; set; }
        public string? ErrorMessage { get; set; }
        public string? RawWithdrawalResponse { get; set; }
    }

    public class TreasuryCryptoPurchaseAuditTrailModel
    {
        public long Id { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string PayloadJson { get; set; } = string.Empty;
        public string SignedHash { get; set; } = string.Empty;
        public string? PreviousHash { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class WhitelistedWalletModel
    {
        public Guid Id { get; set; }
        public string Address { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string Label { get; set; } = string.Empty;
        public string AddedByKoreId { get; set; } = string.Empty;
        public DateTime AddedAt { get; set; }
        public bool IsActive { get; set; }
        public bool SanctionsScreened { get; set; }
        public DateTime? LastSanctionsCheckAt { get; set; }
    }

    #endregion

    #region Status Enums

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
        CANCELLED = 98,
        FAILED = 99
    }

    public enum FedwireStatus
    {
        PENDING = 0,
        SUBMITTED = 1,
        ACKNOWLEDGED = 2,
        SETTLED = 3,
        FAILED = 99
    }

    public enum LiquidityCreditStatus
    {
        PENDING = 0,
        CREDITED = 1,
        CONFIRMED = 2,
        FAILED = 99
    }

    public enum MarketOrderStatus
    {
        ORDER_SUBMITTED = 0,
        PARTIALLY_FILLED = 1,
        FILLED = 2,
        CONFIRMED = 3,
        FAILED = 99
    }

    public enum CryptoWithdrawalStatus
    {
        WITHDRAWAL_SUBMITTED = 0,
        TXID_ASSIGNED = 1,
        CONFIRMED_ONCHAIN = 2,
        COMPLETE = 3,
        FAILED = 99
    }

    #endregion
}
