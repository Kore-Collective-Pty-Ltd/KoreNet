using Sentinel.LedgerFinality.Enums;

namespace Sentinel.LedgerFinality.Models;

/// <summary>
/// Configuration for Hard SLA Clock (Phase 3).
/// Defines irreversible SLA deadlines and consequences.
/// </summary>
public static class HardSlaConfiguration
{
    /// <summary>
    /// SLA tiers with hours from settlement and actions.
    /// These actions cannot be paused by humans.
    /// </summary>
    public static readonly Dictionary<string, HardSlaTierConfig> SlaTiers = new()
    {
        ["T+X"] = new HardSlaTierConfig
        {
            TierName = "T+X",
            HoursFromSettlement = 24,
            ActionType = HardSlaAction.PRE_NOTICE,
            Description = "Sentinel PRE-NOTICE sent to bank and internal teams",
            IsIrreversible = true,
            RequiresHumanGate = false
        },
        ["T+Y"] = new HardSlaTierConfig
        {
            TierName = "T+Y",
            HoursFromSettlement = 72,
            ActionType = HardSlaAction.REGULATOR_BUNDLE,
            Description = "Regulator Event Bundle auto-generated",
            IsIrreversible = true,
            RequiresHumanGate = false
        },
        ["T+Z"] = new HardSlaTierConfig
        {
            TierName = "T+Z",
            HoursFromSettlement = 168,
            ActionType = HardSlaAction.TREASURY_RECALL,
            Description = "Treasury recall/offset instruction prepared",
            IsIrreversible = true,
            RequiresHumanGate = false
        }
    };

    /// <summary>
    /// Rail-specific SLA overrides (some rails have tighter SLAs)
    /// </summary>
    public static readonly Dictionary<string, RailSlaOverride> RailOverrides = new()
    {
        ["FEDWIRE"] = new RailSlaOverride
        {
            RailType = "FEDWIRE",
            TXHours = 4,
            TYHours = 24,
            TZHours = 72
        },
        ["RTGS"] = new RailSlaOverride
        {
            RailType = "RTGS",
            TXHours = 4,
            TYHours = 24,
            TZHours = 72
        },
        ["SEPA_INSTANT"] = new RailSlaOverride
        {
            RailType = "SEPA_INSTANT",
            TXHours = 1,
            TYHours = 4,
            TZHours = 24
        },
        ["SWIFT"] = new RailSlaOverride
        {
            RailType = "SWIFT",
            TXHours = 24,
            TYHours = 72,
            TZHours = 168
        },
        ["INTERNAL"] = new RailSlaOverride
        {
            RailType = "INTERNAL",
            TXHours = 1,
            TYHours = 4,
            TZHours = 24
        }
    };
}

public class HardSlaTierConfig
{
    public required string TierName { get; set; }
    public int HoursFromSettlement { get; set; }
    public HardSlaAction ActionType { get; set; }
    public required string Description { get; set; }
    public bool IsIrreversible { get; set; }
    public bool RequiresHumanGate { get; set; }
}

public class RailSlaOverride
{
    public required string RailType { get; set; }
    public int TXHours { get; set; }
    public int TYHours { get; set; }
    public int TZHours { get; set; }
}

