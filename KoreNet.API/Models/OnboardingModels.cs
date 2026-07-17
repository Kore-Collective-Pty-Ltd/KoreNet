using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public enum AccountType
    {
        Corporate,
        Personal,
        PrivateBanking
    }

    public enum AccountLimitLevel
    {
        Level25 = 25,
        Level26 = 26,
        Level27 = 27,
        Level28 = 28
    }

    public class AccountRegistrationRequest
    {
        [Required]
        public AccountType AccountType { get; set; }

        [Required]
        public string EntityName { get; set; } = string.Empty;

        public string? TradingAs { get; set; }

        [Required]
        public string Email { get; set; } = string.Empty;

        public string? PhoneNumber { get; set; }

        [Required]
        public AddressDetails Address { get; set; } = new();

        public KYCDetails KYC { get; set; } = new();

        public AccountLimitLevel LimitLevel { get; set; } = AccountLimitLevel.Level25;

        public decimal? CreditLineAmount { get; set; }

        public string? CreditLineCurrency { get; set; } = "ZAR";

        public List<string> AuthorizedSigners { get; set; } = new();

        public int MultiSigThreshold { get; set; } = 2;

        public bool RequestPhysicalCard { get; set; }

        public string? CardDeliveryAddress { get; set; }

        public List<string> SupportedCurrencies { get; set; } = new() { "ZAR", "USD", "EUR" };

        public Dictionary<string, object>? AdditionalData { get; set; }
    }

    public class AddressDetails
    {
        [Required]
        public string Street { get; set; } = string.Empty;

        public string? Unit { get; set; }

        [Required]
        public string City { get; set; } = string.Empty;

        public string? Province { get; set; }

        [Required]
        public string PostalCode { get; set; } = string.Empty;

        [Required]
        public string Country { get; set; } = string.Empty;
    }

    public class KYCDetails
    {
        public string? IdentificationNumber { get; set; }

        public string? PassportNumber { get; set; }

        public DateTime? DateOfBirth { get; set; }

        public string? Nationality { get; set; }

        public string? RegistrationNumber { get; set; }

        public DateTime? DateOfIncorporation { get; set; }

        public string? TaxNumber { get; set; }

        public List<BeneficialOwnerInfo> BeneficialOwners { get; set; } = new();

        public List<DirectorInfo> Directors { get; set; } = new();

        public bool PoliticallyExposed { get; set; }

        public string? SourceOfFunds { get; set; }

        public string? BusinessPurpose { get; set; }
    }

    public class BeneficialOwnerInfo
    {
        public string FullName { get; set; } = string.Empty;
        public string IdentificationNumber { get; set; } = string.Empty;
        public double OwnershipPercentage { get; set; }
        public string Nationality { get; set; } = string.Empty;
        public DateTime DateOfBirth { get; set; }
        public bool PoliticallyExposed { get; set; }
    }

    public class DirectorInfo
    {
        public string FullName { get; set; } = string.Empty;
        public string IdentificationNumber { get; set; } = string.Empty;
        public string Nationality { get; set; } = string.Empty;
        public DateTime DateOfBirth { get; set; }
        public string Role { get; set; } = string.Empty;
    }

    public class AccountRegistrationResponse
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = "IVESZAJJ";
        public string BankName { get; set; } = "Investec Bank Limited";
        public string Status { get; set; } = string.Empty;
        public AccountLimitConfiguration LimitConfiguration { get; set; } = new();
        public CreditLineDetails? CreditLine { get; set; }
        public List<string> IssuedCards { get; set; } = new();
        public string? WelcomePackPath { get; set; }
        public DateTime CreatedAt { get; set; }
        public string? Error { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class AccountLimitConfiguration
    {
        public AccountLimitLevel Level { get; set; }
        public decimal DailyTransactionLimit { get; set; }
        public decimal MonthlyTransactionLimit { get; set; }
        public decimal PerTransactionLimit { get; set; }
        public decimal AnnualLimit { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public class CreditLineDetails
    {
        public string CreditLineId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public decimal InterestRate { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime ApprovedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    public class CardIssuanceRequest
    {
        [Required]
        public string AccountId { get; set; } = string.Empty;

        [Required]
        public string CardholderName { get; set; } = string.Empty;

        [Required]
        public string CardType { get; set; } = "Debit";

        [Required]
        public AddressDetails DeliveryAddress { get; set; } = new();

        public string? CardNetwork { get; set; } = "Visa";

        public Dictionary<string, object>? CardLimits { get; set; }
    }

    public class CardIssuanceResponse
    {
        public bool Success { get; set; }
        public string CardId { get; set; } = string.Empty;
        public string CardLast4 { get; set; } = string.Empty;
        public string CardNetwork { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime EstimatedDeliveryDate { get; set; }
        public string TrackingNumber { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class ULLBroadcastRequest
    {
        [Required]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        public string EntityType { get; set; } = string.Empty;

        [Required]
        public Dictionary<string, object> KYCData { get; set; } = new();

        public List<string> Recipients { get; set; } = new() 
        { 
            "KoreNetwork", 
            "KorePulse", 
            "KoreGuard", 
            "KoreRouter", 
            "KoreSettlement", 
            "BALKC" 
        };

        public string? IdempotencyKey { get; set; }
    }

    public class ULLBroadcastResponse
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public List<string> SuccessfulRecipients { get; set; } = new();
        public List<string> FailedRecipients { get; set; } = new();
        public string? BlockchainAnchorHash { get; set; }
        public string? Error { get; set; }
    }

    public class WelcomePackRequest
    {
        [Required]
        public string AccountId { get; set; } = string.Empty;

        [Required]
        public string EntityName { get; set; } = string.Empty;

        public string? TradingAs { get; set; }

        [Required]
        public AccountRegistrationResponse AccountDetails { get; set; } = new();

        public RelationshipManagerDetails? RelationshipManager { get; set; }

        public BankOfficerDetails? BankOfficer { get; set; }

        public List<string> RequiredDocuments { get; set; } = new();

        public List<string> TodoItems { get; set; } = new();
    }

    public class RelationshipManagerDetails
    {
        public string FullName { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public string Department { get; set; } = "Private Banking";
        public string? PhotoUrl { get; set; }
    }

    public class BankOfficerDetails
    {
        public string FullName { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public string Department { get; set; } = "Account Services";
        public string? PhotoUrl { get; set; }
    }

    public class WelcomePackResponse
    {
        public bool Success { get; set; }
        public string WelcomePackId { get; set; } = string.Empty;
        public List<GeneratedDocument> Documents { get; set; } = new();
        public string ConsolidatedPdfPath { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string? Error { get; set; }
    }

    public class GeneratedDocument
    {
        public string DocumentType { get; set; } = string.Empty;
        public string DocumentName { get; set; } = string.Empty;
        public string FilePath { get; set; } = string.Empty;
        public long FileSizeBytes { get; set; }
        public DateTime GeneratedAt { get; set; }
    }
}
