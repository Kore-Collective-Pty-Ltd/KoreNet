using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class AccountInformationRequest
    {
        [Required]
        public string ConsentId { get; set; } = string.Empty;

        public string? AccountId { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
    }

    public class PaymentInitiationRequest
    {
        [Required]
        public string ConsentId { get; set; } = string.Empty;

        [Required]
        public string DebtorAccountId { get; set; } = string.Empty;

        [Required]
        public string CreditorAccountId { get; set; } = string.Empty;

        [Required]
        [Range(0.01, (double)decimal.MaxValue)]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = string.Empty;

        public string? Reference { get; set; }
        public string? RemittanceInformation { get; set; }
        public DateTime? RequestedExecutionDate { get; set; }
    }

    public class ConsentAuthorizationRequest
    {
        [Required]
        public string ConsentId { get; set; } = string.Empty;

        [Required]
        public string UserId { get; set; } = string.Empty;

        public string? AuthenticationMethod { get; set; }
        public Dictionary<string, object>? AdditionalData { get; set; }
    }

    public class SettlementWebhookRequest
    {
        [Required]
        public string EventType { get; set; } = string.Empty;

        [Required]
        public string PaymentId { get; set; } = string.Empty;

        [Required]
        public string Status { get; set; } = string.Empty;

        public string? SettlementReference { get; set; }
        public DateTime Timestamp { get; set; }
        public string? Signature { get; set; }
        public Dictionary<string, object>? Data { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class BankAccount
    {
        public string AccountId { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string? Iban { get; set; }
        public string? SortCode { get; set; }
        public string? AccountNumber { get; set; }
        public decimal? AvailableBalance { get; set; }
        public decimal? BookedBalance { get; set; }
    }

    public class PaymentInitiationResult
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? SettlementReference { get; set; }
        public DateTime CreatedAt { get; set; }
        public string? AuthorizationUrl { get; set; }
    }

    public class PaymentStatus
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? SettlementStatus { get; set; }
        public DateTime LastUpdated { get; set; }
        public string? FailureReason { get; set; }
    }

    public class ConsentValidationResult
    {
        public bool IsValid { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ComplianceVersion { get; set; }
        public DateTime? ExpiresAt { get; set; }
    }

    public class ConsentAuthorizationResult
    {
        public string Status { get; set; } = string.Empty;
        public string? AuthorizationUrl { get; set; }
        public DateTime? ExpiresAt { get; set; }
    }

    public class RegionalComplianceInfo
    {
        public string Region { get; set; } = string.Empty;
        public string Standard { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public List<string> SupportedPaymentMethods { get; set; } = new();
        public List<string> RequiredScopes { get; set; } = new();
        public Dictionary<string, object> RegionalRequirements { get; set; } = new();
    }

    public class SettlementMessage
    {
        public string Type { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string? ConsentId { get; set; }
        public string? PaymentId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime Timestamp { get; set; }
        public object? Data { get; set; }
    }

    public class SettlementStatus
    {
        public string SettlementReference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
        public string? Region { get; set; }
    }

    public class TransactionHistory
    {
        public string AccountId { get; set; } = string.Empty;
        public List<Transaction> Transactions { get; set; } = new();
        public int TotalCount { get; set; }
    }

    public class Transaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime BookingDate { get; set; }
        public DateTime? ValueDate { get; set; }
        public string? Reference { get; set; }
        public string? RemittanceInformation { get; set; }
        public string TransactionType { get; set; } = string.Empty;
    }

    public class BalanceInformation
    {
        public string AccountId { get; set; } = string.Empty;
        public decimal AvailableBalance { get; set; }
        public decimal BookedBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
    }

    public class CallableVaultRequest
    {
        [Required]
        public string CustodianId { get; set; } = string.Empty;

        [Required]
        [Range(1000, (double)decimal.MaxValue)]
        public decimal VaultAmount { get; set; }

        public string? VaultPurpose { get; set; }
        public Dictionary<string, object>? AdditionalRequirements { get; set; }
    }

    public class CallableVault
    {
        public Guid VaultId { get; set; }
        public string OwnerId { get; set; } = string.Empty;
        public string CustodianId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public decimal InitialAmount { get; set; }
        public string CallableStatus { get; set; } = string.Empty;
        public Guid InsurancePolicyId { get; set; }
        public Guid SuretyBondId { get; set; }
        public DateTime CreatedAt { get; set; }
        public bool IsActive { get; set; }
    }

    public class VaultInsurancePolicy
    {
        public string PolicyId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal CoverageAmount { get; set; }
        public string PolicyType { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string Underwriter { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class SovereignSuretyBond
    {
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string CustodianId { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string BondType { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string NotarisedBy { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class ABSASovereignVault
    {
        public Guid VaultId { get; set; }
        public string CustodianId { get; set; } = string.Empty;
        public string VaultType { get; set; } = "perpetual_sovereign";
        public decimal VaultAmount { get; set; }
        public string BankName { get; set; } = "ABSA Bank Limited";
        public string SwiftCode { get; set; } = "ABSAZAJJ";
        public string Country { get; set; } = "South Africa";
        public string Currency { get; set; } = "ZAR";
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public string BondType { get; set; } = string.Empty;
        public string InsuranceType { get; set; } = string.Empty;
        public string KCSAReference { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    /// <summary>
    /// ABSA OpenBanking webhook payload for bank payment status updates.
    /// Received when ABSA sends payment callbacks (ACK, credit confirmation, etc.)
    /// </summary>
    public class AbsaOpenBankingWebhook
    {
        /// <summary>Event type: PAYMENT_ACK, PAYMENT_CREDITED, PAYMENT_FAILED, PAYMENT_REVERSED</summary>
        public string EventType { get; set; } = string.Empty;

        /// <summary>SWIFT UETR (Unique End-to-End Transaction Reference)</summary>
        public string Uetr { get; set; } = string.Empty;

        /// <summary>KoreNet KoreID for internal tracking</summary>
        public string? KoreId { get; set; }

        /// <summary>Bank's internal reference number</summary>
        public string? BankReference { get; set; }

        /// <summary>Payment status: PENDING, PROCESSING, CREDITED, FAILED, REVERSED</summary>
        public string Status { get; set; } = string.Empty;

        /// <summary>Transfer amount</summary>
        public decimal Amount { get; set; }

        /// <summary>Currency code (e.g., ZAR)</summary>
        public string Currency { get; set; } = string.Empty;

        /// <summary>Whether the credit has been confirmed by the receiving bank</summary>
        public bool CreditConfirmed { get; set; }

        /// <summary>Value date of the transfer</summary>
        public DateTime? ValueDate { get; set; }

        /// <summary>Beneficiary account number</summary>
        public string? BeneficiaryAccount { get; set; }

        /// <summary>Beneficiary name</summary>
        public string? BeneficiaryName { get; set; }

        /// <summary>Timestamp of the webhook event</summary>
        public DateTime Timestamp { get; set; }

        /// <summary>LICK signature for webhook validation</summary>
        public string? Signature { get; set; }

        /// <summary>Additional metadata from the bank</summary>
        public Dictionary<string, object>? Metadata { get; set; }
    }

    /// <summary>
    /// Result of processing an ABSA OpenBanking webhook
    /// </summary>
    public class AbsaWebhookResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string? Status { get; set; }
        public string? Message { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime ProcessedAt { get; set; }
    }

}
