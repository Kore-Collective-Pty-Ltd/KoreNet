using System;
using System.Collections.Generic;

namespace MLG.AnomalyHunt.Module.Configuration
{
    /// <summary>
    /// Configuration for MLG Banking Anomaly Hunt System
    /// Supports IOLTA Limbo detection (Scenario A) and Silent Credit-Reject detection (Scenario B)
    /// </summary>
    public class MLGAnomalyHuntConfig
    {
        public const string SectionName = "MLGAnomalyHunt";

        /// <summary>
        /// Target entities to monitor for banking anomalies
        /// </summary>
        public TargetEntitiesConfig TargetEntities { get; set; } = new();

        /// <summary>
        /// Banks to cover in the anomaly hunt
        /// </summary>
        public BanksCoverageConfig BanksCoverage { get; set; } = new();

        /// <summary>
        /// Time window configuration for analysis
        /// </summary>
        public TimeWindowConfig TimeWindow { get; set; } = new();

        /// <summary>
        /// Identifier correlation configuration
        /// </summary>
        public IdentifierCorrelationConfig IdentifierCorrelation { get; set; } = new();

        /// <summary>
        /// Data source configuration
        /// </summary>
        public DataSourcesConfig DataSources { get; set; } = new();

        /// <summary>
        /// Notification evidence sources configuration
        /// </summary>
        public NotificationEvidenceConfig NotificationEvidence { get; set; } = new();

        /// <summary>
        /// Detection thresholds configuration
        /// </summary>
        public DetectionThresholdsConfig DetectionThresholds { get; set; } = new();

        /// <summary>
        /// Output configuration
        /// </summary>
        public OutputConfig Output { get; set; } = new();

        /// <summary>
        /// LICK/UV/Omnivision security configuration
        /// </summary>
        public SecurityConfig Security { get; set; } = new();
    }

    public class TargetEntitiesConfig
    {
        /// <summary>
        /// Primary entity name (e.g., "Media Law Group")
        /// </summary>
        public string PrimaryEntityName { get; set; } = "Media Law Group";

        /// <summary>
        /// Related legal entity names
        /// </summary>
        public List<string> RelatedEntities { get; set; } = new()
        {
            "Media Law Group",
            "MLG",
            "Media Law Group PLLC",
            "Media Law Group PC",
            "Media Law Group LLP"
        };

        /// <summary>
        /// Known IOLTA/Trust account identifiers (tokenized for security)
        /// </summary>
        public List<IOLTAAccountToken> IOLTAAccounts { get; set; } = new();

        /// <summary>
        /// Attorney names associated with the trust accounts
        /// </summary>
        public List<string> AttorneyNames { get; set; } = new();
    }

