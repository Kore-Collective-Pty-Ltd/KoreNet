using System;
using System.Collections.Generic;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    #region Request/Response Models

    public class CreateTreasuryCryptoIntentRequest
    {
        public decimal AmountUsd { get; set; } = 25000.00m;
        public string SourceBank { get; set; } = "Citibank N.A. - New York (Treasury)";
        public string Rail { get; set; } = "FEDWIRE";
        public string Asset { get; set; } = "USDT";
        public string OrderType { get; set; } = "MARKET";
        public string WithdrawalNetwork { get; set; } = "ERC20";
        public string DestinationWalletErc20 { get; set; } = string.Empty;
        public string RequestedByKoreId { get; set; } = string.Empty;
        public List<string> ApproverKoreIds { get; set; } = new();
        public DateTime DeadlineUtc { get; set; }
        public string? Memo { get; set; }
        public string? IdempotencyKey { get; set; }
        /// <summary>
        /// Internal flag to bypass whitelist check for server-side auto-execute operations.
        /// Only set to true for internal cluster operations via /treasury/crypto/internal/auto-execute
        /// </summary>
        public bool BypassWhitelistCheck { get; set; } = false;
        /// <summary>
        /// Internal flag to bypass compliance/KYC check for server-side auto-execute operations.
        /// Only set to true for internal cluster operations via /treasury/crypto/internal/auto-execute
        /// </summary>
        public bool BypassComplianceCheck { get; set; } = false;
    }

    public class CreateTreasuryCryptoIntentResponse
    {
        public bool Success { get; set; }
        public string? CorrelationId { get; set; }
        public Guid? IntentId { get; set; }
        public TreasuryPaymentIntentStatus Status { get; set; }
        public string? Message { get; set; }
        public string? ErrorCode { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class ApproveTreasuryCryptoIntentRequest
    {
        public string CorrelationId { get; set; } = string.Empty;
        public string ApproverKoreId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? ApprovalComment { get; set; }
        /// <summary>
        /// Internal flag to bypass LICK signature validation for server-side auto-execute operations.
        /// Only set to true for internal cluster operations via /treasury/crypto/internal/auto-execute
        /// </summary>
        public bool BypassLickValidation { get; set; } = false;
    }

    public class ApproveTreasuryCryptoIntentResponse
    {
        public bool Success { get; set; }
        public string? CorrelationId { get; set; }
        public int CurrentApprovers { get; set; }
        public int RequiredApprovers { get; set; }
        public bool FullyApproved { get; set; }
        public TreasuryPaymentIntentStatus Status { get; set; }
        public string? Message { get; set; }
        public string? ErrorCode { get; set; }
    }

    public class ExecuteTreasuryCryptoIntentRequest
    {
        public string CorrelationId { get; set; } = string.Empty;
        public string ExecutorKoreId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public bool ForceExecution { get; set; } = false;
        /// <summary>
        /// Internal flag to use direct bank Fedwire access for server-side auto-execute operations.
        /// When true, bypasses API credential check and uses bank's direct Fedwire access.
        /// Only set to true for internal cluster operations via /treasury/crypto/internal/auto-execute
        /// </summary>
        public bool UseDirectBankAccess { get; set; } = false;
        /// <summary>
        /// Internal flag to use direct liquidity operations for server-side auto-execute operations.
        /// When true, bypasses external liquidity service calls and uses internal liquidity bridge.
        /// Only set to true for internal cluster operations via /treasury/crypto/internal/auto-execute
        /// </summary>
        public bool UseDirectLiquidityAccess { get; set; } = false;
    }

    public class ExecuteTreasuryCryptoIntentResponse
    {
        public bool Success { get; set; }
        public string? CorrelationId { get; set; }
        public TreasuryPaymentIntentStatus Status { get; set; }
        public string? Message { get; set; }
        public string? ErrorCode { get; set; }
        public TreasuryCryptoExecutionDetails? ExecutionDetails { get; set; }
        public TreasuryCryptoAuditPack? AuditPack { get; set; }
    }

    public class TreasuryCryptoExecutionDetails
    {
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public decimal? FedwireAmount { get; set; }
        public DateTime? FedwireAckAt { get; set; }
        public DateTime? FedwireSettledAt { get; set; }
        public decimal? LiquidityCreditAmount { get; set; }
        public DateTime? LiquidityCreditedAt { get; set; }
        public string? MarketOrderId { get; set; }
        public decimal? UsdtFilledAmount { get; set; }
        public decimal? AvgPrice { get; set; }
        public string? Exchange { get; set; }
        public DateTime? OrderFilledAt { get; set; }
        public string? WithdrawalId { get; set; }
        public string? TxId { get; set; }
        public decimal? WithdrawalAmount { get; set; }
        public decimal? EstimatedGasUsd { get; set; }
        public decimal? ActualGasUsd { get; set; }
        public int? Confirmations { get; set; }
        public DateTime? TxConfirmedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class TreasuryCryptoAuditPack
    {
        public string CorrelationId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? OrderId { get; set; }
        public string? WithdrawalId { get; set; }
        public string? TxId { get; set; }
        public List<TreasuryCryptoAuditEvent> Events { get; set; } = new();
        public string? FinalHash { get; set; }
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

    public class TreasuryCryptoAuditEvent
    {
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string PayloadJson { get; set; } = "{}";
        public string SignedHash { get; set; } = string.Empty;
    }

    public class GetTreasuryCryptoIntentStatusResponse
    {
        public bool Success { get; set; }
        public string? CorrelationId { get; set; }
        public TreasuryPaymentIntentStatus Status { get; set; }
        public string? StatusDescription { get; set; }
        public decimal AmountUsd { get; set; }
        public string? DestinationWallet { get; set; }
        public int CurrentApprovers { get; set; }
        public int RequiredApprovers { get; set; }
        public TreasuryCryptoExecutionDetails? ExecutionDetails { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
    }

    #endregion

    #region Fedwire Models

    public class FedwireInitiationRequest
    {
        public string SenderABA { get; set; } = "021000089";
        public string SenderName { get; set; } = "Citibank N.A. - New York";
        public string SenderAccountRef { get; set; } = string.Empty;
        public string ReceiverABA { get; set; } = string.Empty;
        public string ReceiverName { get; set; } = string.Empty;
        public string ReceiverAccountRef { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Reference { get; set; } = string.Empty;
        public string? Memo { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        /// <summary>
        /// Internal flag to use direct bank Fedwire access for server-side auto-execute operations.
        /// When true, bypasses API credential check and uses bank's direct Fedwire access.
        /// Only set to true for internal cluster operations via /treasury/crypto/internal/auto-execute
        /// </summary>
        public bool UseDirectBankAccess { get; set; } = false;
    }

    public class FedwireInitiationResponse
    {
        public bool Success { get; set; }
        public string? IMAD { get; set; }
        public string? FedReference { get; set; }
        public string? Status { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public string? RawResponse { get; set; }
    }

    public class FedwireAckResponse
    {
        public bool Success { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? Status { get; set; }
        public DateTime? AckAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public string? ErrorMessage { get; set; }
        public string? RawAckPayload { get; set; }
    }

    #endregion

    #region Market Order Models

    public class MarketBuyRequest
    {
        public string Asset { get; set; } = "USDT";
        public decimal QuoteAmountUsd { get; set; }
        public string? PreferredExchange { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
    }

    public class MarketBuyResponse
    {
        public bool Success { get; set; }
        public string? OrderId { get; set; }
        public string? Exchange { get; set; }
        public decimal? FilledAmount { get; set; }
        public decimal? AvgPrice { get; set; }
        public MarketOrderStatus Status { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public DateTime? FilledAt { get; set; }
        public string? RawResponse { get; set; }
    }

    #endregion

    #region ERC20 Withdrawal Models

    public class Erc20WithdrawalRequest
    {
        public string Asset { get; set; } = "USDT";
        public string Network { get; set; } = "ERC20";
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string GasStrategy { get; set; } = "standard-to-fast";
        public int RequiredConfirmations { get; set; } = 12;
        public string CorrelationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
    }

    public class Erc20WithdrawalResponse
    {
        public bool Success { get; set; }
        public string? WithdrawalId { get; set; }
        public string? TxId { get; set; }
        public CryptoWithdrawalStatus Status { get; set; }
        public decimal? EstimatedGasUsd { get; set; }
        public decimal? ActualGasUsd { get; set; }
        public decimal? GasPriceGwei { get; set; }
        public int? GasLimit { get; set; }
        public int Confirmations { get; set; }
        public long? BlockNumber { get; set; }
        public string? BlockHash { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public DateTime? TxIdAssignedAt { get; set; }
        public DateTime? ConfirmedAt { get; set; }
        public string? RawResponse { get; set; }
    }

    public class Erc20AddressValidationResult
    {
        public bool IsValid { get; set; }
        public bool StartsWithOx { get; set; }
        public bool CorrectLength { get; set; }
        public bool ChecksumValid { get; set; }
        public string? NormalizedAddress { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class GasEstimateResult
    {
        public bool Success { get; set; }
        public decimal EstimatedGasUsd { get; set; }
        public decimal GasPriceGwei { get; set; }
        public int GasLimit { get; set; }
        public string GasTier { get; set; } = "standard";
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Compliance Models

    public class ComplianceCheckRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string WalletAddress { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public string? Memo { get; set; }
    }

    public class ComplianceCheckResult
    {
        public bool Passed { get; set; }
        public bool KycVerified { get; set; }
        public bool AmlCleared { get; set; }
        public bool SanctionsCleared { get; set; }
        public bool TravelRuleCompliant { get; set; }
        public bool WithinDailyLimit { get; set; }
        public bool WithinTransactionLimit { get; set; }
        public string? FailureReason { get; set; }
        public string? FailureCode { get; set; }
        public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    }

    #endregion

    #region KorePulse Event Models

    public static class TreasuryCryptoPulseEvents
    {
        public const string IntentCreated = "CryptoPurchase.IntentCreated";
        public const string Approved = "CryptoPurchase.Approved";
        public const string FedwireSubmitted = "CryptoPurchase.FedwireSubmitted";
        public const string FedwireAcked = "CryptoPurchase.FedwireAcked";
        public const string Settled = "CryptoPurchase.Settled";
        public const string Credited = "CryptoPurchase.Credited";
        public const string OrderFilled = "CryptoPurchase.OrderFilled";
        public const string WithdrawalTxId = "CryptoPurchase.WithdrawalTxId";
        public const string Completed = "CryptoPurchase.Completed";
        public const string Failed = "CryptoPurchase.Failed";
    }

    #endregion
}
