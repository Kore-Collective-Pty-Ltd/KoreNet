using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models.BankOnboarding
{
    public class BankOnboardingRequest
    {
        /// <summary>
        /// Optional stable application id (e.g. BANK-ONBOARD-SBZAZAJJ) to align institutional submit with enhanced orchestration.
        /// </summary>
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string InstitutionName { get; set; } = string.Empty;

        [MaxLength(64)]
        public string InstitutionType { get; set; } = string.Empty;

        [MaxLength(20)]
        public string SwiftBic { get; set; } = string.Empty;

        [MaxLength(64)]
        public string LegalEntityIdentifier { get; set; } = string.Empty;

        [MaxLength(128)]
        public string RegistrationNumber { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string JurisdictionCountry { get; set; } = string.Empty;

        [MaxLength(512)]
        public string HeadquartersAddress { get; set; } = string.Empty;

        [Required]
        [Url]
        [MaxLength(256)]
        public string Website { get; set; } = string.Empty;

        public RailsCapabilitiesDto? RailsCapabilities { get; set; }

        [Required]
        public ContactMatrixDto ContactMatrix { get; set; } = new();

        public ComplianceStackDto? ComplianceStack { get; set; }

        public string[] IpRanges { get; set; } = Array.Empty<string>();

        public string[] RequestedModules { get; set; } = Array.Empty<string>();

        [Required]
        [MaxLength(256)]
        [EmailAddress]
        public string SubmittedByEmail { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string SubmittedByName { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        public long Timestamp { get; set; }

        [Required]
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;
    }

    public class RailsCapabilitiesDto
    {
        public bool Swift { get; set; }
        public bool Fedwire { get; set; }
        public bool Sepa { get; set; }
        public bool Ach { get; set; }
        public bool Blockchain { get; set; }
        public bool RealTimeGross { get; set; }
        public string[] SupportedCurrencies { get; set; } = Array.Empty<string>();
    }

    public class ContactMatrixDto
    {
        [Required]
        [MaxLength(256)]
        public string PrimaryContactName { get; set; } = string.Empty;

        [Required]
        [EmailAddress]
        [MaxLength(256)]
        public string PrimaryContactEmail { get; set; } = string.Empty;

        [MaxLength(32)]
        public string PrimaryContactPhone { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ComplianceOfficerName { get; set; } = string.Empty;

        [EmailAddress]
        [MaxLength(256)]
        public string ComplianceOfficerEmail { get; set; } = string.Empty;

        [MaxLength(256)]
        public string TechnicalContactName { get; set; } = string.Empty;

        [EmailAddress]
        [MaxLength(256)]
        public string TechnicalContactEmail { get; set; } = string.Empty;
    }

    public class ComplianceStackDto
    {
        public bool KycAml { get; set; }
        public bool FatfCompliant { get; set; }
        public bool BaselIii { get; set; }
        public bool PciDss { get; set; }
        public bool Gdpr { get; set; }
        public string[] Licenses { get; set; } = Array.Empty<string>();
        public string[] Regulators { get; set; } = Array.Empty<string>();
    }

    public class BankOnboardingResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string TrackingUrl { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public ValidationSummaryDto? ValidationSummary { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ValidationSummaryDto
    {
        public string OverallResult { get; set; } = string.Empty;
        public ValidationCheckDto[] Checks { get; set; } = Array.Empty<ValidationCheckDto>();
        public decimal RiskScore { get; set; }
    }

    public class ValidationCheckDto
    {
        public string CheckName { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }

    public class BankApplicationStatusResponse
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
        public string ValidationResult { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
    }

    public class AdminApplicationListResponse
    {
        public BankApplicationSummaryDto[] Applications { get; set; } = Array.Empty<BankApplicationSummaryDto>();
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
    }

    public class BankApplicationSummaryDto
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string InstitutionType { get; set; } = string.Empty;
        public string JurisdictionCountry { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public string ValidationResult { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public string SubmittedByEmail { get; set; } = string.Empty;
    }

    public class AdminApplicationDetailResponse
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string InstitutionType { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string LegalEntityIdentifier { get; set; } = string.Empty;
        public string RegistrationNumber { get; set; } = string.Empty;
        public string JurisdictionCountry { get; set; } = string.Empty;
        public string HeadquartersAddress { get; set; } = string.Empty;
        public string Website { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public string ValidationResult { get; set; } = string.Empty;
        public string ValidationDetails { get; set; } = string.Empty;
        public string RailsCapabilities { get; set; } = string.Empty;
        public string ContactMatrix { get; set; } = string.Empty;
        public string ComplianceStack { get; set; } = string.Empty;
        public string IpRanges { get; set; } = string.Empty;
        public string RequestedModules { get; set; } = string.Empty;
        public string SubmittedByEmail { get; set; } = string.Empty;
        public string SubmittedByName { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
        public string ReviewedBy { get; set; } = string.Empty;
        public string ReviewNotes { get; set; } = string.Empty;
        public DocumentSummaryDto[] Documents { get; set; } = Array.Empty<DocumentSummaryDto>();
        public AuditEventDto[] AuditTrail { get; set; } = Array.Empty<AuditEventDto>();
    }

    public class DocumentSummaryDto
    {
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ContentType { get; set; } = string.Empty;
        public long FileSizeBytes { get; set; }
        public string ScanStatus { get; set; } = string.Empty;
        public string DocumentType { get; set; } = string.Empty;
        public DateTime UploadedAt { get; set; }
    }

    public class AuditEventDto
    {
        public string EventType { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string EventData { get; set; } = string.Empty;
        public DateTime OccurredAt { get; set; }
    }

    public class AdminReviewRequest
    {
        [Required]
        public string Action { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Notes { get; set; } = string.Empty;
    }

    public class DocumentUploadResponse
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }
}
