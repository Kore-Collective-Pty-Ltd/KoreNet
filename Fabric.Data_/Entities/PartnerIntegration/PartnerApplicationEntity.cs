using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.PartnerIntegration
{
    [Table("partner_applications")]
    public class PartnerApplicationEntity
    {
        [Key]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string OrganizationName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string IntegrationType { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string TargetPlatforms { get; set; } = "[]"; // KoreNet, KoreNation, or both

        [Column(TypeName = "jsonb")]
        public string PlatformCapabilities { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PlatformPermissions { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string PlatformIntegrations { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string TechnicalCapabilities { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ApisOffered { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string SupportedProtocols { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string SecurityModel { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string IpRanges { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string ContactMatrix { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CompliancePosture { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string RequestedPermissions { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Documents { get; set; } = "[]";

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScore { get; set; }

        [Required]
        [MaxLength(32)]
        public string Status { get; set; } = "draft";

        [MaxLength(64)]
        public string ValidationState { get; set; } = string.Empty;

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
        public string Website { get; set; } = string.Empty;

        [MaxLength(128)]
        public string DomainName { get; set; } = string.Empty;

        [MaxLength(512)]
        public string HeadquartersAddress { get; set; } = string.Empty;

        [MaxLength(128)]
        public string JurisdictionCountry { get; set; } = string.Empty;

        [MaxLength(128)]
        public string RegistrationNumber { get; set; } = string.Empty;

        [MaxLength(64)]
        public string PartnerId { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("partner_application_documents")]
    public class PartnerApplicationDocumentEntity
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

        [MaxLength(512)]
        public string SignedUrl { get; set; } = string.Empty;

        public DateTime? SignedUrlExpiresAt { get; set; }

        public DateTime UploadedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExpiresAt { get; set; }

        public DateTime? RetentionExpiresAt { get; set; }

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_application_state_transitions")]
    public class PartnerApplicationStateTransitionEntity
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
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_application_audit_events")]
    public class PartnerApplicationAuditEventEntity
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
        public PartnerApplicationEntity? Application { get; set; }
    }

    [Table("partner_verification_results")]
    public class PartnerVerificationResultEntity
    {
        [Key]
        [MaxLength(64)]
        public string VerificationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string CheckType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Result { get; set; } = "pending";

        [Column(TypeName = "jsonb")]
        public string Details { get; set; } = "{}";

        [Column(TypeName = "decimal(5,2)")]
        public decimal ConfidenceScore { get; set; }

        [MaxLength(256)]
        public string Source { get; set; } = string.Empty;

        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExpiresAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("ApplicationId")]
        public PartnerApplicationEntity? Application { get; set; }
    }
}
