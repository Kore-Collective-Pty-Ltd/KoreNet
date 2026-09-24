using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Sentinel.Worker.Models;

/// <summary>
/// Logs escalation events for the Sentinel Visibility Watchdog.
/// Records all escalation actions taken for audit and debugging.
/// </summary>
[Table("escalation_event_log")]
public class EscalationEventLog
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    /// <summary>
    /// KoreNet transaction identifier this escalation relates to.
    /// </summary>
    [Column("kore_id")]
    [Required]
    public Guid KoreId { get; set; }

    /// <summary>
    /// Escalation level (1-4 in the ladder).
    /// </summary>
    [Column("level")]
    public int Level { get; set; }

    /// <summary>
    /// Escalation channel: Teams, Email, CRM, ServiceBus.
    /// </summary>
    [Column("channel")]
    [Required]
    [MaxLength(30)]
    public string Channel { get; set; } = string.Empty;

    /// <summary>
    /// Payload sent to the escalation channel as JSON.
    /// </summary>
    [Column("payload", TypeName = "jsonb")]
    public string? Payload { get; set; }

    /// <summary>
    /// Timestamp when the escalation was sent.
    /// </summary>
    [Column("sent_at")]
    public DateTime SentAt { get; set; }

    /// <summary>
    /// Result of the escalation: SUCCESS, FAILED, PARTIAL.
    /// </summary>
    [Column("result")]
    [Required]
    [MaxLength(20)]
    public string Result { get; set; } = string.Empty;

    /// <summary>
    /// Error message if escalation failed.
    /// </summary>
    [Column("error")]
    [MaxLength(2000)]
    public string? Error { get; set; }

    /// <summary>
    /// Reference ID returned by the escalation channel (e.g., Teams message ID, email ID).
    /// </summary>
    [Column("reference_id")]
    [MaxLength(200)]
    public string? ReferenceId { get; set; }

    /// <summary>
    /// Duration in milliseconds to send the escalation.
    /// </summary>
    [Column("duration_ms")]
    public int? DurationMs { get; set; }
}

/// <summary>
/// Escalation channel constants.
/// </summary>
public static class EscalationChannels
{
    public const string TEAMS = "Teams";
    public const string EMAIL = "Email";
    public const string CRM = "CRM";
    public const string SERVICE_BUS = "ServiceBus";
}

/// <summary>
/// Escalation result constants.
/// </summary>
public static class EscalationResults
{
    public const string SUCCESS = "SUCCESS";
    public const string FAILED = "FAILED";
    public const string PARTIAL = "PARTIAL";
}
