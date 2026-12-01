using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Lifecycle event outbox (§51). Canonical events are written here transactionally
/// with the state change; a publisher worker drains them to Service Bus topic
/// onboarding.lifecycle.v1. publish_status: pending | published | failed.
/// </summary>
[Table("lifecycle_events", Schema = "audit")]
public class LifecycleEventEntity
{
    [Key]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("event_type")]
    [MaxLength(64)]
    public string EventType { get; set; } = string.Empty;

    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Required]
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("payload_json")]
    public string PayloadJson { get; set; } = "{}";

    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

    [Column("publish_status")]
    [MaxLength(16)]
    public string PublishStatus { get; set; } = "pending";

    [Column("published_at")]
    public DateTime? PublishedAt { get; set; }

    [Column("attempts")]
    public int Attempts { get; set; }
}

/// <summary>
/// Change management record (§40): REQUEST CHANGE → POLICY → DSM vNEXT →
/// DIFF → APPROVAL → PLAN → APPLY → VERIFY. The linked DSM carries the actual
/// manifest; this record tracks the governed change lifecycle.
/// </summary>
[Table("change_requests", Schema = "dsm")]
public class ChangeRequestEntity
{
    [Key]
    [Column("change_request_id")]
    public Guid ChangeRequestId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Required]
    [Column("base_dsm_id")]
    public Guid BaseDsmId { get; set; }

    [Column("new_dsm_id")]
    public Guid? NewDsmId { get; set; }

    [Required]
    [Column("ticket")]
    [MaxLength(128)]
    public string Ticket { get; set; } = string.Empty;

    [Column("reason")]
    [MaxLength(1024)]
    public string Reason { get; set; } = string.Empty;

    [Column("major")]
    public bool Major { get; set; }

    /// <summary>The requested manifest patch (merge-patch semantics).</summary>
    [Column("patch_json")]
    public string PatchJson { get; set; } = "{}";

    /// <summary>Computed diff between base and new DSM (§27).</summary>
    [Column("diff_json")]
    public string DiffJson { get; set; } = "[]";

    /// <summary>Policy evaluation outcome at request time.</summary>
    [Column("policy_json")]
    public string PolicyJson { get; set; } = "{}";

    /// <summary>REQUESTED | POLICY_CHECKED | DSM_GENERATED | APPROVED | PLANNED |
    /// APPLIED | VERIFIED | CLOSED | REJECTED | BLOCKED</summary>
    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "REQUESTED";

    [Required]
    [Column("requested_by")]
    [MaxLength(256)]
    public string RequestedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Safe decommissioning case (§44):
/// REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION CHECK → REGULATORY CHECK →
/// MSSQL BACKUP → APPROVAL → REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION.
/// </summary>
[Table("decommissioning_cases", Schema = "onboarding")]
public class DecommissioningCaseEntity
{
    [Key]
    [Column("case_id")]
    public Guid CaseId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    /// <summary>REQUESTED | IMPACT_ANALYSIS | RETENTION_CHECK | REGULATORY_CHECK |
    /// BACKUP_COMPLETE | AWAITING_APPROVAL | APPROVED | REVOKING | DEACTIVATED |
    /// ARCHIVED | DECOMMISSIONED | REJECTED</summary>
    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "REQUESTED";

    /// <summary>Resource-graph-derived impact analysis.</summary>
    [Column("impact_json")]
    public string ImpactJson { get; set; } = "{}";

    /// <summary>Retention evaluation: required years, data age, verdict.</summary>
    [Column("retention_json")]
    public string RetentionJson { get; set; } = "{}";

    /// <summary>Regulatory evaluation per jurisdiction pack.</summary>
    [Column("regulatory_json")]
    public string RegulatoryJson { get; set; } = "{}";

    /// <summary>MSSQL backup / PITR evidence reference.</summary>
    [Column("backup_ref")]
    [MaxLength(256)]
    public string BackupRef { get; set; } = string.Empty;

    [Column("reason")]
    [MaxLength(1024)]
    public string Reason { get; set; } = string.Empty;

    [Required]
    [Column("requested_by")]
    [MaxLength(256)]
    public string RequestedBy { get; set; } = string.Empty;

    [Column("decided_by")]
    [MaxLength(256)]
    public string? DecidedBy { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Column("decided_at")]
    public DateTime? DecidedAt { get; set; }

    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Bulk onboarding batch (§63) — users, beneficiaries, vendors, branches, entities.</summary>
[Table("bulk_batches", Schema = "onboarding")]
public class BulkBatchEntity
{
    [Key]
    [Column("batch_id")]
    public Guid BatchId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("kind")]
    [MaxLength(32)]
    public string Kind { get; set; } = string.Empty;

    [Column("entry_channel")]
    [MaxLength(64)]
    public string EntryChannel { get; set; } = "bulk";

    [Required]
    [Column("submitted_by")]
    [MaxLength(256)]
    public string SubmittedBy { get; set; } = string.Empty;

    [Required]
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("total")]
    public int Total { get; set; }

    [Column("succeeded")]
    public int Succeeded { get; set; }

    [Column("failed")]
    public int Failed { get; set; }

    /// <summary>Per-record results: [{index, status, onboardingId, error}].</summary>
    [Column("results_json")]
    public string ResultsJson { get; set; } = "[]";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }
}

/// <summary>
/// Evidence pack (§58) — versioned, hashed assembly of everything an onboarding
/// produced. Generated on demand; persisted for chain-of-custody.
/// </summary>
[Table("evidence_packs", Schema = "audit")]
public class EvidencePackEntity
{
    [Key]
    [Column("pack_id")]
    public Guid PackId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Column("version")]
    public int Version { get; set; } = 1;

    [Required]
    [Column("pack_json")]
    public string PackJson { get; set; } = "{}";

    [Required]
    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    [Column("generated_by")]
    [MaxLength(256)]
    public string GeneratedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
