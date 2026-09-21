using System.Text.Json.Serialization;

namespace KoreNet.Shared.Contracts.Models;

/// <summary>
/// Bank profile model that mirrors the /config/banks schema.
/// Adding a new bank requires only creating a new YAML config file - no code changes.
/// </summary>
public class BankProfile
{
    /// <summary>
    /// Unique bank identifier code (e.g., FNB, ABSA, HSBC_DE).
    /// </summary>
    [JsonPropertyName("bankCode")]
    public string BankCode { get; set; } = string.Empty;

    /// <summary>
    /// Full legal name of the bank.
    /// </summary>
    [JsonPropertyName("bankName")]
    public string BankName { get; set; } = string.Empty;

    /// <summary>
    /// SWIFT/BIC code for international transfers.
    /// </summary>
    [JsonPropertyName("swiftCode")]
    public string SwiftCode { get; set; } = string.Empty;

    /// <summary>
    /// Jurisdiction and regulatory information.
    /// </summary>
    [JsonPropertyName("jurisdiction")]
    public JurisdictionConfig Jurisdiction { get; set; } = new();

    /// <summary>
    /// Ledger model configuration.
    /// </summary>
    [JsonPropertyName("ledgerModel")]
    public LedgerModelConfig LedgerModel { get; set; } = new();

    /// <summary>
    /// Debit source configuration.
    /// </summary>
    [JsonPropertyName("debitSource")]
    public DebitSourceConfig DebitSource { get; set; } = new();

    /// <summary>
    /// Credit GL guidance.
    /// </summary>
    [JsonPropertyName("creditGLGuidance")]
    public CreditGLGuidanceConfig CreditGLGuidance { get; set; } = new();

    /// <summary>
    /// Prohibited routes configuration.
    /// </summary>
    [JsonPropertyName("prohibitedRoutes")]
    public ProhibitedRoutesConfig ProhibitedRoutes { get; set; } = new();

    /// <summary>
    /// Posting SLA configuration.
    /// </summary>
    [JsonPropertyName("postingSLA")]
    public PostingSLAConfig PostingSLA { get; set; } = new();

    /// <summary>
    /// Sentinel thresholds configuration.
    /// </summary>
    [JsonPropertyName("sentinelThresholds")]
    public SentinelThresholdsConfig SentinelThresholds { get; set; } = new();

    /// <summary>
    /// Artifact wording configuration.
    /// </summary>
    [JsonPropertyName("artefactWording")]
    public ArtefactWordingConfig ArtefactWording { get; set; } = new();

    /// <summary>
    /// Payment rails configuration.
    /// </summary>
    [JsonPropertyName("paymentRails")]
    public List<PaymentRailConfig> PaymentRails { get; set; } = new();

    /// <summary>
    /// Integration configuration.
    /// </summary>
    [JsonPropertyName("integration")]
    public IntegrationConfig Integration { get; set; } = new();
}

public class JurisdictionConfig
{
    [JsonPropertyName("country")]
    public string Country { get; set; } = string.Empty;

    [JsonPropertyName("regulator")]
    public string Regulator { get; set; } = string.Empty;

    [JsonPropertyName("region")]
    public string Region { get; set; } = string.Empty;

    [JsonPropertyName("timezone")]
    public string Timezone { get; set; } = string.Empty;

    [JsonPropertyName("complianceFrameworks")]
    public List<string> ComplianceFrameworks { get; set; } = new();
}

public class LedgerModelConfig
{
    [JsonPropertyName("type")]
    public string Type { get; set; } = "NOSTRO_VOSTRO";

    [JsonPropertyName("accountingStandard")]
    public string AccountingStandard { get; set; } = "IFRS";

    [JsonPropertyName("baseCurrency")]
    public string BaseCurrency { get; set; } = "USD";

    [JsonPropertyName("supportedCurrencies")]
    public List<string> SupportedCurrencies { get; set; } = new();

