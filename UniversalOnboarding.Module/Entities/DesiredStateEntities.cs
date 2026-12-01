using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace UniversalOnboarding.Module.Entities;

/// <summary>DSM lifecycle (§25).</summary>
public enum DsmState
{
    DRAFT = 0,
    GENERATED = 1,
    VALIDATED = 2,
    PENDING_APPROVAL = 3,
    APPROVED = 4,
    PLANNED = 5,
    APPLYING = 6,
    APPLIED = 7,
    VERIFIED = 8,
    ACTIVE = 9,
    SUPERSEDED = 10,
    FAILED = 11,
    ROLLBACK_REQUIRED = 12,
    ROLLED_BACK = 13,
    ARCHIVED = 14
}

/// <summary>
/// Desired State Manifest Registry (§24–§26). Manifest body is stored as
/// canonical JSON; hash-chained for tamper evidence (§47).
/// databases.engine inside the manifest is contractually MSSQL — validated at
/// generation and validation time.
/// </summary>
[Table("desired_state_manifests", Schema = "dsm")]
public class DesiredStateManifestEntity
{
    [Key]
    [Column("dsm_id")]
    public Guid DsmId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("manifest_id")]
    [MaxLength(64)]
    public string ManifestId { get; set; } = string.Empty;

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Column("kore_id")]
    [MaxLength(64)]
    public string KoreId { get; set; } = string.Empty;

    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("template_key")]
    [MaxLength(128)]
    public string TemplateKey { get; set; } = string.Empty;

    [Column("template_version")]
    [MaxLength(32)]
    public string TemplateVersion { get; set; } = string.Empty;

    [Column("environment")]
    [MaxLength(32)]
    public string Environment { get; set; } = "production";

    [Column("jurisdiction")]
    [MaxLength(32)]
    public string Jurisdiction { get; set; } = string.Empty;

    /// <summary>Semantic version — never silently mutate an approved DSM (§26).</summary>
    [Required]
    [Column("version")]
    [MaxLength(16)]
    public string Version { get; set; } = "1.0.0";

    /// <summary>Monotonic sequence within the onboarding's manifest lineage.</summary>
    [Column("sequence")]
    public int Sequence { get; set; } = 1;

    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "GENERATED";

    /// <summary>Canonical JSON manifest body (korenet/v1 DesiredStateManifest).</summary>
    [Required]
    [Column("manifest_json")]
    public string ManifestJson { get; set; } = "{}";

    /// <summary>SHA-256 of canonical manifest_json.</summary>
    [Required]
    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    /// <summary>Hash of the superseded manifest — chain-of-custody (§26, §47).</summary>
    [Column("previous_hash")]
    [MaxLength(64)]
    public string PreviousHash { get; set; } = string.Empty;

    [Column("supersedes_dsm_id")]
    public Guid? SupersedesDsmId { get; set; }

    [Column("requested_by")]
    [MaxLength(256)]
    public string RequestedBy { get; set; } = string.Empty;

    [Column("approved_by")]
    [MaxLength(256)]
    public string ApprovedBy { get; set; } = string.Empty;

    [Column("change_ticket")]
    [MaxLength(128)]
    public string ChangeTicket { get; set; } = string.Empty;

    [Column("change_reason")]
    [MaxLength(1024)]
    public string ChangeReason { get; set; } = string.Empty;

    [Column("signature")]
    [MaxLength(512)]
    public string Signature { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("approved_at")]
    public DateTime? ApprovedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>DSM approval records (one per required approver in the chain).</summary>
[Table("dsm_approvals", Schema = "dsm")]
public class DsmApprovalEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("dsm_id")]
    public Guid DsmId { get; set; }

    [Required]
    [Column("stage")]
    [MaxLength(64)]
    public string Stage { get; set; } = string.Empty;

    [Column("stage_order")]
    public int StageOrder { get; set; }

    [Column("approver")]
    [MaxLength(256)]
    public string Approver { get; set; } = string.Empty;

    /// <summary>PENDING | APPROVED | REJECTED</summary>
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
}

