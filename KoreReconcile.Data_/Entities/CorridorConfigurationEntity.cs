using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for storing corridor-specific SLA and configuration settings.
    /// </summary>
    [Table("reconcile_corridor_configuration", Schema = "reconcile")]
    [Index(nameof(CorridorCode), IsUnique = true)]
    [Index(nameof(SenderBankCode))]
    [Index(nameof(BeneficiaryBankCode))]
    [Index(nameof(IsActive))]
    public class CorridorConfigurationEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("corridor_code")]
        [MaxLength(50)]
        public string CorridorCode { get; set; } = string.Empty;

        [Required]
        [Column("corridor_name")]
        [MaxLength(255)]
        public string CorridorName { get; set; } = string.Empty;

        [Column("description")]
        [MaxLength(1000)]
        public string? Description { get; set; }

        [Column("sender_bank_code")]
        [MaxLength(20)]
        public string? SenderBankCode { get; set; }

        [Column("sender_bank_name")]
        [MaxLength(255)]
        public string? SenderBankName { get; set; }

        [Column("correspondent_bank_code")]
        [MaxLength(20)]
        public string? CorrespondentBankCode { get; set; }

        [Column("correspondent_bank_name")]
        [MaxLength(255)]
        public string? CorrespondentBankName { get; set; }

        [Column("beneficiary_bank_code")]
        [MaxLength(20)]
        public string? BeneficiaryBankCode { get; set; }

        [Column("beneficiary_bank_name")]
        [MaxLength(255)]
        public string? BeneficiaryBankName { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Column("country_code")]
        [MaxLength(2)]
        public string? CountryCode { get; set; }

        [Column("region")]
        [MaxLength(50)]
        public string? Region { get; set; }

        [Required]
        [Column("sla_ack_to_debit_minutes")]
        public int SlaAckToDebitMinutes { get; set; } = 120;

        [Required]
        [Column("sla_debit_to_inbound_minutes")]
        public int SlaDebitToInboundMinutes { get; set; } = 360;

        [Required]
        [Column("sla_inbound_to_credit_minutes")]
        public int SlaInboundToCreditMinutes { get; set; } = 120;

        [Required]
        [Column("sla_total_max_minutes")]
        public int SlaTotalMaxMinutes { get; set; } = 1440;

        [Required]
        [Column("sla_high_severity_escalation_minutes")]
        public int SlaHighSeverityEscalationMinutes { get; set; } = 1440;

        [Column("use_business_hours")]
        public bool UseBusinessHours { get; set; } = false;

        [Column("business_hours_start")]
        public TimeOnly? BusinessHoursStart { get; set; }

        [Column("business_hours_end")]
        public TimeOnly? BusinessHoursEnd { get; set; }

        [Column("business_hours_timezone")]
        [MaxLength(50)]
        public string? BusinessHoursTimezone { get; set; }

        [Column("exclude_weekends")]
        public bool ExcludeWeekends { get; set; } = false;

        [Column("holiday_dates")]
        public DateTime[]? HolidayDates { get; set; }

        [Column("poll_interval_seconds")]
        public int PollIntervalSeconds { get; set; } = 300;

        [Column("max_poll_attempts")]
        public int MaxPollAttempts { get; set; } = 100;

        [Column("retry_delay_seconds")]
        public int RetryDelaySeconds { get; set; } = 60;

        [Column("max_retry_attempts")]
        public int MaxRetryAttempts { get; set; } = 3;

        [Column("circuit_breaker_threshold")]
        public int CircuitBreakerThreshold { get; set; } = 5;

        [Column("circuit_breaker_timeout_seconds")]
        public int CircuitBreakerTimeoutSeconds { get; set; } = 300;

        [Column("message_ack_connector")]
        [MaxLength(100)]
        public string? MessageAckConnector { get; set; }

        [Column("nostro_connector")]
        [MaxLength(100)]
        public string? NostroConnector { get; set; }

        [Column("gpi_connector")]
        [MaxLength(100)]
        public string? GpiConnector { get; set; }

        [Column("inbound_visibility_connector")]
        [MaxLength(100)]
        public string? InboundVisibilityConnector { get; set; }

        [Column("escalation_email")]
        [MaxLength(255)]
        public string? EscalationEmail { get; set; }

        [Column("escalation_webhook_url")]
        [MaxLength(500)]
        public string? EscalationWebhookUrl { get; set; }

        [Column("escalation_teams_channel")]
        [MaxLength(255)]
        public string? EscalationTeamsChannel { get; set; }

        [Column("auto_escalate")]
        public bool AutoEscalate { get; set; } = true;

        [Column("auto_close_on_settlement")]
        public bool AutoCloseOnSettlement { get; set; } = true;

        [Column("require_manual_ack")]
        public bool RequireManualAck { get; set; } = false;

        [Column("duplicate_detection_enabled")]
        public bool DuplicateDetectionEnabled { get; set; } = true;

        [Column("duplicate_guard_expiry_hours")]
        public int DuplicateGuardExpiryHours { get; set; } = 168;

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("priority")]
        public int Priority { get; set; } = 100;

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
