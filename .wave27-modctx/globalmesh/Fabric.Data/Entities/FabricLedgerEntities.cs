using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities;

[Table("fabric_ledger_entries", Schema = "fabric")]
[Index(nameof(EntryId), IsUnique = true)]
[Index(nameof(IdempotencyKey), IsUnique = true)]
[Index(nameof(AccountId), nameof(CreatedAt))]
public sealed class FabricLedgerEntryEntity
{
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    [Required, MaxLength(100)]
    [Column("entry_id")]
    public string EntryId { get; set; } = string.Empty;

    [Required, MaxLength(100)]
    [Column("entry_type")]
    public string EntryType { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("account_id")]
    public string AccountId { get; set; } = string.Empty;

    [Precision(28, 10)]
    [Column("amount")]
    public decimal Amount { get; set; }

    [Required, MaxLength(3)]
    [Column("currency")]
    public string Currency { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("debit_account")]
    public string DebitAccount { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("credit_account")]
    public string CreditAccount { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("reference")]
    public string Reference { get; set; } = string.Empty;

    [MaxLength(1000)]
    [Column("description")]
    public string? Description { get; set; }

    [Required, MaxLength(64)]
    [Column("ledger_hash")]
    public string LedgerHash { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("idempotency_key")]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Required, MaxLength(64)]
    [Column("payload_hash")]
    public string PayloadHash { get; set; } = string.Empty;

    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    [Required, MaxLength(20)]
    [Column("execution_mode")]
    public string ExecutionMode { get; set; } = "SHADOW";

    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string MetadataJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; }
}

[Table("fabric_ledger_transactions", Schema = "fabric")]
[Index(nameof(LogId), IsUnique = true)]
[Index(nameof(IdempotencyKey), IsUnique = true)]
[Index(nameof(TransactionId), nameof(CreatedAt))]
public sealed class FabricLedgerTransactionEntity
{
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    [Required, MaxLength(100)]
    [Column("log_id")]
    public string LogId { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("transaction_id")]
    public string TransactionId { get; set; } = string.Empty;

    [Required, MaxLength(100)]
    [Column("transaction_type")]
    public string TransactionType { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("source_account")]
    public string SourceAccount { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("destination_account")]
    public string DestinationAccount { get; set; } = string.Empty;

    [Precision(28, 10)]
    [Column("amount")]
    public decimal Amount { get; set; }

    [Required, MaxLength(3)]
    [Column("currency")]
    public string Currency { get; set; } = string.Empty;

    [Required, MaxLength(50)]
    [Column("status")]
    public string Status { get; set; } = string.Empty;

    [Required, MaxLength(64)]
    [Column("transaction_hash")]
    public string TransactionHash { get; set; } = string.Empty;

    [Required, MaxLength(200)]
    [Column("idempotency_key")]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Required, MaxLength(64)]
    [Column("payload_hash")]
    public string PayloadHash { get; set; } = string.Empty;

    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    [Required, MaxLength(20)]
    [Column("execution_mode")]
    public string ExecutionMode { get; set; } = "SHADOW";

    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string MetadataJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; }
}

[Table("fabric_ledger_audit_entries", Schema = "fabric")]
[Index(nameof(AuditId), IsUnique = true)]
[Index(nameof(IdempotencyKey), IsUnique = true)]
[Index(nameof(ResourceType), nameof(ResourceId), nameof(CreatedAt))]
public sealed class FabricLedgerAuditEntryEntity
{
    [Key, Column("id")]
    public Guid Id { get; set; }

    [Required, MaxLength(100), Column("audit_id")]
    public string AuditId { get; set; } = string.Empty;

    [Required, MaxLength(100), Column("action")]
    public string Action { get; set; } = string.Empty;

    [Required, MaxLength(200), Column("actor_id")]
    public string ActorId { get; set; } = string.Empty;

    [Required, MaxLength(100), Column("resource_type")]
    public string ResourceType { get; set; } = string.Empty;

    [Required, MaxLength(200), Column("resource_id")]
    public string ResourceId { get; set; } = string.Empty;

    [Column("old_value")]
    public string? OldValue { get; set; }

    [Column("new_value")]
    public string? NewValue { get; set; }