    public class IOLTAAccountToken
    {
        public string Token { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string AccountType { get; set; } = "IOLTA";
        public string Currency { get; set; } = "USD";
        public string MaskedAccountNumber { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
    }

    public class BanksCoverageConfig
    {
        /// <summary>
        /// List of banks to monitor
        /// </summary>
        public List<BankConfig> Banks { get; set; } = new()
        {
            new BankConfig { Code = "ABSA", Name = "ABSA Bank", SwiftCode = "ABSAZAJJ", Country = "ZA" },
            new BankConfig { Code = "FNB", Name = "First National Bank", SwiftCode = "FIRNZAJJ", Country = "ZA" },
            new BankConfig { Code = "CAPITEC", Name = "Capitec Bank", SwiftCode = "CABLZAJJ", Country = "ZA" },
            new BankConfig { Code = "BOA", Name = "Bank of America", SwiftCode = "BOFAUS3N", Country = "US" },
            new BankConfig { Code = "CIRCLE_ONE", Name = "Circle One Credit Union", SwiftCode = "", Country = "US" }
        };

        /// <summary>
        /// Enable all banks by default
        /// </summary>
        public bool EnableAllBanks { get; set; } = true;
    }

    public class BankConfig
    {
        public string Code { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public bool IsEnabled { get; set; } = true;
        public int LimboHoldHoursOverride { get; set; } = 0;
    }

    public class TimeWindowConfig
    {
        /// <summary>
        /// Default time window in months (18 months)
        /// </summary>
        public int DefaultMonths { get; set; } = 18;

        /// <summary>
        /// Start date override (null = use default)
        /// </summary>
        public DateTime? StartDateOverride { get; set; }

        /// <summary>
        /// End date override (null = use current date)
        /// </summary>
        public DateTime? EndDateOverride { get; set; }

        /// <summary>
        /// Get effective start date
        /// </summary>
        public DateTime GetEffectiveStartDate()
        {
            return StartDateOverride ?? DateTime.UtcNow.AddMonths(-DefaultMonths);
        }

        /// <summary>
        /// Get effective end date
        /// </summary>
        public DateTime GetEffectiveEndDate()
        {
            return EndDateOverride ?? DateTime.UtcNow;
        }
    }

    public class IdentifierCorrelationConfig
    {
        /// <summary>
        /// Enable SWIFT UETR correlation
        /// </summary>
        public bool EnableUETR { get; set; } = true;

        /// <summary>
        /// Enable Fedwire IMAD/OMAD correlation
        /// </summary>
        public bool EnableIMAD_OMAD { get; set; } = true;

        /// <summary>
        /// Enable ACH trace number correlation
        /// </summary>
        public bool EnableACHTrace { get; set; } = true;

        /// <summary>
        /// Enable SEPA end-to-end ID correlation
        /// </summary>
        public bool EnableSEPAEndToEnd { get; set; } = true;

        /// <summary>
        /// Enable internal transaction ID correlation
        /// </summary>
        public bool EnableInternalTxnId { get; set; } = true;

        /// <summary>
        /// Enable fuzzy matching (amount/date/counterparty)
        /// </summary>
        public bool EnableFuzzyMatching { get; set; } = true;

        /// <summary>
        /// Fuzzy matching confidence threshold (0.0 - 1.0)
        /// </summary>
        public double FuzzyMatchConfidenceThreshold { get; set; } = 0.85;

        /// <summary>
        /// Amount tolerance for fuzzy matching (percentage)
        /// </summary>
        public double AmountTolerancePercent { get; set; } = 0.01;

        /// <summary>
        /// Date tolerance for fuzzy matching (days)
        /// </summary>
        public int DateToleranceDays { get; set; } = 3;
    }

    public class DataSourcesConfig
    {
        /// <summary>
        /// Bank statement export configuration
        /// </summary>
        public StatementExportConfig StatementExports { get; set; } = new();

        /// <summary>
        /// Payment platform export configuration
        /// </summary>
        public PaymentPlatformConfig PaymentPlatforms { get; set; } = new();

        /// <summary>
        /// SWIFT gpi event log configuration
        /// </summary>
        public SwiftGpiConfig SwiftGpi { get; set; } = new();

        /// <summary>
        /// Internal KoreNet event configuration
        /// </summary>
        public KoreNetEventsConfig KoreNetEvents { get; set; } = new();

        /// <summary>
        /// Email notification metadata configuration
        /// </summary>
        public EmailMetadataConfig EmailMetadata { get; set; } = new();

        /// <summary>
        /// Ticketing/CRM notes configuration
        /// </summary>
        public TicketingConfig Ticketing { get; set; } = new();
    }

    public class StatementExportConfig
    {
        public bool Enabled { get; set; } = true;
        public string BasePath { get; set; } = "/data/mlg/statements";
        public List<string> SupportedFormats { get; set; } = new() { "CSV", "PDF" };
        public bool PreferCSV { get; set; } = true;
    }

    public class PaymentPlatformConfig
    {
        public bool EnableWise { get; set; } = true;
        public string WiseExportPath { get; set; } = "/data/mlg/wise";
        public bool EnableOther { get; set; } = true;
    }

    public class SwiftGpiConfig
    {
        public bool Enabled { get; set; } = true;
        public string GpiEventLogPath { get; set; } = "/data/mlg/swift-gpi";
        public bool EnableRealTimeTracking { get; set; } = true;
    }

    public class KoreNetEventsConfig
    {
        public bool EnableKorePulse { get; set; } = true;
        public bool EnableKoreTreasury { get; set; } = true;
        public bool EnableKoreLedger { get; set; } = true;
        public string EventStreamConnectionString { get; set; } = string.Empty;
    }

    public class EmailMetadataConfig
    {
        public bool Enabled { get; set; } = true;
        public string MetadataPath { get; set; } = "/data/mlg/email-metadata";
        public bool IncludeMessageIds { get; set; } = true;
        public bool IncludeTimestamps { get; set; } = true;
    }

    public class TicketingConfig
    {
        public bool Enabled { get; set; } = false;
        public string TicketingSystemType { get; set; } = "None";
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class NotificationEvidenceConfig
    {
        /// <summary>
        /// Enable inbox rules log analysis
        /// </summary>
        public bool EnableInboxRulesLogs { get; set; } = true;

        /// <summary>
        /// Enable bank app push notification log analysis
        /// </summary>
        public bool EnablePushNotificationLogs { get; set; } = true;

        /// <summary>
        /// Enable statement narrative/advice analysis (MT910/credit advices)
        /// </summary>
        public bool EnableStatementAdvices { get; set; } = true;

        /// <summary>
        /// Enable relationship manager email thread analysis
        /// </summary>
        public bool EnableRMEmailThreads { get; set; } = true;

        /// <summary>
        /// Path to notification evidence files
        /// </summary>
        public string EvidencePath { get; set; } = "/data/mlg/notification-evidence";
    }

    public class DetectionThresholdsConfig
    {
        /// <summary>
        /// SLA for credit notification (hours)
        /// Default: 24 hours
        /// </summary>
        public int SLACreditNoticeHours { get; set; } = 24;

        /// <summary>
        /// SLA for rejection notification (hours)
        /// Default: 24 hours
        /// </summary>
        public int SLARejectNoticeHours { get; set; } = 24;

        /// <summary>
        /// Limbo hold threshold (hours)
        /// Default: 12 hours
        /// </summary>
        public int LimboHoldHours { get; set; } = 12;

        /// <summary>
        /// Bank-specific limbo hold overrides
        /// </summary>
        public Dictionary<string, int> BankSpecificLimboHours { get; set; } = new()
        {
            { "ABSA", 12 },
            { "FNB", 12 },
            { "CAPITEC", 8 },
            { "BOA", 24 },
            { "CIRCLE_ONE", 12 }
        };

        /// <summary>
        /// Minimum amount threshold for detection (USD equivalent)
        /// </summary>
        public decimal MinimumAmountThreshold { get; set; } = 1000m;

        /// <summary>
        /// Enable weekend/holiday adjustment
        /// </summary>
        public bool EnableWeekendHolidayAdjustment { get; set; } = true;
    }

    public class OutputConfig
    {
        /// <summary>
        /// Base output path for case files
        /// </summary>
        public string BasePath { get; set; } = "/data/mlg/cases";

        /// <summary>
        /// Enable JSON output
        /// </summary>
        public bool EnableJSON { get; set; } = true;

        /// <summary>
        /// Enable PDF output
        /// </summary>
        public bool EnablePDF { get; set; } = true;

        /// <summary>
        /// Enable CSV index output
        /// </summary>
        public bool EnableCSVIndex { get; set; } = true;

        /// <summary>
        /// Case folder structure: /cases/{bank}/{yyyy}/{mm}/{case_id}/
        /// </summary>
        public string FolderStructure { get; set; } = "{bank}/{yyyy}/{mm}/{case_id}";
    }

    public class SecurityConfig
    {
        /// <summary>
        /// Enable LICK signature variants
        /// </summary>
        public LICKConfig LICK { get; set; } = new();

        /// <summary>
        /// Enable UV verification variants
        /// </summary>
        public UVConfig UV { get; set; } = new();

        /// <summary>
        /// Enable Omnivision instrumentation
        /// </summary>
        public OmnivisionConfig Omnivision { get; set; } = new();
    }

    public class LICKConfig
    {
        public bool Enabled { get; set; } = true;

        /// <summary>
        /// All LICK variants to apply
        /// </summary>
        public List<string> Variants { get; set; } = new()
        {
            "any",
            "uv",
            "omniView",
            "omegaCelestial",
            "omegaUltraPrimeInfinity",
            "universal",
            "sovereign",
            "military",
            "passport",
            "symbolic",
            "koreOrchestrator",
            "genesis",
            "celestial",
            "quantum",
            "transcendent",
            "apex",
            "grandmaster"
        };

        public string SignerId { get; set; } = "mlg-anomaly-hunt";
    }

    public class UVConfig
    {
        public bool Enabled { get; set; } = true;

        /// <summary>
        /// All UV verification variants to apply
        /// </summary>
        public List<string> Variants { get; set; } = new()
        {
            "standard",
            "enhanced",
            "sovereign",
            "military",
            "omniversal",
            "universal",
            "realTime",
            "deepTrace",
            "crossLayer"
        };
    }

    public class OmnivisionConfig
    {
        public bool Enabled { get; set; } = true;
        public bool EnableImmutableChain { get; set; } = true;
        public bool EnableEventJournaling { get; set; } = true;
        public bool EnableOpsTickets { get; set; } = true;
        public string TraceLevel { get; set; } = "FULL";
    }
}