    [JsonPropertyName("reconciliationMode")]
    public string ReconciliationMode { get; set; } = "REAL_TIME";

    [JsonPropertyName("ledgerSyncTargets")]
    public List<string> LedgerSyncTargets { get; set; } = new();
}

public class DebitSourceConfig
{
    [JsonPropertyName("primarySource")]
    public string PrimarySource { get; set; } = "VAULT";

    [JsonPropertyName("fallbackSource")]
    public string? FallbackSource { get; set; }

    [JsonPropertyName("prefundingRequired")]
    public bool PrefundingRequired { get; set; }

    [JsonPropertyName("minimumBalance")]
    public decimal MinimumBalance { get; set; }

    [JsonPropertyName("overdraftAllowed")]
    public bool OverdraftAllowed { get; set; }

    [JsonPropertyName("overdraftLimit")]
    public decimal OverdraftLimit { get; set; }
}

public class CreditGLGuidanceConfig
{
    [JsonPropertyName("defaultCreditGL")]
    public string DefaultCreditGL { get; set; } = string.Empty;

    [JsonPropertyName("glMappings")]
    public Dictionary<string, string> GlMappings { get; set; } = new();

    [JsonPropertyName("postingRules")]
    public List<PostingRuleConfig> PostingRules { get; set; } = new();
}

public class PostingRuleConfig
{
    [JsonPropertyName("transactionType")]
    public string TransactionType { get; set; } = string.Empty;

    [JsonPropertyName("glCode")]
    public string GlCode { get; set; } = string.Empty;

    [JsonPropertyName("requiresApproval")]
    public bool RequiresApproval { get; set; }

    [JsonPropertyName("approvalThreshold")]
    public decimal ApprovalThreshold { get; set; }
}

public class ProhibitedRoutesConfig
{
    [JsonPropertyName("blockedCountries")]
    public List<string> BlockedCountries { get; set; } = new();

    [JsonPropertyName("blockedBanks")]
    public List<string> BlockedBanks { get; set; } = new();

    [JsonPropertyName("blockedTransactionTypes")]
    public List<string> BlockedTransactionTypes { get; set; } = new();

    [JsonPropertyName("sanctionsLists")]
    public List<string> SanctionsLists { get; set; } = new();

    [JsonPropertyName("highRiskJurisdictions")]
    public List<string> HighRiskJurisdictions { get; set; } = new();
}

public class PostingSLAConfig
{
    [JsonPropertyName("domesticPayments")]
    public PaymentSLAConfig DomesticPayments { get; set; } = new();

    [JsonPropertyName("internationalPayments")]
    public PaymentSLAConfig InternationalPayments { get; set; } = new();

    [JsonPropertyName("settlementWindows")]
    public List<SettlementWindowConfig> SettlementWindows { get; set; } = new();
}

public class PaymentSLAConfig
{
    [JsonPropertyName("standardSLA")]
    public string StandardSLA { get; set; } = "P1D";

    [JsonPropertyName("expressSLA")]
    public string? ExpressSLA { get; set; }

    [JsonPropertyName("cutoffTime")]
    public string? CutoffTime { get; set; }
}

public class SettlementWindowConfig
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("startTime")]
    public string StartTime { get; set; } = string.Empty;

    [JsonPropertyName("endTime")]
    public string EndTime { get; set; } = string.Empty;

    [JsonPropertyName("daysOfWeek")]
    public List<int> DaysOfWeek { get; set; } = new();
}

public class SentinelThresholdsConfig
{
    [JsonPropertyName("transactionLimits")]
    public TransactionLimitsConfig TransactionLimits { get; set; } = new();

    [JsonPropertyName("alertThresholds")]
    public AlertThresholdsConfig AlertThresholds { get; set; } = new();

    [JsonPropertyName("velocityLimits")]
    public VelocityLimitsConfig VelocityLimits { get; set; } = new();