/// <summary>
/// Configuration for Escalation Tiers (aligned with existing Sentinel).
/// </summary>
public static class EscalationTierConfiguration
{
    public static readonly Dictionary<int, EscalationTierConfig> Tiers = new()
    {
        [0] = new EscalationTierConfig
        {
            Tier = 0,
            Name = "OBSERVATION",
            SlaHours = 24,
            IsAutoTriggered = true,
            RequiresHumanGate = false,
            Description = "Auto-triggered when posted_internal AND external_ack_missing"
        },
        [1] = new EscalationTierConfig
        {
            Tier = 1,
            Name = "TECHNICAL_NUDGE",
            SlaHours = 48,
            IsAutoTriggered = true,
            RequiresHumanGate = false,
            Description = "Auto-triggered on SLA breach"
        },
        [2] = new EscalationTierConfig
        {
            Tier = 2,
            Name = "OPERATIONS_ESCALATION",
            SlaHours = 72,
            IsAutoTriggered = true,
            RequiresHumanGate = false,
            Description = "Auto-triggered on repeated non-response"
        },
        [3] = new EscalationTierConfig
        {
            Tier = 3,
            Name = "COMPLIANCE_NOTICE",
            SlaHours = 120,
            IsAutoTriggered = true,
            RequiresHumanGate = false,
            Description = "Auto-triggered on unexplained non-response"
        },
        [4] = new EscalationTierConfig
        {
            Tier = 4,
            Name = "EXECUTIVE_NOTICE",
            SlaHours = 168,
            IsAutoTriggered = true,
            RequiresHumanGate = false,
            Description = "Auto-triggered on prolonged non-response"
        },
        [5] = new EscalationTierConfig
        {
            Tier = 5,
            Name = "REGULATORY_READINESS",
            SlaHours = 0, // No SLA - manual only
            IsAutoTriggered = false,
            RequiresHumanGate = true,
            HumanGateActor = "bryan@korenet.cloud",
            Description = "Requires human gate approval - NOT auto-triggered"
        }
    };
}

public class EscalationTierConfig
{
    public int Tier { get; set; }
    public required string Name { get; set; }
    public int SlaHours { get; set; }
    public bool IsAutoTriggered { get; set; }
    public bool RequiresHumanGate { get; set; }
    public string? HumanGateActor { get; set; }
    public required string Description { get; set; }
}

/// <summary>
/// Configuration for Spendability Tests (Phase 7).
/// </summary>
public static class SpendabilityTestConfiguration
{
    public static readonly Dictionary<SpendabilityTestType, SpendabilityTestConfig> Tests = new()
    {
        [SpendabilityTestType.MICRO_DEBIT] = new SpendabilityTestConfig
        {
            TestType = SpendabilityTestType.MICRO_DEBIT,
            Name = "Micro-Debit Test",
            Description = "Small amount withdrawal to verify spendability",
            TestAmountMinorUnits = 100, // 1.00 in minor units
            TimeoutMinutes = 5,
            IsRequired = true,
            Priority = 1
        },
        [SpendabilityTestType.INTERNAL_TRANSFER] = new SpendabilityTestConfig
        {
            TestType = SpendabilityTestType.INTERNAL_TRANSFER,
            Name = "Internal Transfer Test",
            Description = "Internal transfer to verify fund movement capability",
            TestAmountMinorUnits = 100,
            TimeoutMinutes = 5,
            IsRequired = true,
            Priority = 2
        },
        [SpendabilityTestType.CARD_AUTH_SIMULATION] = new SpendabilityTestConfig
        {
            TestType = SpendabilityTestType.CARD_AUTH_SIMULATION,
            Name = "Card Authorization Simulation",
            Description = "Simulated card authorization to verify card access",
            TestAmountMinorUnits = 100,
            TimeoutMinutes = 10,
            IsRequired = false,
            Priority = 3
        },
        [SpendabilityTestType.WITHDRAWAL_SIMULATION] = new SpendabilityTestConfig
        {
            TestType = SpendabilityTestType.WITHDRAWAL_SIMULATION,
            Name = "Withdrawal Simulation",
            Description = "Simulated withdrawal to verify cash access",
            TestAmountMinorUnits = 100,
            TimeoutMinutes = 10,
            IsRequired = false,
            Priority = 4
        },
        [SpendabilityTestType.BALANCE_INQUIRY] = new SpendabilityTestConfig
        {
            TestType = SpendabilityTestType.BALANCE_INQUIRY,
            Name = "Balance Inquiry Verification",
            Description = "Balance inquiry to verify available balance reflects posted funds",
            TestAmountMinorUnits = 0,
            TimeoutMinutes = 2,
            IsRequired = true,
            Priority = 0
        }
    };
}

public class SpendabilityTestConfig
{
    public SpendabilityTestType TestType { get; set; }
    public required string Name { get; set; }
    public required string Description { get; set; }
    public long TestAmountMinorUnits { get; set; }
    public int TimeoutMinutes { get; set; }
    public bool IsRequired { get; set; }
    public int Priority { get; set; }
}

