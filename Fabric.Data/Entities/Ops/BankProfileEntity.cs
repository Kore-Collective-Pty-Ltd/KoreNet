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
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("BankCode")]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        [Column("BankName")]
        [MaxLength(200)]
        public string BankName { get; set; } = string.Empty;

        [Column("SwiftBic")]
        [MaxLength(11)]
        public string? SwiftBic { get; set; }

        [Column("CountryCode")]
        [MaxLength(3)]
        public string? CountryCode { get; set; }

        [Required]
        [Column("FeedType")]
        [MaxLength(50)]
        public string FeedType { get; set; } = "MT940";

        [Column("FeedSource")]
        [MaxLength(50)]
        public string? FeedSource { get; set; }

        [Column("FeedEndpoint")]
        [MaxLength(500)]
        public string? FeedEndpoint { get; set; }

        [Column("FeedCredentialsKeyVaultRef")]
        [MaxLength(200)]
        public string? FeedCredentialsKeyVaultRef { get; set; }

        [Column("FeedPollingIntervalMinutes")]
        public int FeedPollingIntervalMinutes { get; set; } = 15;

        [Column("FeedTimezone")]
        [MaxLength(50)]
        public string? FeedTimezone { get; set; }

        [Required]
        [Column("SlaProviderAckMinutes")]
        public int SlaProviderAckMinutes { get; set; } = 30;

        [Required]
        [Column("SlaBankCreditMinutes")]
        public int SlaBankCreditMinutes { get; set; } = 240;

        [Required]
        [Column("SlaStatementMinutes")]
        public int SlaStatementMinutes { get; set; } = 1440;

        [Required]
        [Column("SlaResolutionMinutes")]
        public int SlaResolutionMinutes { get; set; } = 2880;

        [Column("CorrelationOrderJson")]
        public string? CorrelationOrderJson { get; set; }

        [Column("ParsingRegexJson")]
        public string? ParsingRegexJson { get; set; }

        [Column("EscalationMatrixJson")]
        public string? EscalationMatrixJson { get; set; }

        [Column("CircuitBreakerEnabled")]
        public bool CircuitBreakerEnabled { get; set; } = true;

        [Column("CircuitBreakerFailureThreshold")]
        public int CircuitBreakerFailureThreshold { get; set; } = 5;

        [Column("CircuitBreakerRecoveryTimeoutSeconds")]
        public int CircuitBreakerRecoveryTimeoutSeconds { get; set; } = 300;

        [Column("CircuitBreakerState")]
        [MaxLength(20)]
        public string? CircuitBreakerState { get; set; }

        [Column("CircuitBreakerLastFailureAt")]
        public DateTime? CircuitBreakerLastFailureAt { get; set; }

        [Column("CircuitBreakerFailureCount")]
        public int CircuitBreakerFailureCount { get; set; } = 0;

        [Column("MaxTransactionAmount")]
        [Precision(18, 4)]
        public decimal? MaxTransactionAmount { get; set; }

        [Column("DailyLimit")]
        [Precision(18, 4)]
        public decimal? DailyLimit { get; set; }

        [Column("SupportedCurrenciesJson")]
        public string? SupportedCurrenciesJson { get; set; }

        [Column("NotificationChannelsJson")]
        public string? NotificationChannelsJson { get; set; }

        [Column("ContactEmail")]
        [MaxLength(200)]
        public string? ContactEmail { get; set; }

        [Column("ContactPhone")]
        [MaxLength(50)]
        public string? ContactPhone { get; set; }

        [Column("OperationsHoursJson")]
        public string? OperationsHoursJson { get; set; }

        [Column("HolidayCalendarJson")]
        public string? HolidayCalendarJson { get; set; }

        [Required]
        [Column("IsActive")]
        public bool IsActive { get; set; } = true;

        [Column("DeactivatedAt")]
        public DateTime? DeactivatedAt { get; set; }

        [Column("DeactivatedReason")]
        [MaxLength(500)]
        public string? DeactivatedReason { get; set; }

        [Column("MetadataJson")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Column("CreatedBy")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        [Column("UpdatedBy")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("RowVersion")]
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
