namespace KoreNet.Shared.Contracts.Models;

/// <summary>
/// Bank profile configuration model.
/// Mirrors the /config/banks/_schema.yaml structure.
/// Adding a new bank requires only creating a new YAML config file - no code changes.
/// </summary>
public class BankProfile
{
    /// <summary>
    /// Unique bank identifier code (e.g., FNB, ABSA, HSBC_DE).
    /// </summary>
    public string BankCode { get; set; } = string.Empty;

    /// <summary>
    /// Full legal name of the bank.
    /// </summary>
    public string BankName { get; set; } = string.Empty;

    /// <summary>
    /// SWIFT/BIC code for international transfers.
    /// </summary>
    public string SwiftCode { get; set; } = string.Empty;

    /// <summary>
    /// Jurisdiction and regulatory information.
    /// </summary>
    public JurisdictionConfig Jurisdiction { get; set; } = new();

    /// <summary>
    /// Ledger model configuration.
    /// </summary>
    public LedgerModelConfig LedgerModel { get; set; } = new();

    /// <summary>
    /// Debit source configuration.
    /// </summary>
    public DebitSourceConfig DebitSource { get; set; } = new();

    /// <summary>
    /// Credit GL guidance configuration.
    /// </summary>
    public CreditGLGuidanceConfig CreditGLGuidance { get; set; } = new();

    /// <summary>
    /// Prohibited routes configuration.
    /// </summary>
    public ProhibitedRoutesConfig ProhibitedRoutes { get; set; } = new();

    /// <summary>
    /// Posting SLA configuration.
    /// </summary>
    public PostingSLAConfig PostingSLA { get; set; } = new();

    /// <summary>
    /// Sentinel thresholds configuration.
    /// </summary>
    public SentinelThresholdsConfig SentinelThresholds { get; set; } = new();

    /// <summary>
    /// Artifact wording configuration.
    /// </summary>
    public ArtefactWordingConfig ArtefactWording { get; set; } = new();

    /// <summary>
    /// Payment rails configuration.
    /// </summary>
    public List<PaymentRailConfig> PaymentRails { get; set; } = new();

    /// <summary>
    /// Integration configuration.
    /// </summary>
    public IntegrationConfig Integration { get; set; } = new();
}

public class JurisdictionConfig
{
    public string Country { get; set; } = string.Empty;
    public string Regulator { get; set; } = string.Empty;
    public string Region { get; set; } = string.Empty;
    public string Timezone { get; set; } = string.Empty;
    public List<string> ComplianceFrameworks { get; set; } = new();
}

public class LedgerModelConfig
{
    public string Type { get; set; } = string.Empty;
    public string AccountingStandard { get; set; } = string.Empty;
    public string BaseCurrency { get; set; } = string.Empty;
    public List<string> SupportedCurrencies { get; set; } = new();
    public string ReconciliationMode { get; set; } = string.Empty;
    public List<string> LedgerSyncTargets { get; set; } = new();
}

public class DebitSourceConfig
{
    public string PrimarySource { get; set; } = string.Empty;
    public string? FallbackSource { get; set; }
    public bool PrefundingRequired { get; set; }
    public decimal MinimumBalance { get; set; }
    public bool OverdraftAllowed { get; set; }
    public decimal? OverdraftLimit { get; set; }
}

public class CreditGLGuidanceConfig
{
    public string DefaultCreditGL { get; set; } = string.Empty;
    public Dictionary<string, string> GlMappings { get; set; } = new();
    public List<PostingRuleConfig> PostingRules { get; set; } = new();
}

public class PostingRuleConfig
{
    public string TransactionType { get; set; } = string.Empty;
    public string GlCode { get; set; } = string.Empty;
    public bool RequiresApproval { get; set; }
    public decimal ApprovalThreshold { get; set; }
}

public class ProhibitedRoutesConfig
{
    public List<string> BlockedCountries { get; set; } = new();
    public List<string> BlockedBanks { get; set; } = new();
    public List<string> BlockedTransactionTypes { get; set; } = new();
    public List<string> SanctionsLists { get; set; } = new();
    public List<string> HighRiskJurisdictions { get; set; } = new();
}

public class PostingSLAConfig
{
    public PaymentSLAConfig DomesticPayments { get; set; } = new();
    public PaymentSLAConfig InternationalPayments { get; set; } = new();
    public List<SettlementWindowConfig> SettlementWindows { get; set; } = new();
}

public class PaymentSLAConfig
{
    public string StandardSLA { get; set; } = string.Empty;
    public string ExpressSLA { get; set; } = string.Empty;
    public string CutoffTime { get; set; } = string.Empty;
}

public class SettlementWindowConfig
{
    public string Name { get; set; } = string.Empty;
    public string StartTime { get; set; } = string.Empty;
    public string EndTime { get; set; } = string.Empty;
    public List<int> DaysOfWeek { get; set; } = new();
}

public class SentinelThresholdsConfig
{
    public TransactionLimitsConfig TransactionLimits { get; set; } = new();
    public AlertThresholdsConfig AlertThresholds { get; set; } = new();
    public VelocityLimitsConfig VelocityLimits { get; set; } = new();
    public List<string> KrptTriggers { get; set; } = new();
}

public class TransactionLimitsConfig
{
    public decimal SingleTransaction { get; set; }
    public decimal DailyAggregate { get; set; }
    public decimal WeeklyAggregate { get; set; }
    public decimal MonthlyAggregate { get; set; }
}

public class AlertThresholdsConfig
{
    public decimal Tier1 { get; set; }
    public decimal Tier2 { get; set; }
    public decimal Tier3 { get; set; }
    public decimal Tier4 { get; set; }
}

public class VelocityLimitsConfig
{
    public int MaxTransactionsPerHour { get; set; }
    public int MaxTransactionsPerDay { get; set; }
    public int MaxUniqueRecipients { get; set; }
}

public class ArtefactWordingConfig
{
    public string BankLetterhead { get; set; } = string.Empty;
    public string LegalDisclaimer { get; set; } = string.Empty;
    public string PaymentConfirmationTemplate { get; set; } = string.Empty;
    public string Mt103Template { get; set; } = string.Empty;
    public string ComplianceCertificateTemplate { get; set; } = string.Empty;
    public BrandingGuidelinesConfig BrandingGuidelines { get; set; } = new();
}

public class BrandingGuidelinesConfig
{
    public string PrimaryColor { get; set; } = string.Empty;
    public string SecondaryColor { get; set; } = string.Empty;
    public string LogoPath { get; set; } = string.Empty;
    public string FontFamily { get; set; } = string.Empty;
}

public class PaymentRailConfig
{
    public string Type { get; set; } = string.Empty;
    public bool Enabled { get; set; }
    public int Priority { get; set; }
    public decimal MaxAmount { get; set; }
    public PaymentRailFeesConfig Fees { get; set; } = new();
}

public class PaymentRailFeesConfig
{
    public decimal Fixed { get; set; }
    public decimal Percentage { get; set; }
}

public class IntegrationConfig
{
    public string ApiEndpoint { get; set; } = string.Empty;
    public string VaultType { get; set; } = string.Empty;
    public string ComplianceLevel { get; set; } = string.Empty;
    public int MultiSigThreshold { get; set; }
    public string LickVariant { get; set; } = string.Empty;
}
