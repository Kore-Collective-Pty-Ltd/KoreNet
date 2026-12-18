using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace UniversalOnboarding.Module.Entities;

/// <summary>Onboardable kinds (§1 — all eight flows through ONE engine).</summary>
public enum OnboardingKind
{
    USER = 0,
    TENANT = 1,
    KINGDOM = 2,
    COUNTRY = 3,
    BANK = 4,
    VENDOR = 5,
    ENTITY = 6,
    BENEFICIARY = 7,
    REGULATOR = 8,
    KORENATION_ENTITY = 9
}

/// <summary>Onboarding state machine (§9).</summary>
public enum OnboardingState
{
    DISCOVER = 0,
    STARTED = 1,
    DRAFT = 2,
    SUBMITTED = 3,
    VERIFYING = 4,
    UNDER_REVIEW = 5,
    REMEDIATION = 6,
    AWAITING_APPROVAL = 7,
    APPROVED = 8,
    BLUEPRINT_GENERATED = 9,
    DSM_GENERATED = 10,
    DSM_VALIDATED = 11,
    DSM_APPROVED = 12,
    PLANNING = 13,
    PROVISIONING = 14,
    CONFIGURING = 15,
    VALIDATING = 16,
    TESTING = 17,
    TRAINING = 18,
    CERTIFICATION = 19,
    READY_FOR_ACTIVATION = 20,
    ACTIVE = 21,
    REJECTED = 22,
    RESTRICTED = 23,
    SUSPENDED = 24,
    TERMINATED = 25,
    ARCHIVED = 26,
    ROLLBACK_REQUIRED = 27,
    FAILED = 28
}

/// <summary>
/// Universal Onboarding Application — one record per onboarding request across
/// all kinds, entry points, and channels (§6–§8). Correlation-first.
/// </summary>
[Table("applications", Schema = "onboarding")]
public class OnboardingApplicationEntity
{
    [Key]
    [Column("application_id")]
    public Guid ApplicationId { get; set; } = Guid.NewGuid();

    /// <summary>External onboarding reference (OB-…), generated at initiation (§6).</summary>
    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>Candidate tenant id assigned at initiation.</summary>
    [Column("candidate_tenant_id")]
    [MaxLength(64)]
    public string CandidateTenantId { get; set; } = string.Empty;

    [Column("kore_id")]
    [MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [Required]
    [Column("workflow_id")]
    [MaxLength(64)]
    public string WorkflowId { get; set; } = string.Empty;

    [Required]
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Required]
    [Column("kind")]
    [MaxLength(32)]
    public string Kind { get; set; } = string.Empty;

    /// <summary>Subtype within kind: commercial_bank | central_bank | digital_bank | spv | employee…</summary>
    [Column("subtype")]
    [MaxLength(64)]
    public string Subtype { get; set; } = string.Empty;

    [Required]
    [Column("entity_name")]
    [MaxLength(256)]
    public string EntityName { get; set; } = string.Empty;

    [Column("jurisdiction")]
    [MaxLength(32)]
    public string Jurisdiction { get; set; } = string.Empty;

    [Column("parent_onboarding_id")]
    [MaxLength(64)]
    public string? ParentOnboardingId { get; set; }

    /// <summary>Entry channel: public_portal | invitation | sovereign_invitation | relationship_manager |
    /// assisted | partner_referral | admin | superadmin | tenant_admin | crm | bulk (§6–§8).</summary>
    [Required]
    [Column("entry_channel")]
    [MaxLength(64)]
    public string EntryChannel { get; set; } = "admin";

    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "DISCOVER";

    [Column("selected_template_key")]
    [MaxLength(128)]
    public string? SelectedTemplateKey { get; set; }

    [Column("payload_json")]
    public string PayloadJson { get; set; } = "{}";

    /// <summary>Resolved capabilities for this application.</summary>
    [Column("capabilities_json")]
    public string CapabilitiesJson { get; set; } = "[]";

    /// <summary>Resolved modules for this application.</summary>
    [Column("modules_json")]
    public string ModulesJson { get; set; } = "[]";

    /// <summary>Human-readable blueprint (§23) generated before the DSM.</summary>
    [Column("blueprint_json")]
    public string? BlueprintJson { get; set; }

    /// <summary>Id of the DSM currently governing this application, if generated.</summary>
    [Column("current_dsm_id")]
    public Guid? CurrentDsmId { get; set; }

    [Column("idempotency_key")]
    [MaxLength(128)]
    public string? IdempotencyKey { get; set; }

    [Column("risk_tier")]
    [MaxLength(16)]
    public string RiskTier { get; set; } = "LOW";

    [Column("owner")]
    [MaxLength(256)]
    public string Owner { get; set; } = string.Empty;

    [Column("created_by")]
    [MaxLength(256)]
    public string CreatedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Column("submitted_at")]
    public DateTime? SubmittedAt { get; set; }

    [Column("activated_at")]
    public DateTime? ActivatedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Immutable stage/state transition log (audit fabric feeds).</summary>
[Table("state_events", Schema = "onboarding")]
public class OnboardingStateEventEntity
{
    [Key]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Required]
    [Column("from_state")]
    [MaxLength(32)]
    public string FromState { get; set; } = string.Empty;

    [Required]
    [Column("to_state")]
    [MaxLength(32)]
    public string ToState { get; set; } = string.Empty;

    [Column("reason")]
    [MaxLength(1024)]
    public string Reason { get; set; } = string.Empty;

    [Required]
    [Column("actor")]
    [MaxLength(256)]
    public string Actor { get; set; } = string.Empty;

    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("metadata_json")]
    public string MetadataJson { get; set; } = "{}";

    [Column("transitioned_at")]
    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Approval records supporting serial / parallel / threshold / quorum / delegated
/// authority chains (§33).
/// </summary>
[Table("approvals", Schema = "onboarding")]
public class OnboardingApprovalEntity
{
    [Key]
    [Column("approval_id")]
    public Guid ApprovalId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>What is being approved: submission | blueprint | dsm | plan | activation | change | offboard.</summary>
    [Required]
    [Column("subject")]
    [MaxLength(32)]
    public string Subject { get; set; } = string.Empty;

    /// <summary>Reference to the artefact being approved (e.g. dsm_id, plan_id).</summary>
    [Column("subject_ref")]
    [MaxLength(64)]
    public string SubjectRef { get; set; } = string.Empty;

    /// <summary>Chain position — role name (compliance | risk | security | architecture | treasury | operations | final).</summary>
    [Required]
    [Column("stage")]
    [MaxLength(64)]
    public string Stage { get; set; } = string.Empty;

    [Column("stage_order")]
    public int StageOrder { get; set; }

    /// <summary>serial | parallel | threshold | quorum</summary>
    [Column("mode")]
    [MaxLength(16)]
    public string Mode { get; set; } = "serial";

    [Column("approver")]
    [MaxLength(256)]
    public string Approver { get; set; } = string.Empty;

    /// <summary>PENDING | APPROVED | REJECTED | DELEGATED | EXPIRED</summary>
    [Required]
    [Column("decision")]
    [MaxLength(16)]
    public string Decision { get; set; } = "PENDING";

    [Column("reason")]
    [MaxLength(1024)]
    public string Reason { get; set; } = string.Empty;

    [Column("signature")]
    [MaxLength(512)]
    public string Signature { get; set; } = string.Empty;

    [Column("decided_at")]
    public DateTime? DecidedAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}
