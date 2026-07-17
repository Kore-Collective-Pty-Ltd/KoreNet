using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// INTERNAL ONLY - Transcendental Readiness
/// Tracks patterns of delays and issues by rail type, counterparty, and amount band.
/// NOT EXPOSED via API or UI.
/// </summary>
[Table("pattern_tracker", Schema = "sentinel_internal")]
[Index(nameof(RailType))]
[Index(nameof(Counterparty))]
[Index(nameof(AmountBand))]
[Index(nameof(PatternType))]
[Index(nameof(LastOccurrenceAt))]
[Index(nameof(RailType), nameof(Counterparty), nameof(AmountBand), nameof(PatternType), IsUnique = true, Name = "IX_pattern_tracker_composite")]
public class PatternTracker
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Rail type for this pattern</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>Counterparty (bank/provider) - can be "ALL" for aggregate</summary>
    [Required]
    [Column("counterparty")]
    [MaxLength(255)]
    public string Counterparty { get; set; } = "ALL";

    /// <summary>Amount band (e.g., "0-10K", "10K-100K", "100K-1M", "1M+", "ALL")</summary>
    [Required]
    [Column("amount_band")]
    [MaxLength(50)]
    public string AmountBand { get; set; } = "ALL";

    /// <summary>Type of pattern being tracked</summary>
    [Required]
    [Column("pattern_type")]
    [MaxLength(100)]
    public string PatternType { get; set; } = string.Empty;

    /// <summary>Total occurrences of this pattern</summary>
    [Required]
    [Column("occurrence_count")]
    public long OccurrenceCount { get; set; } = 0;

    /// <summary>Occurrences in the last 24 hours</summary>
    [Column("occurrences_24h")]
    public int Occurrences24h { get; set; } = 0;

    /// <summary>Occurrences in the last 7 days</summary>
    [Column("occurrences_7d")]
    public int Occurrences7d { get; set; } = 0;

    /// <summary>Occurrences in the last 30 days</summary>
    [Column("occurrences_30d")]
    public int Occurrences30d { get; set; } = 0;

    /// <summary>Average delay in seconds (for delay patterns)</summary>
    [Column("avg_delay_seconds")]
    public double? AvgDelaySeconds { get; set; }

    /// <summary>Maximum delay in seconds (for delay patterns)</summary>
    [Column("max_delay_seconds")]
    public long? MaxDelaySeconds { get; set; }

    /// <summary>Minimum delay in seconds (for delay patterns)</summary>
    [Column("min_delay_seconds")]
    public long? MinDelaySeconds { get; set; }

    /// <summary>Standard deviation of delay (for delay patterns)</summary>
    [Column("stddev_delay_seconds")]
    public double? StddevDelaySeconds { get; set; }

    /// <summary>Delay frequency (occurrences per day)</summary>
    [Column("delay_frequency")]
    public double? DelayFrequency { get; set; }

    /// <summary>First occurrence of this pattern</summary>
    [Required]
    [Column("first_occurrence_at")]
    public DateTime FirstOccurrenceAt { get; set; }

    /// <summary>Last occurrence of this pattern</summary>
    [Required]
    [Column("last_occurrence_at")]
    public DateTime LastOccurrenceAt { get; set; }

    /// <summary>Whether this pattern is currently flagged for attention</summary>
    [Column("is_flagged")]
    public bool IsFlagged { get; set; } = false;

    /// <summary>Flag reason if flagged</summary>
    [Column("flag_reason")]
    [MaxLength(500)]
    public string? FlagReason { get; set; }

    /// <summary>When the pattern was flagged</summary>
    [Column("flagged_at")]
    public DateTime? FlaggedAt { get; set; }

    /// <summary>Threshold for flagging (e.g., occurrences per day)</summary>
    [Column("flag_threshold")]
    public double? FlagThreshold { get; set; }

    /// <summary>Sample transaction IDs for this pattern (JSON array)</summary>
    [Column("sample_transaction_ids_json", TypeName = "jsonb")]
    public string? SampleTransactionIdsJson { get; set; }

    /// <summary>Trend direction (-1 = decreasing, 0 = stable, 1 = increasing)</summary>
    [Column("trend_direction")]
    public int TrendDirection { get; set; } = 0;

    /// <summary>Trend percentage change over last 7 days</summary>
    [Column("trend_percentage_7d")]
    public double? TrendPercentage7d { get; set; }

    /// <summary>Additional statistics as JSON</summary>
    [Column("statistics_json", TypeName = "jsonb")]
    public string? StatisticsJson { get; set; }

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
}

/// <summary>
/// Common pattern types for tracking.
/// </summary>
public static class PatternTypes
{
    public const string SLA_BREACH = "SLA_BREACH";
    public const string EVIDENCE_DELAY = "EVIDENCE_DELAY";
    public const string STATE_DIVERGENCE = "STATE_DIVERGENCE";
    public const string REJECTION = "REJECTION";
    public const string RETURN = "RETURN";
    public const string ESCALATION = "ESCALATION";
    public const string TIMEOUT = "TIMEOUT";
    public const string MANUAL_INTERVENTION = "MANUAL_INTERVENTION";
}