/// <summary>
/// Configuration for Pattern Detection (Phase 8).
/// </summary>
public static class PatternDetectionConfiguration
{
    /// <summary>
    /// Minimum occurrences before a pattern is considered significant
    /// </summary>
    public const int MinOccurrencesForPattern = 3;
    
    /// <summary>
    /// Confidence threshold for pattern exposure (0-100)
    /// </summary>
    public const int ConfidenceThresholdForExposure = 75;
    
    /// <summary>
    /// Risk weight thresholds for counterparty risk elevation
    /// </summary>
    public const int RiskWeightThresholdForElevation = 7;
    
    /// <summary>
    /// Pattern type configurations
    /// </summary>
    public static readonly Dictionary<PatternType, PatternTypeConfig> PatternConfigs = new()
    {
        [PatternType.SYSTEMATIC_DELAY] = new PatternTypeConfig
        {
            PatternType = PatternType.SYSTEMATIC_DELAY,
            Name = "Systematic Delay Pattern",
            Description = "Consistent delays in posting across multiple transactions",
            MinOccurrences = 3,
            BaseRiskWeight = 5
        },
        [PatternType.SELECTIVE_POSTING] = new PatternTypeConfig
        {
            PatternType = PatternType.SELECTIVE_POSTING,
            Name = "Selective Posting Pattern",
            Description = "Selective posting based on transaction characteristics",
            MinOccurrences = 3,
            BaseRiskWeight = 7
        },
        [PatternType.CORRIDOR_DELAY] = new PatternTypeConfig
        {
            PatternType = PatternType.CORRIDOR_DELAY,
            Name = "Corridor-Specific Delay Pattern",
            Description = "Delays specific to certain payment corridors",
            MinOccurrences = 5,
            BaseRiskWeight = 6
        },
        [PatternType.ACCOUNT_TYPE_DISCRIMINATION] = new PatternTypeConfig
        {
            PatternType = PatternType.ACCOUNT_TYPE_DISCRIMINATION,
            Name = "Account Type Discrimination Pattern",
            Description = "Different treatment based on account type (trust, treasury, IOLTA, sovereign)",
            MinOccurrences = 3,
            BaseRiskWeight = 8
        },
        [PatternType.AMOUNT_THRESHOLD_DELAY] = new PatternTypeConfig
        {
            PatternType = PatternType.AMOUNT_THRESHOLD_DELAY,
            Name = "Amount Threshold Delay Pattern",
            Description = "Delays triggered by transaction amount thresholds",
            MinOccurrences = 3,
            BaseRiskWeight = 6
        },
        [PatternType.TIME_OF_DAY_DELAY] = new PatternTypeConfig
        {
            PatternType = PatternType.TIME_OF_DAY_DELAY,
            Name = "Time-of-Day Delay Pattern",
            Description = "Delays specific to certain times of day",
            MinOccurrences = 5,
            BaseRiskWeight = 4
        },
        [PatternType.NARRATIVE_MANIPULATION] = new PatternTypeConfig
        {
            PatternType = PatternType.NARRATIVE_MANIPULATION,
            Name = "Narrative Manipulation Pattern",
            Description = "Consistent narrative drift or story-swapping behavior",
            MinOccurrences = 2,
            BaseRiskWeight = 9
        }
    };
}

public class PatternTypeConfig
{
    public PatternType PatternType { get; set; }
    public required string Name { get; set; }
    public required string Description { get; set; }
    public int MinOccurrences { get; set; }
    public int BaseRiskWeight { get; set; }
}

