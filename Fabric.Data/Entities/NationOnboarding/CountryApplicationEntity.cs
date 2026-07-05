using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.NationOnboarding
{
    [Table("country_applications")]
    public class CountryApplicationEntity
    {
        [Key]
        [Column("application_id")]
        public string ApplicationId { get; set; } = string.Empty;

        [Column("legal_name")]
        public string LegalName { get; set; } = string.Empty;

        [Column("short_name")]
        public string ShortName { get; set; } = string.Empty;

        [Column("jurisdiction")]
        public string Jurisdiction { get; set; } = string.Empty;

        [Column("capital")]
        public string Capital { get; set; } = string.Empty;

        [Column("official_gov_domain")]
        public string OfficialGovDomain { get; set; } = string.Empty;

        [Column("official_finance_domain")]
        public string OfficialFinanceDomain { get; set; } = string.Empty;

        [Column("central_bank_domain")]
        public string CentralBankDomain { get; set; } = string.Empty;

        [Column("contact_ops_email")]
        public string ContactOpsEmail { get; set; } = string.Empty;

        [Column("contact_treasury_ops_email")]
        public string ContactTreasuryOpsEmail { get; set; } = string.Empty;

        [Column("contact_escalation_email")]
        public string ContactEscalationEmail { get; set; } = string.Empty;

        [Column("contact_management_email")]
        public string ContactManagementEmail { get; set; } = string.Empty;

        [Column("requested_capabilities")]
        public string RequestedCapabilities { get; set; } = "[]";

        [Column("ip_ranges")]
        public string IpRanges { get; set; } = "[]";

        [Column("documents_json")]
        public string DocumentsJson { get; set; } = "[]";

        [Column("certificates_json")]
        public string CertificatesJson { get; set; } = "[]";

        [Column("ministry_list")]
        public string MinistryList { get; set; } = "[]";

        [Column("constitutional_model")]
        public string ConstitutionalModel { get; set; } = string.Empty;

        [Column("elections_authority")]
        public string? ElectionsAuthority { get; set; }

        [Column("risk_score")]
        public int RiskScore { get; set; }

        [Column("validation_status")]
        public string ValidationStatus { get; set; } = "pending";

        [Column("state")]
        public string State { get; set; } = "draft";

        [Column("tracking_token")]
        public string TrackingToken { get; set; } = string.Empty;

        [Column("submitted_by_email")]
        public string SubmittedByEmail { get; set; } = string.Empty;

        [Column("submitted_by_name")]
        public string SubmittedByName { get; set; } = string.Empty;

        [Column("submitted_by_ip")]
        public string SubmittedByIp { get; set; } = string.Empty;

        [Column("reviewer_id")]
        public string? ReviewerId { get; set; }

        [Column("reviewer_team")]
        public string? ReviewerTeam { get; set; }

        [Column("review_notes")]
        public string? ReviewNotes { get; set; }

        [Column("rejection_reason")]
        public string? RejectionReason { get; set; }

        [Column("idempotency_key")]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;

        [Column("submitted_at")]
        public DateTime? SubmittedAt { get; set; }

        [Column("reviewed_at")]
        public DateTime? ReviewedAt { get; set; }

        [Column("validated_at")]
        public DateTime? ValidatedAt { get; set; }

        [Column("provisioned_at")]
        public DateTime? ProvisionedAt { get; set; }

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("country_application_documents")]
    public class CountryApplicationDocumentEntity
    {
        [Key]
        [Column("document_id")]
        public string DocumentId { get; set; } = string.Empty;

        [Column("application_id")]
        public string ApplicationId { get; set; } = string.Empty;

        [Column("file_name")]
        public string FileName { get; set; } = string.Empty;

        [Column("content_type")]
        public string ContentType { get; set; } = string.Empty;

        [Column("file_size_bytes")]
        public long FileSizeBytes { get; set; }

        [Column("file_hash")]
        public string FileHash { get; set; } = string.Empty;

        [Column("blob_storage_path")]
        public string BlobStoragePath { get; set; } = string.Empty;

        [Column("scan_status")]
        public string ScanStatus { get; set; } = "pending";

        [Column("document_type")]
        public string DocumentType { get; set; } = string.Empty;

        [Column("is_encrypted")]
        public bool IsEncrypted { get; set; } = true;

        [Column("legal_hold")]
        public bool LegalHold { get; set; }

        [Column("retention_days")]
        public int RetentionDays { get; set; } = 2555;

        [Column("uploaded_at")]
        public DateTime UploadedAt { get; set; } = DateTime.UtcNow;

        [Column("expires_at")]
        public DateTime ExpiresAt { get; set; }
    }

    [Table("country_application_state_transitions")]
    public class CountryApplicationStateTransitionEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("id")]
        public long Id { get; set; }

        [Column("application_id")]
        public string ApplicationId { get; set; } = string.Empty;

        [Column("from_state")]
        public string FromState { get; set; } = string.Empty;

        [Column("to_state")]
        public string ToState { get; set; } = string.Empty;

        [Column("triggered_by")]
        public string TriggeredBy { get; set; } = string.Empty;

        [Column("reason")]
        public string Reason { get; set; } = string.Empty;

        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;

        [Column("transitioned_at")]
        public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("country_application_audit_events")]
    public class CountryApplicationAuditEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("id")]
        public long Id { get; set; }

        [Column("application_id")]
        public string ApplicationId { get; set; } = string.Empty;

        [Column("event_type")]
        public string EventType { get; set; } = string.Empty;

        [Column("actor")]
        public string Actor { get; set; } = string.Empty;

        [Column("event_data")]
        public string EventData { get; set; } = "{}";

        [Column("ip_address")]
        public string IpAddress { get; set; } = string.Empty;

        [Column("audit_hash")]
        public string AuditHash { get; set; } = string.Empty;

        [Column("occurred_at")]
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }
}