/// <summary>
/// Provisioning Plan — PLAN before APPLY (§34). Immutable once executed;
/// replanning produces a new row.
/// </summary>
[Table("provisioning_plans", Schema = "dsm")]
public class ProvisioningPlanEntity
{
    [Key]
    [Column("plan_id")]
    public Guid PlanId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("dsm_id")]
    public Guid DsmId { get; set; }

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>Plan JSON: create/change/remove items, mssql impact, migrations,
    /// downtime, cost class, dependencies, rollback plan.</summary>
    [Required]
    [Column("plan_json")]
    public string PlanJson { get; set; } = "{}";

    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    /// <summary>Preflight result JSON — critical failures block apply (§35).</summary>
    [Column("preflight_json")]
    public string? PreflightJson { get; set; }

    /// <summary>PLANNED | APPROVED | APPLYING | APPLIED | FAILED | ROLLED_BACK</summary>
    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "PLANNED";

    [Column("cost_class")]
    [MaxLength(16)]
    public string CostClass { get; set; } = "S";

    [Column("capacity_class")]
    [MaxLength(16)]
    public string CapacityClass { get; set; } = "S";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("applied_at")]
    public DateTime? AppliedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Observed State Manifest — proof of what actually exists (§28).
/// </summary>
[Table("observed_state_manifests", Schema = "dsm")]
public class ObservedStateManifestEntity
{
    [Key]
    [Column("osm_id")]
    public Guid OsmId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    /// <summary>DSM this observation is reconciled against, if any.</summary>
    [Column("observed_against_dsm_id")]
    public Guid? ObservedAgainstDsmId { get; set; }

    /// <summary>Canonical JSON observed state body.</summary>
    [Required]
    [Column("manifest_json")]
    public string ManifestJson { get; set; } = "{}";

    [Required]
    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    /// <summary>How the observation was produced: control_plane | discovery | manual.</summary>
    [Column("source")]
    [MaxLength(32)]
    public string Source { get; set; } = "discovery";

    [Column("environment")]
    [MaxLength(32)]
    public string Environment { get; set; } = "production";

    [Column("observed_at")]
    public DateTime ObservedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Drift detection output — DSM ↔ OSM comparison findings (§29).
/// </summary>
[Table("drift_reports", Schema = "dsm")]
public class DriftReportEntity
{
    [Key]
    [Column("report_id")]
    public Guid ReportId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Required]
    [Column("dsm_id")]
    public Guid DsmId { get; set; }

    [Required]
    [Column("osm_id")]
    public Guid OsmId { get; set; }

    /// <summary>IN_SYNC | DRIFT_DETECTED | REQUIRES_APPROVAL | RECONCILING | FAILED (§29).</summary>
    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "IN_SYNC";

    /// <summary>Finding list JSON: [{type, severity, path, desired, observed, impact}].</summary>
    [Required]
    [Column("findings_json")]
    public string FindingsJson { get; set; } = "[]";

    [Column("finding_count")]
    public int FindingCount { get; set; }

    [Column("critical_count")]
    public int CriticalCount { get; set; }

    [Column("resolved_at")]
    public DateTime? ResolvedAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Master Quantum Sovereign Global Audit — append-only audit fabric (§57).
/// Hash-chained per onboarding for tamper evidence.
/// </summary>
[Table("audit_events", Schema = "audit")]
public class AuditEventEntity
{
    [Key]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

    [Required]
    [Column("actor")]
    [MaxLength(256)]
    public string Actor { get; set; } = string.Empty;

    [Column("actor_role")]
    [MaxLength(64)]
    public string ActorRole { get; set; } = string.Empty;

    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Column("entity_ref")]
    [MaxLength(128)]
    public string EntityRef { get; set; } = string.Empty;

    [Required]
    [Column("action")]
    [MaxLength(128)]
    public string Action { get; set; } = string.Empty;

    [Column("previous_state")]
    [MaxLength(64)]
    public string PreviousState { get; set; } = string.Empty;

    [Column("new_state")]
    [MaxLength(64)]
    public string NewState { get; set; } = string.Empty;

    [Column("source")]
    [MaxLength(64)]
    public string Source { get; set; } = "api";

    [Required]
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("dsm_id")]
    public Guid? DsmId { get; set; }

    [Column("dsm_version")]
    [MaxLength(16)]
    public string DsmVersion { get; set; } = string.Empty;

    [Column("dsm_hash")]
    [MaxLength(64)]
    public string DsmHash { get; set; } = string.Empty;

    [Column("osm_id")]
    public Guid? OsmId { get; set; }

    [Column("approvals_json")]
    public string ApprovalsJson { get; set; } = "[]";

    [Column("evidence_refs_json")]
    public string EvidenceRefsJson { get; set; } = "[]";

    [Column("detail_json")]
    public string DetailJson { get; set; } = "{}";

    /// <summary>SHA-256 over the event payload + previous event hash.</summary>
    [Required]
    [Column("event_hash")]
    [MaxLength(64)]
    public string EventHash { get; set; } = string.Empty;

    [Column("previous_event_hash")]
    [MaxLength(64)]
    public string PreviousEventHash { get; set; } = string.Empty;
}