/// <summary>
/// Regulator configuration for bundle submission (Phase 4).
/// </summary>
public static class RegulatorConfiguration
{
    public static readonly Dictionary<string, RegulatorConfig> Regulators = new()
    {
        ["SARB"] = new RegulatorConfig
        {
            Code = "SARB",
            Name = "South African Reserve Bank",
            Country = "ZA",
            SubmissionEndpoint = "https://api.sarb.co.za/regulatory/submissions",
            ContactEmail = "compliance@sarb.co.za",
            SupportedCurrencies = new[] { "ZAR" }
        },
        ["FCA"] = new RegulatorConfig
        {
            Code = "FCA",
            Name = "Financial Conduct Authority",
            Country = "GB",
            SubmissionEndpoint = "https://api.fca.org.uk/regulatory/submissions",
            ContactEmail = "compliance@fca.org.uk",
            SupportedCurrencies = new[] { "GBP", "EUR" }
        },
        ["SEC"] = new RegulatorConfig
        {
            Code = "SEC",
            Name = "Securities and Exchange Commission",
            Country = "US",
            SubmissionEndpoint = "https://api.sec.gov/regulatory/submissions",
            ContactEmail = "compliance@sec.gov",
            SupportedCurrencies = new[] { "USD" }
        },
        ["ECB"] = new RegulatorConfig
        {
            Code = "ECB",
            Name = "European Central Bank",
            Country = "EU",
            SubmissionEndpoint = "https://api.ecb.europa.eu/regulatory/submissions",
            ContactEmail = "compliance@ecb.europa.eu",
            SupportedCurrencies = new[] { "EUR" }
        },
        ["MAS"] = new RegulatorConfig
        {
            Code = "MAS",
            Name = "Monetary Authority of Singapore",
            Country = "SG",
            SubmissionEndpoint = "https://api.mas.gov.sg/regulatory/submissions",
            ContactEmail = "compliance@mas.gov.sg",
            SupportedCurrencies = new[] { "SGD", "USD" }
        }
    };
    
    /// <summary>
    /// Get regulator by currency
    /// </summary>
    public static RegulatorConfig? GetRegulatorByCurrency(string currency)
    {
        return Regulators.Values.FirstOrDefault(r => r.SupportedCurrencies.Contains(currency));
    }
}

public class RegulatorConfig
{
    public required string Code { get; set; }
    public required string Name { get; set; }
    public required string Country { get; set; }
    public required string SubmissionEndpoint { get; set; }
    public required string ContactEmail { get; set; }
    public required string[] SupportedCurrencies { get; set; }
}

/// <summary>
/// Enforcement Switch Configuration.
/// Controls POSTED_NOT_SPENDABLE_NO_HOLD and DESTINATION_NOT_CREDITED enforcement rules.
/// Prefer config/feature-flag toggles; treat any required code change as a defect.
/// Rollback: revert from ENFORCE → OBSERVE (or OFF) immediately via config with no redeploy (<5 min).
/// </summary>
public enum EnforcementMode
{
    OFF = 0,
    OBSERVE = 1,
    ENFORCE = 2
}

public class EnforcementSwitchOptions
{
    public const string SectionName = "Enforcement";

    public EnforcementMode PostedNotSpendableNoHoldMode { get; set; } = EnforcementMode.OBSERVE;
    public int PostedNotSpendableNoHoldSlaMinutes { get; set; } = 30;
    public string PostedNotSpendableNoHoldEscalationTargets { get; set; } = "TREASURY,OPS";
    public string PostedNotSpendableNoHoldServiceBusTopic { get; set; } = "sentinel.enforcement.posted-not-spendable";
    public bool PostedNotSpendableNoHoldAutoEvidencePack { get; set; } = true;
    public bool PostedNotSpendableNoHoldAuditLog { get; set; } = true;

    public EnforcementMode DestinationNotCreditedMode { get; set; } = EnforcementMode.OBSERVE;
    public int DestinationNotCreditedSlaMinutes { get; set; } = 60;
    public string DestinationNotCreditedEscalationTargets { get; set; } = "OPS,TREASURY";
    public string DestinationNotCreditedServiceBusTopic { get; set; } = "sentinel.enforcement.destination-not-credited";
    public bool DestinationNotCreditedAutoEvidencePack { get; set; } = true;
    public bool DestinationNotCreditedAuditLog { get; set; } = true;

