using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.UnifiedOnboarding
{
    public enum OnboardingEntityType
    {
        BANK = 0,
        PARTNER = 1,
        COUNTRY = 2,
        KINGDOM = 3,
        ENTITY = 4
    }

    public enum OnboardingTargetPlatform
    {
        KoreNet = 0,
        KoreNation = 1
    }

    public enum OnboardingState
    {
        DRAFT = 0,
        SUBMITTED = 1,
        VALIDATING = 2,
        UNDER_REVIEW = 3,
        NEGOTIATING = 4,
        APPROVED = 5,
        PROVISIONING = 6,
        INTEGRATING = 7,
        VERIFYING = 8,
        ACTIVATED = 9,
        REJECTED = 10,
        ON_HOLD = 11,
        ROLLED_BACK = 12
    }

    public enum OnboardingRiskTier
    {
        LOW = 0,
        MEDIUM = 1,
        HIGH = 2,
        CRITICAL = 3
    }

    [Table("onboarding_cases")]
    public class OnboardingCaseEntity
    {
        [Key]
        [Column("case_id")]
        [MaxLength(64)]
        public string CaseId { get; set; } = string.Empty;

        [Required]
        [Column("entity_type")]
        public OnboardingEntityType EntityType { get; set; }

        [Required]
        [Column("target_platforms")]
        public string TargetPlatforms { get; set; } = "[]";

        [Required]
        [Column("state")]
        public OnboardingState State { get; set; } = OnboardingState.DRAFT;

        [Column("risk_score", TypeName = "decimal(5,2)")]
        public decimal RiskScore { get; set; }

        [Column("risk_tier")]
        public OnboardingRiskTier RiskTier { get; set; } = OnboardingRiskTier.LOW;

        [Column("submitted_payload_ref")]
        [MaxLength(512)]
        public string SubmittedPayloadRef { get; set; } = string.Empty;

        [Column("negotiated_capabilities_ref")]
        [MaxLength(512)]
        public string NegotiatedCapabilitiesRef { get; set; } = string.Empty;

        [Column("capability_contract_ref")]
        [MaxLength(512)]
        public string CapabilityContractRef { get; set; } = string.Empty;

        [Required]
        [Column("entity_name")]
        [MaxLength(256)]
        public string EntityName { get; set; } = string.Empty;

        [Column("entity_class")]
        [MaxLength(64)]
        public string EntityClass { get; set; } = string.Empty;

        [Column("jurisdiction_country")]
        [MaxLength(128)]
        public string JurisdictionCountry { get; set; } = string.Empty;

        [Column("registration_number")]
        [MaxLength(128)]
        public string RegistrationNumber { get; set; } = string.Empty;

        [Column("domain_name")]
        [MaxLength(256)]
        public string DomainName { get; set; } = string.Empty;

        [Column("website")]
        [MaxLength(256)]
        public string Website { get; set; } = string.Empty;

        [Column("contact_email")]
        [MaxLength(256)]
        public string ContactEmail { get; set; } = string.Empty;

        [Column("payload_json")]
        public string PayloadJson { get; set; } = "{}";

        [Column("metadata_json")]
        public string MetadataJson { get; set; } = "{}";

        [Column("owner")]
        [MaxLength(256)]
        public string Owner { get; set; } = string.Empty;

        [Column("reviewers")]
        public string Reviewers { get; set; } = "[]";

        [Column("idempotency_key")]
        [MaxLength(128)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Column("audit_hash")]
        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [Column("payload_signature")]
        [MaxLength(512)]
        public string PayloadSignature { get; set; } = string.Empty;

        [Column("source_ip")]
        [MaxLength(64)]
        public string SourceIp { get; set; } = string.Empty;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("submitted_at")]
        public DateTime? SubmittedAt { get; set; }

        [Column("reviewed_at")]
        public DateTime? ReviewedAt { get; set; }

        [Column("approved_at")]
        public DateTime? ApprovedAt { get; set; }

        [Column("provisioned_at")]
        public DateTime? ProvisionedAt { get; set; }

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("rolled_back_at")]
        public DateTime? RolledBackAt { get; set; }
    }

    [Table("onboarding_state_events")]
    public class OnboardingStateEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("case_id")]
        [MaxLength(64)]
        public string CaseId { get; set; } = string.Empty;

        [Required]
        [Column("from_state")]
        public OnboardingState FromState { get; set; }

        [Required]
        [Column("to_state")]
        public OnboardingState ToState { get; set; }

        [Required]
        [Column("reason")]
        [MaxLength(1024)]
        public string Reason { get; set; } = string.Empty;

        [Required]
        [Column("actor")]
        [MaxLength(256)]
        public string Actor { get; set; } = string.Empty;

        [Column("actor_signature")]
        [MaxLength(512)]
        public string ActorSignature { get; set; } = string.Empty;

        [Column("audit_hash")]
        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [Column("ip_address")]
        [MaxLength(64)]
        public string IpAddress { get; set; } = string.Empty;

        [Column("metadata_json")]
        public string MetadataJson { get; set; } = "{}";

        [Column("transitioned_at")]
        public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("onboarding_artifacts")]
    public class OnboardingArtifactEntity
    {
        [Key]
        [Column("artifact_id")]
        [MaxLength(64)]
        public string ArtifactId { get; set; } = string.Empty;

        [Required]
        [Column("case_id")]
        [MaxLength(64)]
        public string CaseId { get; set; } = string.Empty;

        [Required]
        [Column("artifact_type")]
        [MaxLength(64)]
        public string ArtifactType { get; set; } = string.Empty;

        [Column("file_name")]
        [MaxLength(256)]
        public string FileName { get; set; } = string.Empty;

        [Column("content_type")]
        [MaxLength(128)]
        public string ContentType { get; set; } = string.Empty;

        [Column("file_size_bytes")]
        public long FileSizeBytes { get; set; }

        [Column("file_hash")]
        [MaxLength(128)]
        public string FileHash { get; set; } = string.Empty;

        [Column("blob_storage_path")]
        [MaxLength(512)]
        public string BlobStoragePath { get; set; } = string.Empty;

        [Column("content_json")]
        public string ContentJson { get; set; } = "{}";

        [Column("is_encrypted")]
        public bool IsEncrypted { get; set; } = true;

        [Column("is_signed")]
        public bool IsSigned { get; set; }

        [Column("signature")]
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Column("retention_days")]
        public int RetentionDays { get; set; } = 2555;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }
    }

    [Table("onboarding_approvals")]
    public class OnboardingApprovalEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("id")]
        public long Id { get; set; }

        [Required]
        [Column("case_id")]
        [MaxLength(64)]
        public string CaseId { get; set; } = string.Empty;

        [Required]
        [Column("approval_type")]
        [MaxLength(64)]
        public string ApprovalType { get; set; } = string.Empty;

        [Required]
        [Column("approver")]
        [MaxLength(256)]
        public string Approver { get; set; } = string.Empty;

        [Column("approver_role")]
        [MaxLength(64)]
        public string ApproverRole { get; set; } = string.Empty;

        [Column("approval_chain")]
        [MaxLength(64)]
        public string ApprovalChain { get; set; } = "standard";

        [Required]
        [Column("decision")]
        [MaxLength(32)]
        public string Decision { get; set; } = string.Empty;

        [Column("reason")]
        [MaxLength(1024)]
        public string Reason { get; set; } = string.Empty;

        [Column("conditions")]
        public string Conditions { get; set; } = "[]";

        [Column("evidence_ref")]
        [MaxLength(512)]
        public string EvidenceRef { get; set; } = string.Empty;

        [Column("signature")]
        [MaxLength(512)]
        public string Signature { get; set; } = string.Empty;

        [Column("audit_hash")]
        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [Column("decided_at")]
        public DateTime DecidedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("onboarding_tasks")]
    public class OnboardingTaskEntity
    {
        [Key]
        [Column("task_id")]
        [MaxLength(64)]
        public string TaskId { get; set; } = string.Empty;

        [Required]
        [Column("case_id")]
        [MaxLength(64)]
        public string CaseId { get; set; } = string.Empty;

        [Required]
        [Column("step_name")]
        [MaxLength(128)]
        public string StepName { get; set; } = string.Empty;

        [Column("step_order")]
        public int StepOrder { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(32)]
        public string Status { get; set; } = "pending";

        [Column("retry_count")]
        public int RetryCount { get; set; }

        [Column("max_retries")]
        public int MaxRetries { get; set; } = 3;

        [Column("is_compensatable")]
        public bool IsCompensatable { get; set; }

        [Column("compensation_status")]
        [MaxLength(32)]
        public string CompensationStatus { get; set; } = "none";

        [Column("input_json")]
        public string InputJson { get; set; } = "{}";

        [Column("output_json")]
        public string OutputJson { get; set; } = "{}";

        [Column("error_json")]
        public string ErrorJson { get; set; } = "{}";

        [Column("depends_on")]
        public string DependsOn { get; set; } = "[]";

        [Column("started_at")]
        public DateTime? StartedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }
}
