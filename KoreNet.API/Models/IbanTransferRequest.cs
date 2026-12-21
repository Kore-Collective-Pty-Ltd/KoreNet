using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class IbanTransferRequest
    {
        [Required]
        public string FromVaultId { get; set; } = string.Empty;

        [Required]
        [RegularExpression(@"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$", ErrorMessage = "Invalid IBAN format")]
        public string BeneficiaryIban { get; set; } = string.Empty;

        [Required]
        [RegularExpression(@"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", ErrorMessage = "Invalid BIC/SWIFT code")]
        public string BeneficiaryBic { get; set; } = string.Empty;

        [Required]
        public string BeneficiaryName { get; set; } = string.Empty;

        public string? BeneficiaryAddress { get; set; }

        [Required]
        [Range(0.01, double.MaxValue, ErrorMessage = "Amount must be greater than 0")]
        public decimal Amount { get; set; }

        [Required]
        [RegularExpression(@"^(EUR|USD|GBP|CHF|SEK|NOK|DKK|PLN|CZK|HUF)$", ErrorMessage = "Unsupported currency for IBAN transfer")]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [MaxLength(140)]
        public string Reference { get; set; } = string.Empty;

        public string? EndToEndId { get; set; }

        public string? PurposeCode { get; set; }

        public string? CategoryPurpose { get; set; }

        public bool UrgentPayment { get; set; } = false;

        public bool FlashSettle { get; set; } = false;

        public string? IntermediaryBic { get; set; }

        public string? IntermediaryName { get; set; }

        [Required]
        public List<string> Signers { get; set; } = new();

        public bool ApprovedExecution { get; set; } = false;

        public bool GenerateMt103 { get; set; } = true;

        public bool GeneratePain001 { get; set; } = false;

        public bool BypassIbanValidation { get; set; } = false;

        public string? IdempotencyKey { get; set; }

        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class IbanTransferResponse
    {
        public bool Success { get; set; }
        public string? TransferId { get; set; }
        public string? Uetr { get; set; }
        public string? MessageId { get; set; }
        public string? InstructionId { get; set; }
        public string? EndToEndId { get; set; }
        public string? Mt103Reference { get; set; }
        public string? Pain001Reference { get; set; }
        public string? Status { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
        public string? PdfPath { get; set; }
        public DateTime? EstimatedSettlement { get; set; }
        public string? SettlementRail { get; set; }
        public Dictionary<string, object>? ComplianceChecks { get; set; }
    }

    public class IbanValidationRequest
    {
        [Required]
        [RegularExpression(@"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$")]
        public string Iban { get; set; } = string.Empty;
    }

    public class IbanValidationResponse
    {
        public bool IsValid { get; set; }
        public string? CountryCode { get; set; }
        public string? CheckDigits { get; set; }
        public string? Bban { get; set; }
        public string? BankCode { get; set; }
        public string? BranchCode { get; set; }
        public string? AccountNumber { get; set; }
        public string? BankName { get; set; }
        public string? Country { get; set; }
        public bool SupportsSepa { get; set; }
        public bool SupportsInstantPayments { get; set; }
        public string? Error { get; set; }
    }

    public class BicValidationRequest
    {
        [Required]
        [RegularExpression(@"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")]
        public string Bic { get; set; } = string.Empty;
    }

    public class BicValidationResponse
    {
        public bool IsValid { get; set; }
        public string? BankCode { get; set; }
        public string? CountryCode { get; set; }
        public string? LocationCode { get; set; }
        public string? BranchCode { get; set; }
        public string? BankName { get; set; }
        public string? City { get; set; }
        public string? Country { get; set; }
        public bool SupportsSwift { get; set; }
        public bool SupportsSepa { get; set; }
        public string? Error { get; set; }
    }
}
