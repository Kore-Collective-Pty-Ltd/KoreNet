using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.BankOnboarding
{
    [Table("bank_applications")]
    public class BankApplicationEntity
    {
        [Key]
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

        [MaxLength(128)]
        public string JurisdictionCountry { get; set; } = string.Empty;

        [MaxLength(512)]
        public string HeadquartersAddress { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Website { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string RailsCapabilities { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ContactMatrix { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ComplianceStack { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string IpRanges { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string RequestedModules { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Documents { get; set; } = "[]";

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScore { get; set; }

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "draft";

        [MaxLength(64)]
        public string ValidationResult { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string ValidationDetails { get; set; } = "{}";

        [MaxLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [MaxLength(256)]
        public string SubmittedByEmail { get; set; } = string.Empty;

        [MaxLength(256)]
        public string SubmittedByName { get; set; } = string.Empty;

        [MaxLength(64)]
        public string SubmittedByIp { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ReviewedBy { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string ReviewNotes { get; set; } = string.Empty;

        [MaxLength(256)]
        public string TrackingUrl { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? SubmittedAt { get; set; }

        public DateTime? ReviewedAt { get; set; }

        public DateTime? ActivatedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("bank_application_documents")]
    public class BankApplicationDocumentEntity
    {
        [Key]
        [MaxLength(64)]
        public string DocumentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string FileName { get; set; } = string.Empty;

        [MaxLength(128)]
        public string ContentType { get; set; } = string.Empty;

        public long FileSizeBytes { get; set; }

        [MaxLength(128)]
        public string FileHash { get; set; } = string.Empty;

        [MaxLength(512)]
        public string BlobStoragePath { get; set; } = string.Empty;

        [MaxLength(32)]
        public string ScanStatus { get; set; } = "pending";

        [MaxLength(512)]
        public string ScanResult { get; set; } = string.Empty;

        [MaxLength(64)]
        public string DocumentType { get; set; } = string.Empty;

        public bool IsEncrypted { get; set; } = true;

        public DateTime UploadedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExpiresAt { get; set; }

        [ForeignKey("ApplicationId")]
        public BankApplicationEntity? Application { get; set; }
    }

    [Table("bank_application_state_transitions")]
    public class BankApplicationStateTransitionEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string FromStatus { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string ToStatus { get; set; } = string.Empty;

        [MaxLength(256)]
        public string TriggeredBy { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string Reason { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("ApplicationId")]
        public BankApplicationEntity? Application { get; set; }
    }

    [Table("bank_application_audit_events")]
    public class BankApplicationAuditEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Actor { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string EventData { get; set; } = "{}";

        [MaxLength(64)]
        public string IpAddress { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("ApplicationId")]
        public BankApplicationEntity? Application { get; set; }
    }
}
