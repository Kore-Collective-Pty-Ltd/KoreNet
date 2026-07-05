using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for bank profiles.
    /// Stores bank-specific configuration for Sentinel and Logic Apps.
    /// Per Section E of KoreNet Ops Control Plane specification.
    /// Banks: FNB, ABSA, NEDBANK, INVESTEC
    /// </summary>
    [Table("bank_profile", Schema = "ops")]
    public class BankProfileEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("bank_code")]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        [Column("bank_name")]
        [MaxLength(255)]
        public string BankName { get; set; } = string.Empty;

        [Column("swift_bic")]
        [MaxLength(11)]
        public string? SwiftBic { get; set; }

        [Column("country_code")]
        [MaxLength(2)]
        public string? CountryCode { get; set; }

        [Required]
        [Column("feed_type")]
        [MaxLength(50)]
        public string FeedType { get; set; } = "MT940";

        [Column("feed_source")]
        [MaxLength(50)]
        public string? FeedSource { get; set; }

        [Column("feed_endpoint")]
        [MaxLength(500)]
        public string? FeedEndpoint { get; set; }

        [Column("feed_credentials_key_vault_ref")]
        [MaxLength(255)]
        public string? FeedCredentialsKeyVaultRef { get; set; }

        [Column("feed_polling_interval_minutes")]
        public int FeedPollingIntervalMinutes { get; set; } = 15;

        [Column("feed_timezone")]
        [MaxLength(50)]
        public string? FeedTimezone { get; set; }

        [Required]
        [Column("sla_provider_ack_minutes")]
        public int SlaProviderAckMinutes { get; set; } = 30;

        [Required]
        [Column("sla_bank_credit_minutes")]
        public int SlaBankCreditMinutes { get; set; } = 240;

        [Required]
        [Column("sla_statement_minutes")]
        public int SlaStatementMinutes { get; set; } = 1440;

        [Required]
        [Column("sla_resolution_minutes")]
        public int SlaResolutionMinutes { get; set; } = 2880;

        [Column("correlation_order_json")]
        public string? CorrelationOrderJson { get; set; }

        [Column("parsing_regex_json")]
        public string? ParsingRegexJson { get; set; }

        [Column("escalation_matrix_json")]
        public string? EscalationMatrixJson { get; set; }

        [Column("circuit_breaker_enabled")]
        public bool CircuitBreakerEnabled { get; set; } = true;

        [Column("circuit_breaker_failure_threshold")]
        public int CircuitBreakerFailureThreshold { get; set; } = 5;

        [Column("circuit_breaker_recovery_timeout_seconds")]
        public int CircuitBreakerRecoveryTimeoutSeconds { get; set; } = 300;

        [Column("circuit_breaker_state")]
        [MaxLength(20)]
        public string? CircuitBreakerState { get; set; }

        [Column("circuit_breaker_last_failure_at")]
        public DateTime? CircuitBreakerLastFailureAt { get; set; }

        [Column("circuit_breaker_failure_count")]
        public int CircuitBreakerFailureCount { get; set; } = 0;

        [Column("max_transaction_amount")]
        [Precision(18, 4)]
        public decimal? MaxTransactionAmount { get; set; }

        [Column("daily_limit")]
        [Precision(18, 4)]
        public decimal? DailyLimit { get; set; }

        [Column("supported_currencies_json")]
        public string? SupportedCurrenciesJson { get; set; }

        [Column("notification_channels_json")]
        public string? NotificationChannelsJson { get; set; }

        [Column("contact_email")]
        [MaxLength(255)]
        public string? ContactEmail { get; set; }

        [Column("contact_phone")]
        [MaxLength(50)]
        public string? ContactPhone { get; set; }

        [Column("operations_hours_json")]
        public string? OperationsHoursJson { get; set; }

        [Column("holiday_calendar_json")]
        public string? HolidayCalendarJson { get; set; }

        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("deactivated_at")]
        public DateTime? DeactivatedAt { get; set; }

        [Column("deactivated_reason")]
        [MaxLength(500)]
        public string? DeactivatedReason { get; set; }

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

    /// <summary>
    /// Bank feed types supported by the system.
    /// </summary>
    public static class BankFeedTypes
    {
        public const string MT940 = "MT940";
        public const string MT942 = "MT942";
        public const string MT950 = "MT950";
        public const string CAMT052 = "CAMT052";
        public const string CAMT053 = "CAMT053";
        public const string API = "API";
    }

    /// <summary>
    /// Bank feed sources.
    /// </summary>
    public static class BankFeedSources
    {
        public const string SFTP = "SFTP";
        public const string API = "API";
        public const string BLOB = "BLOB";
        public const string EMAIL = "EMAIL";
    }
}
