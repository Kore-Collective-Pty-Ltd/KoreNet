using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    [Table("cis_records")]
    public class CISRecord
    {
        [Key]
        [MaxLength(50)]
        [Column("registration_number")]
        public string RegistrationNumber { get; set; }

        [Required]
        [MaxLength(200)]
        [Column("corporation_name")]
        public string CorporationName { get; set; }

        [Column("date_of_incorporation")]
        public DateTime DateOfIncorporation { get; set; }

        [MaxLength(100)]
        [Column("incorporated_city")]
        public string IncorporatedCity { get; set; }

        [MaxLength(100)]
        [Column("incorporated_state")]
        public string IncorporatedState { get; set; }

        [MaxLength(100)]
        [Column("incorporated_country")]
        public string IncorporatedCountry { get; set; }

        [MaxLength(500)]
        [Column("registered_address")]
        public string RegisteredAddress { get; set; }

        [MaxLength(500)]
        [Column("mailing_address")]
        public string MailingAddress { get; set; }

        [MaxLength(200)]
        [Column("bank_name")]
        public string BankName { get; set; }

        [MaxLength(200)]
        [Column("bank_address")]
        public string BankAddress { get; set; }

        [MaxLength(50)]
        [Column("swift_code")]
        public string SwiftCode { get; set; }

        [MaxLength(200)]
        [Column("account_name")]
        public string AccountName { get; set; }

        [MaxLength(100)]
        [Column("local_bank_id")]
        public string LocalBankId { get; set; }

        [MaxLength(200)]
        [Column("bank_officer")]
        public string BankOfficer { get; set; }

        [Column("bank_notes")]
        public string BankNotes { get; set; }

        [Column("certification_date")]
        public DateTime CertificationDate { get; set; }

        [MaxLength(200)]
        [Column("certifying_officer")]
        public string CertifyingOfficer { get; set; }

        [Column("kyc_verified")]
        public bool KYCVerified { get; set; }

        [Column("aml_cleared")]
        public bool AMLCleared { get; set; }

        [MaxLength(50)]
        [Column("risk_level")]
        public string RiskLevel { get; set; }

        [Column("last_verification_date")]
        public DateTime? LastVerificationDate { get; set; }

        [MaxLength(200)]
        [Column("verification_officer")]
        public string VerificationOfficer { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("cis_officers")]
    public class CISOfficerRecord
    {
        [Key]
        [Column("id")]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [MaxLength(50)]
        [Column("registration_number")]
        public string RegistrationNumber { get; set; }

        [MaxLength(100)]
        [Column("first_name")]
        public string FirstName { get; set; }

        [MaxLength(100)]
        [Column("middle_name")]
        public string MiddleName { get; set; }

        [MaxLength(100)]
        [Column("last_name")]
        public string LastName { get; set; }

        [MaxLength(200)]
        [Column("title")]
        public string Title { get; set; }

        [MaxLength(50)]
        [Column("officer_type")]
        public string OfficerType { get; set; }

        [MaxLength(20)]
        [Column("gender")]
        public string Gender { get; set; }

        [Column("date_of_birth")]
        public DateTime? DateOfBirth { get; set; }

        [MaxLength(50)]
        [Column("social_security_number")]
        public string SocialSecurityNumber { get; set; }

        [MaxLength(100)]
        [Column("country_of_citizenship")]
        public string CountryOfCitizenship { get; set; }

        [MaxLength(200)]
        [Column("languages")]
        public string Languages { get; set; }

        [MaxLength(50)]
        [Column("passport_number")]
        public string PassportNumber { get; set; }

        [Column("passport_date_of_issue")]
        public DateTime? PassportDateOfIssue { get; set; }

        [Column("passport_date_of_expiry")]
        public DateTime? PassportDateOfExpiry { get; set; }

        [MaxLength(100)]
        [Column("passport_issuing_authority")]
        public string PassportIssuingAuthority { get; set; }

        [MaxLength(500)]
        [Column("home_address")]
        public string HomeAddress { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("RegistrationNumber")]
        public CISRecord CISRecord { get; set; }
    }

    [Table("cis_documents")]
    public class CISDocumentRecord
    {
        [Key]
        [Column("id")]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [MaxLength(50)]
        [Column("registration_number")]
        public string RegistrationNumber { get; set; }

        [Required]
        [MaxLength(100)]
        [Column("document_type")]
        public string DocumentType { get; set; }

        [Required]
        [MaxLength(500)]
        [Column("document_path")]
        public string DocumentPath { get; set; }

        [MaxLength(200)]
        [Column("document_name")]
        public string DocumentName { get; set; }

        [MaxLength(100)]
        [Column("document_category")]
        public string DocumentCategory { get; set; }

        [Column("upload_date")]
        public DateTime UploadDate { get; set; } = DateTime.UtcNow;

        [MaxLength(200)]
        [Column("uploaded_by")]
        public string UploadedBy { get; set; }

        [Column("verified")]
        public bool Verified { get; set; }

        [Column("verification_date")]
        public DateTime? VerificationDate { get; set; }

        [MaxLength(200)]
        [Column("verified_by")]
        public string VerifiedBy { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("RegistrationNumber")]
        public CISRecord CISRecord { get; set; }
    }

    [Table("cis_biometrics")]
    public class CISBiometricRecord
    {
        [Key]
        [Column("id")]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Required]
        [MaxLength(50)]
        [Column("registration_number")]
        public string RegistrationNumber { get; set; }

        [MaxLength(50)]
        [Column("passport_number")]
        public string PassportNumber { get; set; }

        [MaxLength(50)]
        [Column("social_security_number")]
        public string SocialSecurityNumber { get; set; }

        [Required]
        [MaxLength(100)]
        [Column("biometric_type")]
        public string BiometricType { get; set; }

        [Column("biometric_data")]
        public byte[] BiometricData { get; set; }

        [MaxLength(500)]
        [Column("biometric_hash")]
        public string BiometricHash { get; set; }

        [MaxLength(100)]
        [Column("capture_method")]
        public string CaptureMethod { get; set; }

        [Column("capture_date")]
        public DateTime CaptureDate { get; set; } = DateTime.UtcNow;

        [MaxLength(200)]
        [Column("captured_by")]
        public string CapturedBy { get; set; }

        [Column("verified")]
        public bool Verified { get; set; }

        [Column("verification_date")]
        public DateTime? VerificationDate { get; set; }

        [MaxLength(200)]
        [Column("verified_by")]
        public string VerifiedBy { get; set; }

        [Column("verification_score")]
        public decimal? VerificationScore { get; set; }

        [MaxLength(50)]
        [Column("verification_status")]
        public string VerificationStatus { get; set; }

        [Column("expiry_date")]
        public DateTime? ExpiryDate { get; set; }

        [Column("active")]
        public bool Active { get; set; } = true;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("RegistrationNumber")]
        public CISRecord CISRecord { get; set; }
    }
}