    public EnforcementSwitchConfig GetPostedNotSpendableNoHoldConfig() => new()
    {
        SwitchName = "POSTED_NOT_SPENDABLE_NO_HOLD",
        Description = "Detects transactions in POSTED state that are not spendable with no legal hold",
        SlaMinutes = PostedNotSpendableNoHoldSlaMinutes,
        EscalationTargets = PostedNotSpendableNoHoldEscalationTargets.Split(',', StringSplitOptions.TrimEntries),
        ViolationType = LedgerViolationType.POSTED_NOT_SPENDABLE_NO_HOLD,
        Severity = 5,
        AutoGenerateEvidencePack = PostedNotSpendableNoHoldAutoEvidencePack,
        EmitServiceBusEvent = true,
        ServiceBusTopicName = PostedNotSpendableNoHoldServiceBusTopic,
        AuditLogRequired = PostedNotSpendableNoHoldAuditLog
    };

    public EnforcementSwitchConfig GetDestinationNotCreditedConfig() => new()
    {
        SwitchName = "DESTINATION_NOT_CREDITED",
        Description = "Detects transactions where destination has not been credited within SLA",
        SlaMinutes = DestinationNotCreditedSlaMinutes,
        EscalationTargets = DestinationNotCreditedEscalationTargets.Split(',', StringSplitOptions.TrimEntries),
        ViolationType = LedgerViolationType.DESTINATION_NOT_CREDITED,
        Severity = 5,
        AutoGenerateEvidencePack = DestinationNotCreditedAutoEvidencePack,
        EmitServiceBusEvent = true,
        ServiceBusTopicName = DestinationNotCreditedServiceBusTopic,
        AuditLogRequired = DestinationNotCreditedAuditLog
    };
}

public class EnforcementSwitchConfig
{
    public required string SwitchName { get; set; }
    public required string Description { get; set; }
    public int SlaMinutes { get; set; }
    public required string[] EscalationTargets { get; set; }
    public LedgerViolationType ViolationType { get; set; }
    public int Severity { get; set; }
    public bool AutoGenerateEvidencePack { get; set; }
    public bool EmitServiceBusEvent { get; set; }
    public required string ServiceBusTopicName { get; set; }
    public bool AuditLogRequired { get; set; }
}

/// <summary>
/// Global invariant rules (Phase 0).
/// </summary>
public static class GlobalInvariantRules
{
    /// <summary>
    /// Invariant: SETTLED funds MUST transition to POSTED
    /// </summary>
    public static readonly InvariantRule SettledToPosted = new()
    {
        RuleCode = "INV-001",
        Name = "SETTLED_TO_POSTED",
        Description = "SETTLED funds MUST transition to POSTED",
        FromState = LedgerState.SETTLED,
        ToState = LedgerState.POSTED,
        ViolationType = LedgerViolationType.SETTLED_TO_POSTED_SLA_BREACH,
        Severity = 5
    };
    
    /// <summary>
    /// Invariant: POSTED funds MUST become AVAILABLE
    /// </summary>
    public static readonly InvariantRule PostedToAvailable = new()
    {
        RuleCode = "INV-002",
        Name = "POSTED_TO_AVAILABLE",
        Description = "POSTED funds MUST become AVAILABLE",
        FromState = LedgerState.POSTED,
        ToState = LedgerState.AVAILABLE,
        ViolationType = LedgerViolationType.POSTED_TO_AVAILABLE_FAILURE,
        Severity = 5
    };
    
    /// <summary>
    /// Invariant: AVAILABLE funds MUST be SPENDABLE
    /// </summary>
    public static readonly InvariantRule AvailableToSpendable = new()
    {
        RuleCode = "INV-003",
        Name = "AVAILABLE_TO_SPENDABLE",
        Description = "AVAILABLE funds MUST be SPENDABLE",
        FromState = LedgerState.AVAILABLE,
        ToState = LedgerState.SPENDABLE,
        ViolationType = LedgerViolationType.AVAILABLE_TO_SPENDABLE_FAILURE,
        Severity = 5
    };
    
    public static readonly InvariantRule[] AllRules = new[]
    {
        SettledToPosted,
        PostedToAvailable,
        AvailableToSpendable
    };
}

public class InvariantRule
{
    public required string RuleCode { get; set; }
    public required string Name { get; set; }
    public required string Description { get; set; }
    public LedgerState FromState { get; set; }
    public LedgerState ToState { get; set; }
    public LedgerViolationType ViolationType { get; set; }
    public int Severity { get; set; }
}
