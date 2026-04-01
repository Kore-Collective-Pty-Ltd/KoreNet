using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class ComprehensiveBankStatementRequest
    {
        [Required]
        public string AccountId { get; set; } = string.Empty;

        public string? ConsentId { get; set; }

        public string? AccountHolder { get; set; }

        public string? AccountNumber { get; set; }

        public string? BranchCode { get; set; }

        public string? SwiftCode { get; set; }

        public string? BankName { get; set; }

        public int PeriodDays { get; set; } = 90;

        public DateTime? FromDate { get; set; }

        public DateTime? ToDate { get; set; }

        public string? Currency { get; set; }

        public bool IncludeAllLickVariants { get; set; } = true;

        public bool IncludeAllUvVariants { get; set; } = true;

        public bool IncludeOmniVision { get; set; } = true;

        public bool IncludeBranding { get; set; } = true;

        public bool IncludeQuantumHandshake { get; set; } = true;
    }

    public class ComprehensiveBankStatement
    {
        public string StatementId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string GeneratedBy { get; set; } = "KoreNet Open Banking Engine v77.7.7";

        public BankStatementAccountInfo Account { get; set; } = new();
        public BankStatementPeriod Period { get; set; } = new();
        public BankStatementBalanceSummary BalanceSummary { get; set; } = new();
        public List<BankStatementTransaction> Transactions { get; set; } = new();
        public BankStatementTransactionSummary TransactionSummary { get; set; } = new();

        public LickAuthenticationBlock LickAuthentication { get; set; } = new();
        public UvAuthenticationBlock UvAuthentication { get; set; } = new();
        public OmniVisionBlock OmniVision { get; set; } = new();
        public ExtendedAuthenticationBlock ExtendedAuthentication { get; set; } = new();
        public QuantumHandshakeBlock QuantumHandshake { get; set; } = new();

        public BankStatementBranding Branding { get; set; } = new();
        public BankStatementCompliance Compliance { get; set; } = new();
        public BankStatementAuditTrail AuditTrail { get; set; } = new();
    }

    public class BankStatementAccountInfo
    {
        public string AccountId { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string? Iban { get; set; }
        public string? SortCode { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
    }

    public class BankStatementPeriod
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public int TotalDays { get; set; }
        public string PeriodDescription { get; set; } = string.Empty;
    }

    public class BankStatementBalanceSummary
    {
        public decimal OpeningBalance { get; set; }
        public decimal ClosingBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal BookedBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime OpeningBalanceDate { get; set; }
        public DateTime ClosingBalanceDate { get; set; }
    }

    public class BankStatementTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreTransactionId { get; set; } = string.Empty;
        public DateTime BookingDate { get; set; }
        public DateTime? ValueDate { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string CreditDebitIndicator { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Reference { get; set; }
        public string? RemittanceInformation { get; set; }
        public string? CounterpartyName { get; set; }
        public string? CounterpartyAccount { get; set; }
        public string? CounterpartyBank { get; set; }
        public string? CounterpartySwift { get; set; }
        public string? Uetr { get; set; }
        public string? Pid { get; set; }
        public decimal RunningBalance { get; set; }
        public string? MerchantCategoryCode { get; set; }
        public string? TransactionCategory { get; set; }
    }

    public class BankStatementTransactionSummary
    {
        public int TotalTransactions { get; set; }
        public int TotalCredits { get; set; }
        public int TotalDebits { get; set; }
        public decimal TotalCreditAmount { get; set; }
        public decimal TotalDebitAmount { get; set; }
        public decimal NetAmount { get; set; }
        public decimal LargestCredit { get; set; }
        public decimal LargestDebit { get; set; }
        public decimal AverageTransactionAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class LickAuthenticationBlock
    {
        public bool Enabled { get; set; }
        public DateTime Timestamp { get; set; }
        public string Nonce { get; set; } = string.Empty;
        public List<LickVariantSignature> Variants { get; set; } = new();
        public string MasterSignature { get; set; } = string.Empty;
        public string AuthenticationStatus { get; set; } = string.Empty;
        public int TotalVariantsAuthenticated { get; set; }
    }

    public class LickVariantSignature
    {
        public string VariantName { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public int Level { get; set; }
        public string Description { get; set; } = string.Empty;
        public bool Validated { get; set; }
        public DateTime ValidatedAt { get; set; }
    }

    public class UvAuthenticationBlock
    {
        public bool Enabled { get; set; }
        public DateTime Timestamp { get; set; }
        public List<UvVariantToken> Variants { get; set; } = new();
        public string Scope { get; set; } = string.Empty;
        public string AccessLevel { get; set; } = string.Empty;
        public int TotalVariantsAuthenticated { get; set; }
    }

    public class UvVariantToken
    {
        public string VariantName { get; set; } = string.Empty;
        public string Token { get; set; } = string.Empty;
        public string Scope { get; set; } = string.Empty;
        public string Level { get; set; } = string.Empty;
        public bool Validated { get; set; }
        public DateTime ValidatedAt { get; set; }
    }

    public class OmniVisionBlock
    {
        public bool Enabled { get; set; }
        public DateTime Timestamp { get; set; }
        public string Token { get; set; } = string.Empty;
        public string Scope { get; set; } = string.Empty;
        public string Level { get; set; } = string.Empty;
        public string AccessType { get; set; } = string.Empty;
        public List<OmniVisionVariant> Variants { get; set; } = new();
        public bool Validated { get; set; }
    }

    public class OmniVisionVariant
    {
        public string Name { get; set; } = string.Empty;
        public string Token { get; set; } = string.Empty;
        public string Scope { get; set; } = string.Empty;
        public bool Active { get; set; }
    }

    public class ExtendedAuthenticationBlock
    {
        public bool Enabled { get; set; }
        public DateTime Timestamp { get; set; }
        public List<ExtendedAuthVariant> Variants { get; set; } = new();
        public int TotalVariants { get; set; }
        public string OverallStatus { get; set; } = string.Empty;
    }

    public class ExtendedAuthVariant
    {
        public string Name { get; set; } = string.Empty;
        public string Token { get; set; } = string.Empty;
        public string Level { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public bool Validated { get; set; }
        public DateTime ValidatedAt { get; set; }
    }

    public class BankStatementBranding
    {
        public string EntityName { get; set; } = "Kore Collective (Pty) Ltd";
        public string RegistrationNumber { get; set; } = "2020/118214/07";
        public string Platform { get; set; } = "KoreNet Open Banking Platform";
        public string Version { get; set; } = "77.7.7";
        public string BankBranding { get; set; } = string.Empty;
        public string StatementTitle { get; set; } = "Comprehensive Bank Statement";
        public string ConfidentialityNotice { get; set; } = "CONFIDENTIAL - This bank statement is generated via KoreNet Open Banking with sovereign-grade LICK authentication. Unauthorized access or distribution is strictly prohibited.";
        public List<string> LickVariantBadges { get; set; } = new();
        public List<string> UvVariantBadges { get; set; } = new();
        public List<string> ExtendedAuthBadges { get; set; } = new();
        public string DigitalSignature { get; set; } = string.Empty;
        public string BlockchainAnchor { get; set; } = string.Empty;
    }

    public class BankStatementCompliance
    {
        public string ComplianceCertificateNumber { get; set; } = string.Empty;
        public string KycStatus { get; set; } = string.Empty;
        public string AmlStatus { get; set; } = string.Empty;
        public string FatfCompliance { get; set; } = string.Empty;
        public string SarbCompliance { get; set; } = string.Empty;
        public string BaselIiiCompliance { get; set; } = string.Empty;
        public string DataProtection { get; set; } = string.Empty;
        public DateTime CertifiedAt { get; set; }
        public string CertifiedBy { get; set; } = string.Empty;
    }

    public class BankStatementAuditTrail
    {
        public string AuditId { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public string SentinelTrace { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public List<string> AuthenticationVariantsUsed { get; set; } = new();
        public string BlockchainAnchorHash { get; set; } = string.Empty;
        public int RetentionDays { get; set; } = 2555;
    }

    public class QuantumHandshakeBlock
    {
        public bool Enabled { get; set; }
        public DateTime Timestamp { get; set; }
        public string HandshakeId { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public int KeyStrength { get; set; }
        public string SharedSecretHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime ValidUntil { get; set; }
        public List<QuantumHandshakeSession> Sessions { get; set; } = new();
    }

    public class QuantumHandshakeSession
    {
        public string SessionId { get; set; } = string.Empty;
        public string SourceNode { get; set; } = string.Empty;
        public string TargetNode { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
    }
}
