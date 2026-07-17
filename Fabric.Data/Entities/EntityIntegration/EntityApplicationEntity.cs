using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.EntityIntegration
{
    [Table("entity_applications")]
    public class EntityApplicationEntity
    {
        [Key]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string EntityName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityClass { get; set; } = string.Empty;

        [MaxLength(64)]
        public string RegulatoryStatus { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string Licenses { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string ServicesProvided { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string IntegrationsRequired { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string IpRanges { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Contacts { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string TechnicalCapabilities { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string SecurityModel { get; set; } = "{}";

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
        public string EntityId { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("entity_application_documents")]
    public class EntityApplicationDocumentEntity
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
        public EntityApplicationEntity? Application { get; set; }
    }

    [Table("entity_application_state_transitions")]
    public class EntityApplicationStateTransitionEntity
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
        public EntityApplicationEntity? Application { get; set; }
    }

    [Table("entity_application_audit_events")]
    public class EntityApplicationAuditEventEntity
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
        public EntityApplicationEntity? Application { get; set; }
    }

    [Table("entity_verification_results")]
    public class EntityVerificationResultEntity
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
        public EntityApplicationEntity? Application { get; set; }
    }
}
