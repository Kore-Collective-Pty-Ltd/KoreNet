using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// INTERNAL ONLY - Transcendental Readiness
/// Records divergence between intended and observed transaction states.
/// NOT EXPOSED via API or UI.
/// </summary>
[Table("divergence_record", Schema = "sentinel_internal")]
[Index(nameof(TransactionId))]
[Index(nameof(DetectedAt))]
[Index(nameof(IntendedState))]
[Index(nameof(ObservedState))]
[Index(nameof(RailType))]
public class DivergenceRecord
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>KoreId for the transaction (denormalized)</summary>
    [Required]
    [Column("kore_id")]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>The state the transaction should be in based on evidence</summary>
    [Required]
    [Column("intended_state")]
    public TransactionState IntendedState { get; set; }

    /// <summary>The state the transaction is actually in</summary>
    [Required]
    [Column("observed_state")]
    public TransactionState ObservedState { get; set; }

    /// <summary>When the divergence was detected</summary>
    [Required]
    [Column("detected_at")]
    public DateTime DetectedAt { get; set; }

    /// <summary>Duration of the divergence in seconds</summary>
    [Column("duration_seconds")]
    public long? DurationSeconds { get; set; }

    /// <summary>When the divergence was resolved (if resolved)</summary>
    [Column("resolved_at")]
    public DateTime? ResolvedAt { get; set; }

    /// <summary>Whether the divergence is still active</summary>
    [Column("is_active")]
    public bool IsActive { get; set; } = true;

    /// <summary>Rail type of the transaction</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>Counterparty (bank/provider)</summary>
    [Column("counterparty")]
    [MaxLength(255)]
    public string? Counterparty { get; set; }

    /// <summary>Amount band (e.g., "0-10K", "10K-100K", "100K-1M", "1M+")</summary>
    [Column("amount_band")]
    [MaxLength(50)]
    public string? AmountBand { get; set; }

    /// <summary>Transaction amount</summary>
    [Column("amount")]
    [Precision(20, 4)]
    public decimal? Amount { get; set; }

    /// <summary>Currency</summary>
    [Column("currency")]
    [MaxLength(3)]
    public string? Currency { get; set; }

    /// <summary>Root cause analysis (if determined)</summary>
    [Column("root_cause")]
    [MaxLength(1000)]
    public string? RootCause { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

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

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }
}