    [MaxLength(100), Column("ip_address")]
    public string? IpAddress { get; set; }

    [Required, MaxLength(64), Column("audit_hash")]
    public string AuditHash { get; set; } = string.Empty;

    [Required, MaxLength(200), Column("idempotency_key")]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Required, MaxLength(64), Column("payload_hash")]
    public string PayloadHash { get; set; } = string.Empty;

    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    [Required, MaxLength(20), Column("execution_mode")]
    public string ExecutionMode { get; set; } = "SHADOW";

    [Column("context_json", TypeName = "nvarchar(max)")]
    public string ContextJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; }
}

[Table("fabric_ledger_reconciliations", Schema = "fabric")]
[Index(nameof(ReconciliationId), IsUnique = true)]
[Index(nameof(IdempotencyKey), IsUnique = true)]
[Index(nameof(Status), nameof(StartedAt))]
public sealed class FabricLedgerReconciliationEntity
{
    [Key, Column("id")]
    public Guid Id { get; set; }

    [Required, MaxLength(100), Column("reconciliation_id")]
    public string ReconciliationId { get; set; } = string.Empty;

    [Required, MaxLength(200), Column("source_ledger")]
    public string SourceLedger { get; set; } = string.Empty;

    [Required, MaxLength(200), Column("target_ledger")]
    public string TargetLedger { get; set; } = string.Empty;

    [Column("window_start")]
    public DateTime WindowStart { get; set; }

    [Column("window_end")]
    public DateTime WindowEnd { get; set; }

    [Column("matched_entries")]
    public int MatchedEntries { get; set; }

    [Column("unmatched_entries")]
    public int UnmatchedEntries { get; set; }

    [Column("discrepancies_json", TypeName = "nvarchar(max)")]
    public string DiscrepanciesJson { get; set; } = "[]";

    [Required, MaxLength(50), Column("status")]
    public string Status { get; set; } = "COMPLETED";

    [Column("progress_percent")]
    public int ProgressPercent { get; set; } = 100;

    [Required, MaxLength(200), Column("idempotency_key")]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Required, MaxLength(64), Column("payload_hash")]
    public string PayloadHash { get; set; } = string.Empty;

    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    [Required, MaxLength(20), Column("execution_mode")]
    public string ExecutionMode { get; set; } = "SHADOW";

    [Column("started_at")]
    public DateTime StartedAt { get; set; }

    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }
}

[Table("fabric_institution_topologies", Schema = "fabric")]
[Index(nameof(InstitutionKey), IsUnique = true)]
[Index(nameof(ExternalTrustStatus), nameof(FabricLedgerStatus))]
public sealed class FabricInstitutionTopologyEntity
{
    [Key, Column("id")]
    public Guid Id { get; set; }

    [Required, MaxLength(64), Column("institution_key")]
    public string InstitutionKey { get; set; } = string.Empty;

    [Required, MaxLength(200), Column("display_name")]
    public string DisplayName { get; set; } = string.Empty;

    [MaxLength(11), Column("bic")]
    public string? Bic { get; set; }

    [Required, MaxLength(1000), Column("evidence_source")]
    public string EvidenceSource { get; set; } = string.Empty;

    [Required, MaxLength(40), Column("identity_status")]
    public string IdentityStatus { get; set; } = "SOURCE_CONSISTENT";

    [Required, MaxLength(40), Column("topology_registration_status")]
    public string TopologyRegistrationStatus { get; set; } = "REGISTERED";

    [Required, MaxLength(40), Column("external_trust_status")]
    public string ExternalTrustStatus { get; set; } = "UNVERIFIED";

    [Required, MaxLength(40), Column("credential_status")]
    public string CredentialStatus { get; set; } = "UNVERIFIED";

    [Required, MaxLength(40), Column("fabric_ledger_status")]
    public string FabricLedgerStatus { get; set; } = "SHADOW_READY";

    [MaxLength(1000), Column("readiness_blocker")]
    public string? ReadinessBlocker { get; set; }

    [Column("transaction_execution_enabled")]
    public bool TransactionExecutionEnabled { get; set; }

    [Required, MaxLength(20), Column("execution_mode")]
    public string ExecutionMode { get; set; } = "SHADOW";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; }
}
