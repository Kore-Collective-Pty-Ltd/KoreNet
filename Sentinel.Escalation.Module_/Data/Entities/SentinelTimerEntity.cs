using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Sentinel.Escalation.Module.Data.Entities;

/// <summary>
/// EF Core entity for Sentinel SLA timers.
/// Persisted timers that survive restarts.
/// </summary>
[Table("SentinelTimers")]
public sealed class SentinelTimerEntity
{
    [Key]
    public Guid Id { get; set; }

    /// <summary>
    /// Foreign key to the case.
    /// </summary>
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreID of the case (denormalized for querying).
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Type of timer event.
    /// </summary>
    [Required]
    [MaxLength(50)]
    public string TimerType { get; set; } = string.Empty;

    /// <summary>
    /// Current tier when timer was created.
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// When the timer is due.
    /// </summary>
    public DateTimeOffset DueAtUtc { get; set; }

    /// <summary>
    /// When the timer was created.
    /// </summary>
    public DateTimeOffset CreatedAtUtc { get; set; }

    /// <summary>
    /// Whether the timer has been processed.
    /// </summary>
    public bool IsProcessed { get; set; }

    /// <summary>
    /// When the timer was processed.
    /// </summary>
    public DateTimeOffset? ProcessedAtUtc { get; set; }

    /// <summary>
    /// Whether the timer was cancelled.
    /// </summary>
    public bool IsCancelled { get; set; }

    /// <summary>
    /// When the timer was cancelled.
    /// </summary>
    public DateTimeOffset? CancelledAtUtc { get; set; }

    /// <summary>
    /// Reason for cancellation.
    /// </summary>
    [MaxLength(500)]
    public string? CancellationReason { get; set; }

    /// <summary>
    /// Navigation property to the case.
    /// </summary>
    [ForeignKey(nameof(CaseId))]
    public SentinelCaseEntity? Case { get; set; }
}

/// <summary>
/// Timer types for Sentinel SLA tracking.
/// </summary>
public static class SentinelTimerTypes
{
    public const string SLA_BREACH = "SLA_BREACH";
    public const string NO_RESPONSE = "NO_RESPONSE";
    public const string ACK_TIMEOUT = "ACK_TIMEOUT";
    public const string ESCALATION_DUE = "ESCALATION_DUE";
}