    /// <summary>
    /// Declarative compliance annotations only. Deserialised and read by nothing; these are
    /// not the KRPT escalation triggers, which live in config/krpt/triggers.yaml.
    /// </summary>
    [JsonPropertyName("krptTriggers")]
    public List<string> KrptTriggers { get; set; } = new();
}

public class TransactionLimitsConfig
{
    [JsonPropertyName("singleTransaction")]
    public decimal SingleTransaction { get; set; }

    [JsonPropertyName("dailyAggregate")]
    public decimal DailyAggregate { get; set; }

    [JsonPropertyName("weeklyAggregate")]
    public decimal WeeklyAggregate { get; set; }

    [JsonPropertyName("monthlyAggregate")]
    public decimal MonthlyAggregate { get; set; }
}

public class AlertThresholdsConfig
{
    [JsonPropertyName("tier1")]
    public decimal Tier1 { get; set; }

    [JsonPropertyName("tier2")]
    public decimal Tier2 { get; set; }

    [JsonPropertyName("tier3")]
    public decimal Tier3 { get; set; }

    [JsonPropertyName("tier4")]
    public decimal Tier4 { get; set; }
}

public class VelocityLimitsConfig
{
    [JsonPropertyName("maxTransactionsPerHour")]
    public int MaxTransactionsPerHour { get; set; }

    [JsonPropertyName("maxTransactionsPerDay")]
    public int MaxTransactionsPerDay { get; set; }

    [JsonPropertyName("maxUniqueRecipients")]
    public int MaxUniqueRecipients { get; set; }
}

public class ArtefactWordingConfig
{
    [JsonPropertyName("bankLetterhead")]
    public string? BankLetterhead { get; set; }

    [JsonPropertyName("legalDisclaimer")]
    public string? LegalDisclaimer { get; set; }

    [JsonPropertyName("paymentConfirmationTemplate")]
    public string? PaymentConfirmationTemplate { get; set; }

    [JsonPropertyName("mt103Template")]
    public string? Mt103Template { get; set; }

    [JsonPropertyName("complianceCertificateTemplate")]
    public string? ComplianceCertificateTemplate { get; set; }

    [JsonPropertyName("brandingGuidelines")]
    public BrandingGuidelinesConfig BrandingGuidelines { get; set; } = new();
}

public class BrandingGuidelinesConfig
{
    [JsonPropertyName("primaryColor")]
    public string? PrimaryColor { get; set; }

    [JsonPropertyName("secondaryColor")]
    public string? SecondaryColor { get; set; }

    [JsonPropertyName("logoPath")]
    public string? LogoPath { get; set; }

    [JsonPropertyName("fontFamily")]
    public string? FontFamily { get; set; }
}

public class PaymentRailConfig
{
    [JsonPropertyName("type")]
    public string Type { get; set; } = string.Empty;

    [JsonPropertyName("enabled")]
    public bool Enabled { get; set; }

    [JsonPropertyName("priority")]
    public int Priority { get; set; }

    [JsonPropertyName("maxAmount")]
    public decimal MaxAmount { get; set; }

    [JsonPropertyName("fees")]
    public PaymentRailFeesConfig Fees { get; set; } = new();
}

public class PaymentRailFeesConfig
{
    [JsonPropertyName("fixed")]
    public decimal Fixed { get; set; }

    [JsonPropertyName("percentage")]
    public decimal Percentage { get; set; }
}

public class IntegrationConfig
{
    [JsonPropertyName("apiEndpoint")]
    public string? ApiEndpoint { get; set; }

    [JsonPropertyName("vaultType")]
    public string VaultType { get; set; } = "INSTITUTIONAL";

    [JsonPropertyName("complianceLevel")]
    public string ComplianceLevel { get; set; } = "TIER_1_INSTITUTIONAL";

    [JsonPropertyName("multiSigThreshold")]
    public int MultiSigThreshold { get; set; } = 2;

    [JsonPropertyName("lickVariant")]
    public string? LickVariant { get; set; }
}
