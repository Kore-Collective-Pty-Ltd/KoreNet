using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for notification outbox.
    /// Stores pending and sent notifications for reliable delivery.
    /// Per Section C of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("notification_outbox", Schema = "ops")]
    public class NotificationOutboxEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("notification_id")]
        [MaxLength(100)]
        public string NotificationId { get; set; } = string.Empty;

        [Column("kore_id")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("case_id")]
        public Guid? CaseId { get; set; }

        [Column("approval_request_id")]
        public Guid? ApprovalRequestId { get; set; }

        [Column("rule_execution_id")]
        public Guid? RuleExecutionId { get; set; }

        [Required]
        [Column("notification_type")]
        [MaxLength(50)]
        public string NotificationType { get; set; } = string.Empty;

        [Required]
        [Column("channel")]
        [MaxLength(50)]
        public string Channel { get; set; } = string.Empty;

        [Required]
        [Column("recipient")]
        [MaxLength(500)]
        public string Recipient { get; set; } = string.Empty;

        [Column("recipient_name")]
        [MaxLength(255)]
        public string? RecipientName { get; set; }

        [Column("recipient_role")]
        [MaxLength(100)]
        public string? RecipientRole { get; set; }

        [Required]
        [Column("subject")]
        [MaxLength(500)]
        public string Subject { get; set; } = string.Empty;

        [Required]
        [Column("body")]
        public string Body { get; set; } = string.Empty;

        [Column("body_format")]
        [MaxLength(20)]
        public string? BodyFormat { get; set; }

        [Column("template_id")]
        [MaxLength(100)]
        public string? TemplateId { get; set; }

        [Column("template_data_json")]
        public string? TemplateDataJson { get; set; }

        [Required]
        [Column("priority")]
        [MaxLength(20)]
        public string Priority { get; set; } = "NORMAL";

        [Required]
        [Column("status")]
        [MaxLength(20)]
        public string Status { get; set; } = "PENDING";

        [Column("scheduled_at")]
        public DateTime? ScheduledAt { get; set; }

        [Column("sent_at")]
        public DateTime? SentAt { get; set; }

        [Column("delivered_at")]
        public DateTime? DeliveredAt { get; set; }

        [Column("read_at")]
        public DateTime? ReadAt { get; set; }

        [Column("failed_at")]
        public DateTime? FailedAt { get; set; }

        [Column("failure_reason")]
        [MaxLength(2000)]
        public string? FailureReason { get; set; }

        [Column("retry_count")]
        public int RetryCount { get; set; } = 0;

        [Column("max_retries")]
        public int MaxRetries { get; set; } = 3;

        [Column("next_retry_at")]
        public DateTime? NextRetryAt { get; set; }

        [Column("external_message_id")]
        [MaxLength(255)]
        public string? ExternalMessageId { get; set; }

        [Column("external_status")]
        [MaxLength(50)]
        public string? ExternalStatus { get; set; }

        [Column("external_response_json")]
        public string? ExternalResponseJson { get; set; }

        [Column("attachments_json")]
        public string? AttachmentsJson { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Notification types.
    /// </summary>
    public static class NotificationTypes
    {
        public const string SLA_BREACH = "SLA_BREACH";
        public const string ESCALATION = "ESCALATION";
        public const string APPROVAL_REQUIRED = "APPROVAL_REQUIRED";
        public const string APPROVAL_GRANTED = "APPROVAL_GRANTED";
        public const string APPROVAL_REJECTED = "APPROVAL_REJECTED";
        public const string FREEZE_ACTIVATED = "FREEZE_ACTIVATED";
        public const string FREEZE_RELEASED = "FREEZE_RELEASED";
        public const string KILL_SWITCH = "KILL_SWITCH";
        public const string CASE_CREATED = "CASE_CREATED";
        public const string CASE_ESCALATED = "CASE_ESCALATED";
        public const string CASE_RESOLVED = "CASE_RESOLVED";
        public const string MISMATCH_DETECTED = "MISMATCH_DETECTED";
        public const string EVIDENCE_READY = "EVIDENCE_READY";
    }

    /// <summary>
    /// Notification channels.
    /// </summary>
    public static class NotificationChannels
    {
        public const string EMAIL = "EMAIL";
        public const string SMS = "SMS";
        public const string TEAMS = "TEAMS";
        public const string WEBHOOK = "WEBHOOK";
        public const string PUSH = "PUSH";
    }

    /// <summary>
    /// Notification status values.
    /// </summary>
    public static class NotificationStatus
    {
        public const string PENDING = "PENDING";
        public const string SCHEDULED = "SCHEDULED";
        public const string SENDING = "SENDING";
        public const string SENT = "SENT";
        public const string DELIVERED = "DELIVERED";
        public const string READ = "READ";
        public const string FAILED = "FAILED";
        public const string CANCELLED = "CANCELLED";
    }
}
