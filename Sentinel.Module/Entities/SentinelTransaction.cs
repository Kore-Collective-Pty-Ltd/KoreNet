using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Core transaction entity for the Sentinel monitoring system.
/// Implements immutable transaction tracking with optimistic concurrency.
/// </summary>
[Table("sentinel_transaction", Schema = "sentinel")]
[Index(nameof(KoreId), IsUnique = true)]
[Index(nameof(ExternalPrimaryReference))]
[Index(nameof(CurrentState))]
[Index(nameof(RailType))]
[Index(nameof(CreatedAt))]
[Index(nameof(Direction))]
public class SentinelTransaction
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>KoreNet transaction identifier (immutable, unique)</summary>
    [Required]
    [Column("kore_id")]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>Transaction amount</summary>
    [Required]
    [Column("amount")]
    [Precision(20, 4)]
    public decimal Amount { get; set; }

    /// <summary>Currency code (ISO 4217)</summary>
    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = "USD";

    /// <summary>Payment rail type</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>Transaction direction (IN/OUT)</summary>
    [Required]
    [Column("direction")]
    public TransactionDirection Direction { get; set; }

    /// <summary>External primary reference (UETR / Bank Ref / Provider Ref)</summary>
    [Column("external_primary_reference")]
    [MaxLength(255)]
    public string? ExternalPrimaryReference { get; set; }

    /// <summary>SWIFT UETR if applicable</summary>
    [Column("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>Bank reference number</summary>
    [Column("bank_reference")]
    [MaxLength(100)]
    public string? BankReference { get; set; }

    /// <summary>Provider reference (Wise, Stripe, etc.)</summary>
    [Column("provider_reference")]
    [MaxLength(100)]
    public string? ProviderReference { get; set; }

    /// <summary>Current transaction state</summary>
    [Required]
    [Column("current_state")]
    public TransactionState CurrentState { get; set; } = TransactionState.CREATED;

    /// <summary>State version for optimistic concurrency</summary>
    [Required]
    [Column("state_version")]
    public int StateVersion { get; set; } = 1;

    /// <summary>Source vault ID</summary>
    [Column("source_vault_id")]
    [MaxLength(100)]
    public string? SourceVaultId { get; set; }

    /// <summary>Target vault ID</summary>
    [Column("target_vault_id")]
    [MaxLength(100)]
    public string? TargetVaultId { get; set; }

    /// <summary>Sender institution (bank/provider)</summary>
    [Column("sender_institution")]
    [MaxLength(255)]
    public string? SenderInstitution { get; set; }

    /// <summary>Sender BIC/SWIFT code</summary>
    [Column("sender_bic")]
    [MaxLength(11)]
    public string? SenderBic { get; set; }

    /// <summary>Receiver institution (bank/provider)</summary>
    [Column("receiver_institution")]
    [MaxLength(255)]
    public string? ReceiverInstitution { get; set; }

    /// <summary>Receiver BIC/SWIFT code</summary>
    [Column("receiver_bic")]
    [MaxLength(11)]
    public string? ReceiverBic { get; set; }

    /// <summary>Beneficiary name</summary>
    [Column("beneficiary_name")]
    [MaxLength(255)]
    public string? BeneficiaryName { get; set; }

    /// <summary>Beneficiary account (masked)</summary>
    [Column("beneficiary_account")]
    [MaxLength(100)]
    public string? BeneficiaryAccount { get; set; }

    /// <summary>Originator name</summary>
    [Column("originator_name")]
    [MaxLength(255)]
    public string? OriginatorName { get; set; }

    /// <summary>Originator account (masked)</summary>
    [Column("originator_account")]
    [MaxLength(100)]
    public string? OriginatorAccount { get; set; }

    /// <summary>Counterparty identifier (bank/provider)</summary>
    [Column("counterparty")]
    [MaxLength(255)]
    public string? Counterparty { get; set; }

    /// <summary>Value date</summary>
    [Column("value_date")]
    public DateTime? ValueDate { get; set; }

    /// <summary>Remittance information</summary>
    [Column("remittance_info")]
    [MaxLength(1000)]
    public string? RemittanceInfo { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Current escalation tier (0-5)</summary>
    [Column("escalation_tier")]
    public int EscalationTier { get; set; } = 0;

    /// <summary>Whether transaction is frozen</summary>
    [Column("is_frozen")]
    public bool IsFrozen { get; set; } = false;

    /// <summary>Freeze reason if frozen</summary>
    [Column("freeze_reason")]
    [MaxLength(500)]
    public string? FreezeReason { get; set; }

    /// <summary>Timestamp when frozen</summary>
    [Column("frozen_at")]
    public DateTime? FrozenAt { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "jsonb")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Row version for optimistic concurrency</summary>
    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }

    /// <summary>Navigation property to state transitions</summary>
    public virtual ICollection<TransactionStateTransition> StateTransitions { get; set; } = new List<TransactionStateTransition>();

    /// <summary>Navigation property to external observations</summary>
    public virtual ICollection<ExternalObservation> ExternalObservations { get; set; } = new List<ExternalObservation>();

    /// <summary>Navigation property to sentinel events</summary>
    public virtual ICollection<SentinelEvent> SentinelEvents { get; set; } = new List<SentinelEvent>();

    /// <summary>Navigation property to expected evidence</summary>
    public virtual ICollection<ExpectedEvidence> ExpectedEvidences { get; set; } = new List<ExpectedEvidence>();

    /// <summary>Navigation property to escalation tasks</summary>
    public virtual ICollection<EscalationTask> EscalationTasks { get; set; } = new List<EscalationTask>();
}
