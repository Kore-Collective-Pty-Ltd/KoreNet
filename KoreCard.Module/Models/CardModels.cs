using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace KoreCard.Module.Models
{
    public enum CardNetwork
    {
        Visa,
        Mastercard,
        UnionPay,
        Amex,
        Discover
    }

    public enum CardType
    {
        Virtual,
        Physical,
        Both
    }

    public enum CardStatus
    {
        Active,
        Suspended,
        BlockedPermanent,
        Hotlisted,
        Pending,
        Expired
    }

    public enum TransactionStatus
    {
        Pending,
        Approved,
        Declined,
        Reversed,
        Settled,
        Failed
    }

    public class CreateCardProductRequest
    {
        [Required]
        public string BinRange { get; set; } = string.Empty;

        [Required]
        public CardNetwork Network { get; set; }

        [Required]
        public CardType Type { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        public bool MultiCurrencyEnabled { get; set; }

        public string ProductName { get; set; } = string.Empty;

        public Dictionary<string, object> ProductConfig { get; set; } = new();
    }

    public class IssueVirtualCardRequest
    {
        [Required]
        public string ProductId { get; set; } = string.Empty;

        [Required]
        public string HolderKoreId { get; set; } = string.Empty;

        public string InitialFundingSource { get; set; } = "wallet";

        public decimal? SpendingLimit { get; set; }

        public string Currency { get; set; } = "USD";
        
        /// <summary>
        /// Optional: Specify the card network (Visa, Mastercard, etc.). Defaults to Visa if not specified.
        /// </summary>
        public CardNetwork? Network { get; set; }
        
        /// <summary>
        /// Optional: Cardholder name for the card
        /// </summary>
        public string? CardholderName { get; set; }
        
        /// <summary>
        /// Optional: Initial balance to load on the card
        /// </summary>
        public decimal? InitialBalance { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class IssuePhysicalCardRequest
    {
        [Required]
        public string ProductId { get; set; } = string.Empty;

        [Required]
        public string HolderKoreId { get; set; } = string.Empty;

        [Required]
        public ShippingAddress ShippingAddress { get; set; } = new();

        public string Currency { get; set; } = "USD";
        
        /// <summary>
        /// Optional: Specify the card network (Visa, Mastercard, etc.). Defaults to Mastercard if not specified.
        /// </summary>
        public CardNetwork? Network { get; set; }
        
        /// <summary>
        /// Optional: Cardholder name to emboss on the card
        /// </summary>
        public string? CardholderName { get; set; }
        
        /// <summary>
        /// Optional: Initial balance to load on the card
        /// </summary>
        public decimal? InitialBalance { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ShippingAddress
    {
        [Required]
        public string Line1 { get; set; } = string.Empty;

        public string? Line2 { get; set; }

        [Required]
        public string City { get; set; } = string.Empty;

        [Required]
        public string State { get; set; } = string.Empty;

        [Required]
        public string PostalCode { get; set; } = string.Empty;

        [Required]
        public string Country { get; set; } = string.Empty;
    }

    public class ActivateCardRequest
    {
        [Required]
        public string CardKoreId { get; set; } = string.Empty;

        public string? ActivationCode { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class UpdateCardStatusRequest
    {
        [Required]
        public CardStatus Status { get; set; }

        public string? Reason { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ReplaceCardRequest
    {
        [Required]
        public string CardKoreId { get; set; } = string.Empty;

        [Required]
        public string Reason { get; set; } = string.Empty;

        public ShippingAddress? NewShippingAddress { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class SetPinRequest
    {
        [Required]
        public string Action { get; set; } = "set";

        [Required]
        public string EncryptedPinBlock { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CardControlsRequest
    {
        public VelocityLimits? VelocityLimits { get; set; }

        public GeoBlocking? GeoBlocking { get; set; }

        public MerchantCategoryBlocking? MerchantCategoryBlocking { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class VelocityLimits
    {
        public decimal? DailySpend { get; set; }

        public decimal? TransactionSpend { get; set; }

        public decimal? AtmWithdrawal { get; set; }

        public int? DailyTransactionCount { get; set; }

        public int? MonthlyTransactionCount { get; set; }
    }

    public class GeoBlocking
    {
        public List<string> AllowedCountries { get; set; } = new();

        public List<string> BlockedCountries { get; set; } = new();
    }

    public class MerchantCategoryBlocking
    {
        public List<string> BlockedMccs { get; set; } = new();

        public List<string> AllowedMccs { get; set; } = new();
    }

    public class ProvisionTokenRequest
    {
        [Required]
        public string CardKoreId { get; set; } = string.Empty;

        [Required]
        public string DeviceType { get; set; } = "apple_pay";

        public string? CertificateFingerprint { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AuthorizationRequest
    {
        [Required]
        public string Pan { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        public string? MerchantId { get; set; }

        public string? MerchantCategoryCode { get; set; }

        public string? PosEntryMode { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AuthorizationResponse
    {
        public bool Success { get; set; }

        public string TransactionKoreId { get; set; } = string.Empty;

        public string ApprovalCode { get; set; } = string.Empty;

        public string ResponseCode { get; set; } = string.Empty;

        public decimal RemainingBalance { get; set; }

        public string Message { get; set; } = string.Empty;

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class CaptureAuthorizationRequest
    {
        [Required]
        public decimal FinalAmount { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class RefundRequest
    {
        [Required]
        public decimal Amount { get; set; }

        public string? Reason { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class DisputeRequest
    {
        [Required]
        public string TransactionKoreId { get; set; } = string.Empty;

        [Required]
        public string ReasonCode { get; set; } = string.Empty;

        public List<string> Documentation { get; set; } = new();

        public string? Description { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class LoadAccountRequest
    {
        [Required]
        public string AccountKoreId { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        [Required]
        public string FundingSource { get; set; } = "bank_account";

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class UnloadAccountRequest
    {
        [Required]
        public string AccountKoreId { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        [Required]
        public string DestinationAccount { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class KycCheckRequest
    {
        [Required]
        public Dictionary<string, object> CustomerData { get; set; } = new();

        public List<KycDocument> Documents { get; set; } = new();

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class KycDocument
    {
        [Required]
        public string Type { get; set; } = string.Empty;

        [Required]
        public string DocumentUrl { get; set; } = string.Empty;

        public string? DocumentNumber { get; set; }

        public DateTime? ExpiryDate { get; set; }
    }

    public class AmlScreeningRequest
    {
        [Required]
        public string CustomerKoreId { get; set; } = string.Empty;

        [Required]
        public Dictionary<string, object> CustomerData { get; set; } = new();

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class FreezeCardRequest
    {
        public string? Reason { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class SpendLimitsRequest
    {
        public decimal? DailyLimit { get; set; }

        public decimal? WeeklyLimit { get; set; }

        public decimal? MonthlyLimit { get; set; }

        public decimal? PerTransactionLimit { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ChannelControlsRequest
    {
        public bool Ecommerce { get; set; } = true;

        public bool Atm { get; set; } = true;

        public bool Pos { get; set; } = true;

        public bool Contactless { get; set; } = true;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CreateOneTimeCardRequest
    {
        [Required]
        public string HolderKoreId { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        public string? MerchantRestriction { get; set; }

        public int ExpiryHours { get; set; } = 24;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PairExternalCardRequest
    {
        [Required]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        public string CardNumber { get; set; } = string.Empty;

        [Required]
        public string ExpiryDate { get; set; } = string.Empty;

        [Required]
        public string Cvv { get; set; } = string.Empty;

        [Required]
        public string CardholderName { get; set; } = string.Empty;

        [Required]
        public string Provider { get; set; } = string.Empty;

        public string? CardholderEmail { get; set; }

        public string? BankAccount { get; set; }

        public string? BranchCode { get; set; }

        public bool? IsPrimaryFunding { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class Configure3DSecureRequest
    {
        [Required]
        public bool Enabled { get; set; } = true;

        [Required]
        public string OtpDeliveryMethod { get; set; } = "email";

        public string? OtpEmail { get; set; }

        public string? OtpPhone { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class RegisterFundingSourceRequest
    {
        [Required]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        public bool IsPrimaryFunding { get; set; } = true;

        public bool EnableAutoTopUp { get; set; } = false;

        public decimal? AutoTopUpThreshold { get; set; }

        public decimal? AutoTopUpAmount { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CardProduct
    {
        public string ProductKoreId { get; set; } = string.Empty;

        public string BinRange { get; set; } = string.Empty;

        public CardNetwork Network { get; set; }

        public CardType Type { get; set; }

        public string Currency { get; set; } = "USD";

        public bool MultiCurrencyEnabled { get; set; }

        public string ProductName { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; }

        public Dictionary<string, object> ProductConfig { get; set; } = new();
    }

    public class Card
    {
        public string CardKoreId { get; set; } = string.Empty;

        public string ProductKoreId { get; set; } = string.Empty;

        public string HolderKoreId { get; set; } = string.Empty;

        public CardType Type { get; set; }

        public CardNetwork Network { get; set; }

        public CardStatus Status { get; set; }

        public string Last4 { get; set; } = string.Empty;

        public string ExpiryMonth { get; set; } = string.Empty;

        public string ExpiryYear { get; set; } = string.Empty;

        public decimal Balance { get; set; }

        public string Currency { get; set; } = "USD";

        public DateTime CreatedAt { get; set; }

        public DateTime? ActivatedAt { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class CardTransaction
    {
        public string TransactionKoreId { get; set; } = string.Empty;

        public string CardKoreId { get; set; } = string.Empty;

        public decimal Amount { get; set; }

        public string Currency { get; set; } = "USD";

        public TransactionStatus Status { get; set; }

        public string? MerchantName { get; set; }

        public string? MerchantCategoryCode { get; set; }

        public DateTime CreatedAt { get; set; }

        public DateTime? SettledAt { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class GlobalResyncRequest
    {
        public bool DryRun { get; set; } = false;
        public string? VaultId { get; set; }
        public DateTime? UpdatedSince { get; set; }
        public int? Limit { get; set; } = 1000;
    }

    public class GlobalResyncResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public TimeSpan TotalDuration { get; set; }
        public bool DryRun { get; set; }
        public string? VaultIdFilter { get; set; }
        public List<CardResyncDetail> CardsProcessed { get; set; } = new List<CardResyncDetail>();
        public int PairingsCreated { get; set; }
        public int PairingsNormalized { get; set; }
        public int PairingsReactivated { get; set; }
        public int SyncFlagsFixed { get; set; }
        public int ErrorCount { get; set; }
    }

    public class CardResyncDetail
    {
        public string CardId { get; set; } = string.Empty;
        public string CardLast4 { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
        public List<string> ActionsPerformed { get; set; } = new List<string>();
    }

    public class ForceReleaseLoadsRequest
    {
        public bool DryRun { get; set; } = false;
        public string? VaultId { get; set; }
        public DateTime? Since { get; set; }
        public int? Limit { get; set; } = 1000;
    }

    public class ForceReleaseLoadsResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public TimeSpan TotalDuration { get; set; }
        public bool DryRun { get; set; }
        public string? VaultIdFilter { get; set; }
        public List<LoadReleaseDetail> LoadsProcessed { get; set; } = new List<LoadReleaseDetail>();
        public int LoadsReleased { get; set; }
        public int BalancesAdjusted { get; set; }
        public int ErrorCount { get; set; }
    }

    public class LoadReleaseDetail
    {
        public string TransactionId { get; set; } = string.Empty;
        public string CardId { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? OriginalStatus { get; set; }
        public string? OriginalSettlementStatus { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
        public List<string> ActionsPerformed { get; set; } = new List<string>();
    }

    // Card Load Models
    public class CreateCardLoadRequest
    {
        public string CardId { get; set; }
        public string VaultId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string IdempotencyKey { get; set; }
    }

    public class CardLoadResult
    {
        public bool Success { get; set; }
        public string Error { get; set; }
        public string LoadId { get; set; }
        public string CardId { get; set; }
        public string VaultId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public decimal? NewBalance { get; set; }
    }

    // Issuer Registration Models
    public class RegisterCardWithIssuerRequest
    {
        public string CardId { get; set; }
        public string IssuerName { get; set; }
        public string VaultId { get; set; }
    }

    public class IssuerRegistrationResult
    {
        public bool Success { get; set; }
        public string Error { get; set; }
        public string CardId { get; set; }
        public string RegistrationId { get; set; }
        public string IssuerName { get; set; }
        public string VaultId { get; set; }
        public string LickSignature { get; set; }
        public DateTime RegisteredAt { get; set; }
        public string Status { get; set; }
    }

    // ULL Broadcast Models
    public class UllBroadcastRequest
    {
        public string CardId { get; set; }
        public decimal LoadAmount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public class UllBroadcastResult
    {
        public bool Success { get; set; }
        public string Error { get; set; }
        public string CardId { get; set; }
        public string VaultId { get; set; }
        public string BroadcastId { get; set; }
        public DateTime BroadcastAt { get; set; }
        public string[] Networks { get; set; }
    }

    // Ledger Sync Models
    public class LedgerSyncRequest
    {
        public string CardId { get; set; }
    }

    public class LedgerSyncResult
    {
        public bool Success { get; set; }
        public string Error { get; set; }
        public string CardId { get; set; }
        public string VaultId { get; set; }
        public List<string> SyncOperations { get; set; }
        public DateTime SyncedAt { get; set; }
        public bool LedgerSyncEnabled { get; set; }
        public bool BalanceSyncEnabled { get; set; }
    }
}
