using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace PaymentFinality.Module.Entities
{
    /// <summary>
    /// Sentinel alert entity for Settlement and Posting Sentinels.
    /// 
    /// Settlement Sentinel monitors:
    /// - MT202 / CHIPS / Fedwire reports
    /// - Nostro balances
    /// - External settlement confirmations
    /// 
    /// Posting Sentinel monitors:
    /// - MT910 / MT950
    /// - Core banking GL credits
    /// - Customer sub-ledger updates
    /// 
    /// If settlement/posting not confirmed within SLA:
    /// - Auto-escalate
    /// - Block downstream assumptions
    /// - Generate ops incident
    /// - Freeze customer-facing status
    /// - Generate audit log entry
    /// </summary>
    [Table("sentinel_alert", Schema = "finality")]
    [Index(nameof(PaymentFinalityId))]
    [Index(nameof(KoreId))]
    [Index(nameof(SentinelType))]
    [Index(nameof(AlertType))]
    [Index(nameof(Status))]
    [Index(nameof(EscalationLevel))]
    [Index(nameof(CreatedAt))]
    public class SentinelAlertEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment finality record</summary>
        [Required]
        [Column("payment_finality_id")]
        public Guid PaymentFinalityId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Correlation ID for distributed tracing</summary>
        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        /// <summary>
        /// Sentinel type: SETTLEMENT, POSTING
        /// </summary>
        [Required]
        [Column("sentinel_type")]
        [MaxLength(30)]
        public string SentinelType { get; set; } = SentinelTypes.SETTLEMENT;

        /// <summary>
        /// Alert type: SLA_BREACH, MISSING_CONFIRMATION, MISMATCH, SUSPICIOUS_ACTIVITY
        /// </summary>
        [Required]
        [Column("alert_type")]
        [MaxLength(50)]
        public string AlertType { get; set; } = SentinelAlertTypes.SLA_BREACH;

        /// <summary>
        /// Alert severity: LOW, MEDIUM, HIGH, CRITICAL
        /// </summary>
        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = AlertSeverity.HIGH;

        #region Alert Details

        /// <summary>Alert title</summary>
        [Required]
        [Column("title")]
        [MaxLength(255)]
        public string Title { get; set; } = string.Empty;

        /// <summary>Alert description</summary>
        [Column("description")]
        [MaxLength(2000)]
        public string? Description { get; set; }

        /// <summary>Expected state that was not achieved</summary>
        [Column("expected_state")]
        [MaxLength(50)]
        public string? ExpectedState { get; set; }

        /// <summary>Actual state observed</summary>
        [Column("actual_state")]
        [MaxLength(50)]
        public string? ActualState { get; set; }

        /// <summary>SLA deadline that was breached</summary>
        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        /// <summary>Time elapsed since SLA deadline (minutes)</summary>
        [Column("sla_breach_minutes")]
        public int? SlaBreachMinutes { get; set; }

        #endregion

        #region Status and Escalation

        /// <summary>
        /// Alert status: OPEN, ACKNOWLEDGED, IN_PROGRESS, ESCALATED, RESOLVED, CLOSED
        /// </summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = SentinelAlertStatus.OPEN;

        /// <summary>Current escalation level (0-5)</summary>
        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        /// <summary>Escalation target: OPS, TREASURY, COMPLIANCE, EXECUTIVE, REGULATORY</summary>
        [Column("escalation_target")]
        [MaxLength(30)]
        public string? EscalationTarget { get; set; }

        /// <summary>Escalation sent timestamp</summary>
        [Column("escalated_at")]
        public DateTime? EscalatedAt { get; set; }

        /// <summary>Escalation acknowledged</summary>
        [Column("escalation_acknowledged")]
        public bool EscalationAcknowledged { get; set; } = false;

        /// <summary>Escalation acknowledged by</summary>
        [Column("escalation_acknowledged_by")]
        [MaxLength(100)]
        public string? EscalationAcknowledgedBy { get; set; }

        /// <summary>Escalation acknowledged at</summary>
        [Column("escalation_acknowledged_at")]
        public DateTime? EscalationAcknowledgedAt { get; set; }

        #endregion

        #region Actions Taken

        /// <summary>Downstream assumptions blocked</summary>
        [Column("downstream_blocked")]
        public bool DownstreamBlocked { get; set; } = false;

        /// <summary>Downstream blocked at</summary>
        [Column("downstream_blocked_at")]
        public DateTime? DownstreamBlockedAt { get; set; }

        /// <summary>Customer-facing status frozen</summary>
        [Column("customer_status_frozen")]
        public bool CustomerStatusFrozen { get; set; } = false;

        /// <summary>Customer status frozen at</summary>
        [Column("customer_status_frozen_at")]
        public DateTime? CustomerStatusFrozenAt { get; set; }

        /// <summary>Ops incident generated</summary>
        [Column("ops_incident_generated")]
        public bool OpsIncidentGenerated { get; set; } = false;

        /// <summary>Ops incident ID</summary>
        [Column("ops_incident_id")]
        [MaxLength(100)]
        public string? OpsIncidentId { get; set; }

        /// <summary>Evidence pack generated</summary>
        [Column("evidence_pack_generated")]
        public bool EvidencePackGenerated { get; set; } = false;

        /// <summary>Evidence pack ID</summary>
        [Column("evidence_pack_id")]
        public Guid? EvidencePackId { get; set; }

        #endregion

        #region Resolution

        /// <summary>Alert resolved</summary>
        [Column("resolved")]
        public bool Resolved { get; set; } = false;

        /// <summary>Resolution timestamp</summary>
        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        /// <summary>Resolution type: AUTO_RESOLVED, MANUAL_RESOLUTION, FALSE_POSITIVE, ESCALATED_EXTERNALLY</summary>
        [Column("resolution_type")]
        [MaxLength(30)]
        public string? ResolutionType { get; set; }

        /// <summary>Resolution notes</summary>
        [Column("resolution_notes")]
        [MaxLength(1000)]
        public string? ResolutionNotes { get; set; }

        /// <summary>Resolved by</summary>
        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        #endregion

        #region Monitoring Details

        /// <summary>What was being monitored</summary>
        [Column("monitored_artifact")]
        [MaxLength(100)]
        public string? MonitoredArtifact { get; set; }

        /// <summary>Monitored artifact type: MT202, MT910, MT950, IMAD, OMAD, GL_POSTING, SUBLEDGER_POSTING</summary>
        [Column("monitored_artifact_type")]
        [MaxLength(50)]
        public string? MonitoredArtifactType { get; set; }

        /// <summary>Last check timestamp</summary>
        [Column("last_checked_at")]
        public DateTime? LastCheckedAt { get; set; }

        /// <summary>Check count</summary>
        [Column("check_count")]
        public int CheckCount { get; set; } = 0;

        /// <summary>Next check scheduled</summary>
        [Column("next_check_at")]
        public DateTime? NextCheckAt { get; set; }

        #endregion

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Audit hash for integrity verification</summary>
        [Column("audit_hash")]
        [MaxLength(128)]
        public string? AuditHash { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>User/system that created this record</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>User/system that last updated this record</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to PaymentFinality</summary>
        [ForeignKey(nameof(PaymentFinalityId))]
        public virtual PaymentFinalityEntity? PaymentFinality { get; set; }
    }

    /// <summary>
    /// Sentinel types.
    /// </summary>
    public static class SentinelTypes
    {
        /// <summary>
        /// Settlement Sentinel - monitors interbank settlement.
        /// Watches: MT202, CHIPS, Fedwire, nostro balances, external confirmations.
        /// </summary>
        public const string SETTLEMENT = "SETTLEMENT";

        /// <summary>
        /// Posting Sentinel - monitors GL and sub-ledger posting.
        /// Watches: MT910, MT950, GL credits, sub-ledger updates.
        /// </summary>
        public const string POSTING = "POSTING";

        public static readonly string[] AllTypes = new[] { SETTLEMENT, POSTING };

        public static bool IsValidType(string type) => AllTypes.Contains(type);
    }

    /// <summary>
    /// Sentinel alert types.
    /// </summary>
    public static class SentinelAlertTypes
    {
        public const string SLA_BREACH = "SLA_BREACH";
        public const string MISSING_CONFIRMATION = "MISSING_CONFIRMATION";
        public const string MISMATCH = "MISMATCH";
        public const string SUSPICIOUS_ACTIVITY = "SUSPICIOUS_ACTIVITY";
        public const string SETTLEMENT_NOT_CONFIRMED = "SETTLEMENT_NOT_CONFIRMED";
        public const string POSTING_NOT_CONFIRMED = "POSTING_NOT_CONFIRMED";
        public const string NOSTRO_NOT_CREDITED = "NOSTRO_NOT_CREDITED";
        public const string GL_NOT_POSTED = "GL_NOT_POSTED";
        public const string SUBLEDGER_NOT_POSTED = "SUBLEDGER_NOT_POSTED";
        public const string RECONCILIATION_FAILED = "RECONCILIATION_FAILED";

        public static readonly string[] AllTypes = new[]
        {
            SLA_BREACH, MISSING_CONFIRMATION, MISMATCH, SUSPICIOUS_ACTIVITY,
            SETTLEMENT_NOT_CONFIRMED, POSTING_NOT_CONFIRMED, NOSTRO_NOT_CREDITED,
            GL_NOT_POSTED, SUBLEDGER_NOT_POSTED, RECONCILIATION_FAILED
        };

        public static bool IsValidType(string type) => AllTypes.Contains(type);
    }

    /// <summary>
    /// Alert severity levels.
    /// </summary>
    public static class AlertSeverity
    {
        public const string LOW = "LOW";
        public const string MEDIUM = "MEDIUM";
        public const string HIGH = "HIGH";
        public const string CRITICAL = "CRITICAL";

        public static readonly string[] AllLevels = new[] { LOW, MEDIUM, HIGH, CRITICAL };

        public static bool IsValidLevel(string level) => AllLevels.Contains(level);
    }

    /// <summary>
    /// Sentinel alert status values.
    /// </summary>
    public static class SentinelAlertStatus
    {
        public const string OPEN = "OPEN";
        public const string ACKNOWLEDGED = "ACKNOWLEDGED";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string ESCALATED = "ESCALATED";
        public const string RESOLVED = "RESOLVED";
        public const string CLOSED = "CLOSED";

        public static readonly string[] AllStatuses = new[]
        {
            OPEN, ACKNOWLEDGED, IN_PROGRESS, ESCALATED, RESOLVED, CLOSED
        };

        public static bool IsValidStatus(string status) => AllStatuses.Contains(status);
    }

    /// <summary>
    /// Escalation targets for sentinel alerts.
    /// </summary>
    public static class EscalationTargets
    {
        public const string OPS = "OPS";
        public const string TREASURY = "TREASURY";
        public const string COMPLIANCE = "COMPLIANCE";
        public const string EXECUTIVE = "EXECUTIVE";
        public const string REGULATORY = "REGULATORY";

        public static readonly string[] AllTargets = new[]
        {
            OPS, TREASURY, COMPLIANCE, EXECUTIVE, REGULATORY
        };

        public static bool IsValidTarget(string target) => AllTargets.Contains(target);

        /// <summary>
        /// Get escalation target for a given escalation level.
        /// </summary>
        public static string GetTargetForLevel(int level) => level switch
        {
            0 => OPS,
            1 => OPS,
            2 => TREASURY,
            3 => COMPLIANCE,
            4 => EXECUTIVE,
            5 => REGULATORY,
            _ => REGULATORY
        };
    }

    /// <summary>
    /// Monitored artifact types for sentinels.
    /// </summary>
    public static class MonitoredArtifactTypes
    {
        // Settlement artifacts
        public const string MT202 = "MT202";
        public const string MT202COV = "MT202COV";
        public const string FEDWIRE_IMAD = "FEDWIRE_IMAD";
        public const string FEDWIRE_OMAD = "FEDWIRE_OMAD";
        public const string CHIPS = "CHIPS";
        public const string TARGET2 = "TARGET2";
        public const string SEPA = "SEPA";
        public const string NOSTRO_STATEMENT = "NOSTRO_STATEMENT";

        // Posting artifacts
        public const string MT910 = "MT910";
        public const string MT950 = "MT950";
        public const string GL_POSTING = "GL_POSTING";
        public const string SUBLEDGER_POSTING = "SUBLEDGER_POSTING";
        public const string CAMT053 = "CAMT053";
        public const string CAMT054 = "CAMT054";

        public static readonly string[] SettlementArtifacts = new[]
        {
            MT202, MT202COV, FEDWIRE_IMAD, FEDWIRE_OMAD, CHIPS, TARGET2, SEPA, NOSTRO_STATEMENT
        };

        public static readonly string[] PostingArtifacts = new[]
        {
            MT910, MT950, GL_POSTING, SUBLEDGER_POSTING, CAMT053, CAMT054
        };

        public static bool IsSettlementArtifact(string type) => SettlementArtifacts.Contains(type);
        public static bool IsPostingArtifact(string type) => PostingArtifacts.Contains(type);
    }
}
