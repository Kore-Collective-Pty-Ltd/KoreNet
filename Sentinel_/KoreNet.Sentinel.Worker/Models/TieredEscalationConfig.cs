using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Worker.Models;

/// <summary>
/// Root configuration for the Sentinel tiered escalation system.
/// Implements the YAML/JSON specification for transaction monitoring and escalation.
/// </summary>
public class SentinelTieredConfig
{
    /// <summary>
    /// Sentinel operational mode: LIVE, ARMED, OBSERVE.
    /// </summary>
    public string Mode { get; set; } = "LIVE";

    /// <summary>
    /// Environment: prod, staging, dev.
    /// </summary>
    public string Environment { get; set; } = "prod";

    /// <summary>
    /// Authority configuration including human gate settings.
    /// </summary>
    public AuthorityConfig Authority { get; set; } = new();

    /// <summary>
    /// Global policies for escalation behavior.
    /// </summary>
    public GlobalPoliciesConfig GlobalPolicies { get; set; } = new();

    /// <summary>
    /// Transaction scope configuration.
    /// </summary>
    public TransactionScopeConfig TransactionScope { get; set; } = new();

    /// <summary>
    /// SLA timer defaults for each tier.
    /// </summary>
    public SlaTimerDefaults Timers { get; set; } = new();

    /// <summary>
    /// Tier definitions (0-5).
    /// </summary>
    public List<TierDefinition> Tiers { get; set; } = new();

    /// <summary>
    /// Evidence requirements for escalation.
    /// </summary>
    public EvidenceRequirementsConfig EvidenceRequirements { get; set; } = new();

    /// <summary>
    /// Audit configuration.
    /// </summary>
    public AuditConfig Audit { get; set; } = new();

    /// <summary>
    /// Bank-specific SLA overrides configuration.
    /// </summary>
    public SlaOverridesConfig SlaOverrides { get; set; } = new();

    /// <summary>
    /// Escalation document templates configuration.
    /// </summary>
    public TemplatesConfig Templates { get; set; } = new();

    /// <summary>
    /// Dashboard configuration for monitoring views.
    /// </summary>
    public DashboardConfig Dashboard { get; set; } = new();

    /// <summary>
    /// KRPT (KoreNet Risk and Policy Triggering) configuration.
    /// </summary>
    public KrptConfig Krpt { get; set; } = new();

    /// <summary>
    /// Convergence enforcement configuration for the payment chain:
    /// ACK → POST → SPENDABLE → DESTINATION
    /// </summary>
    public ConvergenceConfig Convergence { get; set; } = new();
}

/// <summary>
/// Configuration for hard convergence enforcement across the payment chain.
/// Each transition is time-bound and non-optional.
/// Finality condition: DESTINATION_CREDITED is the only terminal state.
/// </summary>
public class ConvergenceConfig
{
    /// <summary>
    /// SLA in hours for ACK → POST transition (default: 24h).
    /// </summary>
    public int AckToPostHours { get; set; } = 24;

    /// <summary>
    /// SLA in hours for POST → SPENDABLE transition (default: 4h).
    /// </summary>
    public int PostToSpendableHours { get; set; } = 4;

    /// <summary>
    /// SLA in hours for SPENDABLE → DESTINATION transition (default: 2h).
    /// </summary>
    public int SpendableToDestinationHours { get; set; } = 2;

    /// <summary>
    /// Total convergence SLA in hours from initiation to destination (default: 30h).
    /// </summary>
    public int TotalConvergenceHours { get; set; } = 30;

    /// <summary>
    /// Whether to enforce strict convergence (no exceptions).
    /// </summary>
    public bool StrictEnforcement { get; set; } = true;

    /// <summary>
    /// Valid hold reasons that can pause convergence.
    /// </summary>
    public List<string> ValidHoldReasons { get; set; } = new()
    {
        "LEGAL_HOLD",
        "COMPLIANCE_REVIEW",
        "TECHNICAL_PROCESSING",
        "AML_HOLD",
        "FRAUD_PENDING",
        "SANCTIONS_REVIEW",
        "REGULATORY_HOLD"
    };

    /// <summary>
    /// Maximum hold duration in hours for TECHNICAL_PROCESSING.
    /// </summary>
    public int TechnicalProcessingMaxHours { get; set; } = 24;

    /// <summary>
    /// Maximum hold duration in hours for COMPLIANCE_REVIEW.
    /// </summary>
    public int ComplianceReviewMaxHours { get; set; } = 72;

    /// <summary>
    /// Maximum hold duration in hours for AML_HOLD.
    /// </summary>
    public int AmlHoldMaxHours { get; set; } = 120;

    /// <summary>
    /// Maximum hold duration in hours for LEGAL_HOLD.
    /// </summary>
    public int LegalHoldMaxHours { get; set; } = 168;

    /// <summary>
    /// Maximum hold duration in hours for REGULATORY_HOLD.
    /// </summary>
    public int RegulatoryHoldMaxHours { get; set; } = 336;

    /// <summary>
    /// Whether untagged delays trigger automatic escalation.
    /// </summary>
    public bool EscalateUntaggedDelays { get; set; } = true;

    /// <summary>
    /// Granular enforcement rules configuration.
    /// Allows per-rule enable/disable and mode control.
    /// </summary>
    public EnforcementRulesConfig EnforcementRules { get; set; } = new();

    /// <summary>
    /// Gets the SLA timespan for a specific stage transition.
    /// </summary>
    public TimeSpan GetSlaForStage(int stage) => stage switch
    {
        0 => TimeSpan.FromHours(AckToPostHours),
        1 => TimeSpan.FromHours(AckToPostHours),
        2 => TimeSpan.FromHours(PostToSpendableHours),
        3 => TimeSpan.FromHours(SpendableToDestinationHours),
        _ => TimeSpan.FromHours(AckToPostHours)
    };

    /// <summary>
    /// Gets the maximum hold duration for a specific hold reason.
    /// </summary>
    public TimeSpan GetHoldMaxDuration(string holdReason) => holdReason.ToUpperInvariant() switch
    {
        "TECHNICAL_PROCESSING" => TimeSpan.FromHours(TechnicalProcessingMaxHours),
        "COMPLIANCE_REVIEW" => TimeSpan.FromHours(ComplianceReviewMaxHours),
        "AML_HOLD" => TimeSpan.FromHours(AmlHoldMaxHours),
        "FRAUD_PENDING" => TimeSpan.FromHours(AmlHoldMaxHours),
        "SANCTIONS_REVIEW" => TimeSpan.FromHours(LegalHoldMaxHours),
        "LEGAL_HOLD" => TimeSpan.FromHours(LegalHoldMaxHours),
        "REGULATORY_HOLD" => TimeSpan.FromHours(RegulatoryHoldMaxHours),
        _ => TimeSpan.FromHours(48)
    };
}

/// <summary>
/// Configuration for granular enforcement rules.
/// Each rule can be independently enabled/disabled and set to different modes.
/// Supports: POSTED_NOT_SPENDABLE_NO_HOLD, DESTINATION_NOT_CREDITED, and future rules.
/// </summary>
public class EnforcementRulesConfig
{
    /// <summary>
    /// Rule: POSTED_NOT_SPENDABLE_NO_HOLD
    /// Triggers when: transaction.state == POSTED AND spendable == false AND legal_hold == null
    /// Action: Escalate immediately (treasury + ops), generate evidence pack, mark as ESCALATED
    /// </summary>
    public EnforcementRuleConfig PostedNotSpendableNoHold { get; set; } = new()
    {
        RuleName = "POSTED_NOT_SPENDABLE_NO_HOLD",
        Enabled = true,
        Mode = EnforcementMode.ENFORCE,
        SlaMinutes = 30,
        EscalationTargets = new List<string> { "treasury", "ops" },
        GenerateEvidencePack = true,
        MarkAsEscalated = true
    };

    /// <summary>
    /// Rule: DESTINATION_NOT_CREDITED
    /// Triggers when: transaction.state in {ACKNOWLEDGED, POSTED} AND destination_credited == false AND SLA exceeded
    /// Action: Escalate (ops + treasury), attribute custody/intermediary hop, generate evidence pack
    /// </summary>
    public EnforcementRuleConfig DestinationNotCredited { get; set; } = new()
    {
        RuleName = "DESTINATION_NOT_CREDITED",
        Enabled = true,
        Mode = EnforcementMode.ENFORCE,
        SlaMinutes = 60,
        EscalationTargets = new List<string> { "ops", "treasury" },
        GenerateEvidencePack = true,
        MarkAsEscalated = true,
        AttributeCustodyHop = true
    };

    /// <summary>
    /// Rule: DELAY_WITHOUT_HOLD_REASON
    /// Triggers when: transaction.state in {ACKNOWLEDGED, POSTED, ESCALATED} AND SLA breached
    ///                AND (hold_reason == null OR hold_reason not in {LEGAL, COMPLIANCE, TECHNICAL})
    /// Action: Immediate escalation (ops + compliance), generate evidence pack with hold attribution
    /// Eliminates silent or ambiguous "processing" states - every delay must be explicitly attributed.
    /// </summary>
    public EnforcementRuleConfig DelayWithoutHoldReason { get; set; } = new()
    {
        RuleName = "DELAY_WITHOUT_HOLD_REASON",
        Enabled = true,
        Mode = EnforcementMode.ENFORCE,
        SlaMinutes = 30,
        EscalationTargets = new List<string> { "ops", "compliance" },
        GenerateEvidencePack = true,
        MarkAsEscalated = true,
        RequireValidHoldReason = true,
        ValidHoldReasons = new List<string> { "LEGAL", "COMPLIANCE", "TECHNICAL" }
    };

    /// <summary>
    /// Gets a rule configuration by name.
    /// </summary>
    public EnforcementRuleConfig? GetRule(string ruleName) => ruleName.ToUpperInvariant() switch
    {
        "POSTED_NOT_SPENDABLE_NO_HOLD" => PostedNotSpendableNoHold,
        "DESTINATION_NOT_CREDITED" => DestinationNotCredited,
        "DELAY_WITHOUT_HOLD_REASON" => DelayWithoutHoldReason,
        _ => null
    };

    /// <summary>
    /// Checks if a rule is enabled and in ENFORCE mode.
    /// </summary>
    public bool IsEnforcing(string ruleName)
    {
        var rule = GetRule(ruleName);
        return rule != null && rule.Enabled && rule.Mode == EnforcementMode.ENFORCE;
    }

    /// <summary>
    /// Checks if a rule is enabled (in any mode: OBSERVE or ENFORCE).
    /// </summary>
    public bool IsEnabled(string ruleName)
    {
        var rule = GetRule(ruleName);
        return rule != null && rule.Enabled;
    }

    /// <summary>
    /// Gets all configured rules.
    /// </summary>
    public IEnumerable<EnforcementRuleConfig> GetAllRules()
    {
        yield return PostedNotSpendableNoHold;
        yield return DestinationNotCredited;
        yield return DelayWithoutHoldReason;
    }
}

/// <summary>
/// Configuration for a single enforcement rule.
/// </summary>
public class EnforcementRuleConfig
{
    /// <summary>
    /// Logical name of the rule (e.g., POSTED_NOT_SPENDABLE_NO_HOLD).
    /// </summary>
    public string RuleName { get; set; } = string.Empty;

    /// <summary>
    /// Whether the rule is enabled.
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>
    /// Enforcement mode: OFF, OBSERVE, or ENFORCE.
    /// OFF = rule disabled
    /// OBSERVE = rule fires but only logs (shadow mode)
    /// ENFORCE = rule fires and takes action (live mode)
    /// </summary>
    public EnforcementMode Mode { get; set; } = EnforcementMode.OBSERVE;

    /// <summary>
    /// SLA window in minutes before escalation triggers.
    /// </summary>
    public int SlaMinutes { get; set; } = 30;

    /// <summary>
    /// Escalation targets (e.g., treasury, ops, compliance).
    /// </summary>
    public List<string> EscalationTargets { get; set; } = new();

    /// <summary>
    /// Whether to automatically generate an evidence pack on trigger.
    /// </summary>
    public bool GenerateEvidencePack { get; set; } = true;

    /// <summary>
    /// Whether to mark the transaction state as ESCALATED (non-terminal).
    /// </summary>
    public bool MarkAsEscalated { get; set; } = true;

    /// <summary>
    /// Whether to attribute the custody/intermediary hop (for destination finality).
    /// </summary>
    public bool AttributeCustodyHop { get; set; } = false;

    /// <summary>
    /// Whether this rule requires a valid hold reason for delayed transactions.
    /// Used by DELAY_WITHOUT_HOLD_REASON rule.
    /// </summary>
    public bool RequireValidHoldReason { get; set; } = false;

    /// <summary>
    /// List of valid hold reasons that exempt a transaction from escalation.
    /// Only used when RequireValidHoldReason is true.
    /// Default valid reasons: LEGAL, COMPLIANCE, TECHNICAL
    /// </summary>
    public List<string> ValidHoldReasons { get; set; } = new();

    /// <summary>
    /// Checks if a hold reason is valid according to this rule's configuration.
    /// </summary>
    public bool IsValidHoldReason(string? holdReason)
    {
        if (string.IsNullOrEmpty(holdReason))
            return false;

        if (ValidHoldReasons.Count == 0)
            return true; // No restrictions if no valid reasons configured

        return ValidHoldReasons.Contains(holdReason.ToUpperInvariant());
    }

    /// <summary>
    /// Gets the SLA as a TimeSpan.
    /// </summary>
    public TimeSpan GetSlaTimeSpan() => TimeSpan.FromMinutes(SlaMinutes);

    /// <summary>
    /// Checks if the rule should fire (enabled and not OFF).
    /// </summary>
    public bool ShouldFire() => Enabled && Mode != EnforcementMode.OFF;

    /// <summary>
    /// Checks if the rule should take action (enabled and ENFORCE mode).
    /// </summary>
    public bool ShouldEnforce() => Enabled && Mode == EnforcementMode.ENFORCE;
}

/// <summary>
/// Enforcement mode for rules.
/// </summary>
public enum EnforcementMode
{
    /// <summary>
    /// Rule is disabled - does not fire.
    /// </summary>
    OFF = 0,

    /// <summary>
    /// Rule fires but only logs (shadow/dry-run mode).
    /// </summary>
    OBSERVE = 1,

    /// <summary>
    /// Rule fires and takes action (live enforcement mode).
    /// </summary>
    ENFORCE = 2
}

/// <summary>
/// Static class containing enforcement rule names.
/// </summary>
public static class EnforcementRuleNames
{
    public const string PostedNotSpendableNoHold = "POSTED_NOT_SPENDABLE_NO_HOLD";
    public const string DestinationNotCredited = "DESTINATION_NOT_CREDITED";
    public const string DelayWithoutHoldReason = "DELAY_WITHOUT_HOLD_REASON";
}

/// <summary>
/// Authority configuration for human gate and delegation.
/// </summary>
public class AuthorityConfig
{
    /// <summary>
    /// Human gate configuration.
    /// </summary>
    public HumanGateConfig HumanGate { get; set; } = new();
}

/// <summary>
/// Human gate configuration for authorization.
/// </summary>
public class HumanGateConfig
{
    /// <summary>
    /// Gate mode: SINGLE_STEP, MULTI_STEP, DISABLED.
    /// </summary>
    public string Mode { get; set; } = "SINGLE_STEP";

    /// <summary>
    /// Required actor email for authorization.
    /// </summary>
    public string RequiredActor { get; set; } = "bryan@korenet.cloud";

    /// <summary>
    /// Enforce strict identity verification.
    /// </summary>
    public bool EnforceStrictIdentity { get; set; } = true;

    /// <summary>
    /// Allow delegation of authorization.
    /// </summary>
    public bool AllowDelegation { get; set; } = false;
}

/// <summary>
/// Global policies for escalation behavior.
/// </summary>
public class GlobalPoliciesConfig
{
    /// <summary>
    /// No silent failures - all failures must be logged and escalated.
    /// </summary>
    public bool NoSilentFailures { get; set; } = true;

    /// <summary>
    /// Escalation is monotonic - can only increase, never decrease.
    /// </summary>
    public bool EscalationMonotonic { get; set; } = true;

    /// <summary>
    /// Evidence is required for all escalations.
    /// </summary>
    public bool EvidenceRequired { get; set; } = true;

    /// <summary>
    /// Never accuse - maintain neutral tone in all communications.
    /// </summary>
    public bool AccuseNever { get; set; } = true;

    /// <summary>
    /// Always record all actions for audit trail.
    /// </summary>
    public bool RecordAlways { get; set; } = true;
}

/// <summary>
/// Transaction scope configuration.
/// </summary>
public class TransactionScopeConfig
{
    /// <summary>
    /// Transaction types to include in monitoring.
    /// </summary>
    public List<string> Include { get; set; } = new()
    {
        "treasury_transfer",
        "mt103",
        "internal_credit",
        "journal_posting"
    };

    /// <summary>
    /// Exclude zero-value transactions.
    /// </summary>
    public bool ExcludeZeroValue { get; set; } = true;

    /// <summary>
    /// Default lookback period in days.
    /// </summary>
    public int DefaultLookbackDays { get; set; } = 90;
}

/// <summary>
/// SLA timer defaults for each tier in hours.
/// </summary>
public class SlaTimerDefaults
{
    /// <summary>
    /// Tier 0 SLA in hours (24h default).
    /// </summary>
    public int Tier0Hours { get; set; } = 24;

    /// <summary>
    /// Tier 1 SLA in hours (48h default).
    /// </summary>
    public int Tier1Hours { get; set; } = 48;

    /// <summary>
    /// Tier 2 SLA in hours (72h default).
    /// </summary>
    public int Tier2Hours { get; set; } = 72;

    /// <summary>
    /// Tier 3 SLA in hours (120h default).
    /// </summary>
    public int Tier3Hours { get; set; } = 120;

    /// <summary>
    /// Tier 4 SLA in hours (168h default).
    /// </summary>
    public int Tier4Hours { get; set; } = 168;

    /// <summary>
    /// Gets the SLA hours for a specific tier.
    /// </summary>
    public int GetSlaHours(int tier) => tier switch
    {
        0 => Tier0Hours,
        1 => Tier1Hours,
        2 => Tier2Hours,
        3 => Tier3Hours,
        4 => Tier4Hours,
        _ => Tier4Hours
    };

    /// <summary>
    /// Gets the SLA timespan for a specific tier.
    /// </summary>
    public TimeSpan GetSlaTimeSpan(int tier) => TimeSpan.FromHours(GetSlaHours(tier));
}

/// <summary>
/// Tier definition for escalation workflow.
/// </summary>
public class TierDefinition
{
    /// <summary>
    /// Tier number (0-5).
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// Tier name for display.
    /// </summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>
    /// Whether this tier auto-escalates.
    /// </summary>
    public bool Auto { get; set; } = true;

    /// <summary>
    /// Whether human acknowledgment is required.
    /// </summary>
    public bool RequiresHumanAck { get; set; } = false;

    /// <summary>
    /// Trigger conditions for this tier.
    /// </summary>
    public List<string> On { get; set; } = new();

    /// <summary>
    /// Actions to execute at this tier.
    /// </summary>
    public List<string> Actions { get; set; } = new();

    /// <summary>
    /// Tone for communications at this tier.
    /// </summary>
    public string Tone { get; set; } = "neutral_technical";

    /// <summary>
    /// Next tier to escalate to.
    /// </summary>
    public string? Next { get; set; }

    /// <summary>
    /// Required response classifications.
    /// </summary>
    public RequiredResponseConfig? RequiredResponse { get; set; }

    /// <summary>
    /// Exit conditions for this tier.
    /// </summary>
    public TierExitConditions? Exit { get; set; }
}

/// <summary>
/// Required response configuration for a tier.
/// </summary>
public class RequiredResponseConfig
{
    /// <summary>
    /// One of these responses is required.
    /// </summary>
    public List<string> OneOf { get; set; } = new();
}

/// <summary>
/// Exit conditions for a tier.
/// </summary>
public class TierExitConditions
{
    /// <summary>
    /// Exit on acknowledgment received.
    /// </summary>
    public string? OnAck { get; set; }

    /// <summary>
    /// Exit on SLA breach.
    /// </summary>
    public string? OnSlaBreach { get; set; }

    /// <summary>
    /// Exit on no response.
    /// </summary>
    public string? OnNoResponse { get; set; }

    /// <summary>
    /// Exit on classification received.
    /// </summary>
    public string? OnClassification { get; set; }

    /// <summary>
    /// Exit on silence.
    /// </summary>
    public string? OnSilence { get; set; }

    /// <summary>
    /// Exit on written position received.
    /// </summary>
    public string? OnWrittenPosition { get; set; }

    /// <summary>
    /// Exit on intervention.
    /// </summary>
    public string? OnIntervention { get; set; }

    /// <summary>
    /// Exit on denial or silence.
    /// </summary>
    public string? OnDenialOrSilence { get; set; }

    /// <summary>
    /// Exit on human acknowledgment.
    /// </summary>
    public string? OnHumanAck { get; set; }
}

/// <summary>
/// Evidence requirements configuration.
/// </summary>
public class EvidenceRequirementsConfig
{
    /// <summary>
    /// Mandatory evidence fields.
    /// </summary>
    public List<string> Mandatory { get; set; } = new()
    {
        "kore_id",
        "correlation_id",
        "ledger_hash",
        "posting_timestamp",
        "absence_of_ack_proof"
    };

    /// <summary>
    /// Optional evidence fields.
    /// </summary>
    public List<string> Optional { get; set; } = new()
    {
        "uetr",
        "lick_signature_hash",
        "uv_event_chain"
    };
}

/// <summary>
/// Audit configuration.
/// </summary>
public class AuditConfig
{
    /// <summary>
    /// Whether the audit log is immutable.
    /// </summary>
    public bool ImmutableLog { get; set; } = true;

    /// <summary>
    /// Hash algorithm for audit entries.
    /// </summary>
    public string HashAlgorithm { get; set; } = "SHA256";

    /// <summary>
    /// Storage locations for audit data.
    /// </summary>
    public List<string> Store { get; set; } = new()
    {
        "koreledger",
        "blob_storage"
    };
}

/// <summary>
/// Escalation case tracking entity.
/// </summary>
public class EscalationCase
{
    /// <summary>
    /// Unique case identifier.
    /// </summary>
    public string CaseId { get; set; } = string.Empty;

    /// <summary>
    /// KoreNet transaction identifier.
    /// </summary>
    public Guid KoreId { get; set; }

    /// <summary>
    /// Correlation identifier for tracing.
    /// </summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// Current tier (0-5).
    /// </summary>
    public int CurrentTier { get; set; }

    /// <summary>
    /// Current tier name.
    /// </summary>
    public string CurrentTierName { get; set; } = string.Empty;

    /// <summary>
    /// Case status: OPEN, PENDING_ACK, CLOSED, ESCALATED.
    /// </summary>
    public string Status { get; set; } = "OPEN";

    /// <summary>
    /// When the case was created.
    /// </summary>
    public DateTime CreatedAt { get; set; }

    /// <summary>
    /// When the current tier was entered.
    /// </summary>
    public DateTime TierEnteredAt { get; set; }

    /// <summary>
    /// When the next escalation is due.
    /// </summary>
    public DateTime? NextEscalationAt { get; set; }

    /// <summary>
    /// Last action taken.
    /// </summary>
    public string? LastAction { get; set; }

    /// <summary>
    /// Last action timestamp.
    /// </summary>
    public DateTime? LastActionAt { get; set; }

    /// <summary>
    /// Evidence pack JSON.
    /// </summary>
    public string? EvidencePack { get; set; }

    /// <summary>
    /// Human acknowledgment details if received.
    /// </summary>
    public string? HumanAckBy { get; set; }

    /// <summary>
    /// Human acknowledgment timestamp.
    /// </summary>
    public DateTime? HumanAckAt { get; set; }

    /// <summary>
    /// Resolution details if closed.
    /// </summary>
    public string? Resolution { get; set; }

    /// <summary>
    /// When the case was closed.
    /// </summary>
    public DateTime? ClosedAt { get; set; }

    /// <summary>
    /// Audit hash chain.
    /// </summary>
    public string? AuditHash { get; set; }

    // --- Transaction context fields for escalation channel routing ---

    /// <summary>
    /// Bank code or SWIFT BIC (e.g. "FNB", "CAPITEC", "ABSA").
    /// Used by Bank/KORS/GBCC channels for per-bank routing and automation decisions.
    /// </summary>
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// Payment rail (e.g. "EFT", "RTC", "SWIFT").
    /// </summary>
    public string Rail { get; set; } = string.Empty;

    /// <summary>
    /// Transfer identifier.
    /// </summary>
    public string? TransferId { get; set; }

    /// <summary>
    /// Beneficiary name.
    /// </summary>
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Beneficiary account number.
    /// </summary>
    public string? BeneficiaryAccount { get; set; }

    /// <summary>
    /// Transaction amount.
    /// </summary>
    public decimal Amount { get; set; }

    /// <summary>
    /// Transaction currency (e.g. "ZAR", "USD").
    /// </summary>
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Value date of the transaction.
    /// </summary>
    public DateOnly ValueDate { get; set; }

    /// <summary>
    /// SWIFT UETR (Unique End-to-End Transaction Reference).
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// EFT confirmation identifier.
    /// </summary>
    public string? EftConfirmationId { get; set; }

    /// <summary>
    /// Credit confirmation identifier.
    /// </summary>
    public string? CreditConfirmationId { get; set; }

    /// <summary>
    /// When the first credit was confirmed.
    /// Null when no credit has been confirmed yet.
    /// </summary>
    public DateTime? FirstCreditConfirmedAt { get; set; }

    /// <summary>
    /// Time elapsed since credit was confirmed.
    /// Null when no credit has been confirmed yet.
    /// </summary>
    public TimeSpan? TimeSinceCreditConfirmed { get; set; }
}

/// <summary>
/// Audit entry for immutable logging.
/// </summary>
public class EscalationAuditEntry
{
    /// <summary>
    /// Unique entry identifier.
    /// </summary>
    public string EntryId { get; set; } = Guid.NewGuid().ToString();

    /// <summary>
    /// Case identifier.
    /// </summary>
    public string CaseId { get; set; } = string.Empty;

    /// <summary>
    /// KoreNet transaction identifier.
    /// </summary>
    public Guid KoreId { get; set; }

    /// <summary>
    /// Tier at time of entry.
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// Action taken.
    /// </summary>
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Action details JSON.
    /// </summary>
    public string? Details { get; set; }

    /// <summary>
    /// Actor who performed the action.
    /// </summary>
    public string Actor { get; set; } = "SENTINEL_SYSTEM";

    /// <summary>
    /// Timestamp of the action.
    /// </summary>
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Previous entry hash for chain integrity.
    /// </summary>
    public string? PreviousHash { get; set; }

    /// <summary>
    /// Current entry hash.
    /// </summary>
    public string Hash { get; set; } = string.Empty;

    /// <summary>
    /// Computes the SHA256 hash for this entry.
    /// </summary>
    public string ComputeHash()
    {
        var content = $"{EntryId}|{CaseId}|{KoreId}|{Tier}|{Action}|{Details}|{Actor}|{Timestamp:O}|{PreviousHash}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
        return Convert.ToHexString(bytes);
    }

    /// <summary>
    /// Sets the hash for this entry.
    /// </summary>
    public void SetHash()
    {
        Hash = ComputeHash();
    }

    /// <summary>
    /// Verifies the hash integrity.
    /// </summary>
    public bool VerifyHash()
    {
        return Hash == ComputeHash();
    }
}

/// <summary>
/// Human gate authorization request.
/// </summary>
public class HumanGateAuthorizationRequest
{
    /// <summary>
    /// Request identifier.
    /// </summary>
    public string RequestId { get; set; } = Guid.NewGuid().ToString();

    /// <summary>
    /// Case identifier.
    /// </summary>
    public string CaseId { get; set; } = string.Empty;

    /// <summary>
    /// KoreNet transaction identifier.
    /// </summary>
    public Guid KoreId { get; set; }

    /// <summary>
    /// Tier requiring authorization.
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// Action requiring authorization.
    /// </summary>
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Required actor email.
    /// </summary>
    public string RequiredActor { get; set; } = string.Empty;

    /// <summary>
    /// Request timestamp.
    /// </summary>
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Request expiration.
    /// </summary>
    public DateTime ExpiresAt { get; set; }

    /// <summary>
    /// Evidence pack for review.
    /// </summary>
    public string? EvidencePack { get; set; }

    /// <summary>
    /// Status: PENDING, APPROVED, DENIED, EXPIRED.
    /// </summary>
    public string Status { get; set; } = "PENDING";

    /// <summary>
    /// Authorized by (if approved).
    /// </summary>
    public string? AuthorizedBy { get; set; }

    /// <summary>
    /// Authorization timestamp.
    /// </summary>
    public DateTime? AuthorizedAt { get; set; }

    /// <summary>
    /// Denial reason (if denied).
    /// </summary>
    public string? DenialReason { get; set; }
}

/// <summary>
/// Human gate authorization response.
/// </summary>
public class HumanGateAuthorizationResponse
{
    /// <summary>
    /// Request identifier.
    /// </summary>
    public string RequestId { get; set; } = string.Empty;

    /// <summary>
    /// Whether authorization was granted.
    /// </summary>
    public bool Authorized { get; set; }

    /// <summary>
    /// Actor who authorized/denied.
    /// </summary>
    public string Actor { get; set; } = string.Empty;

    /// <summary>
    /// Response timestamp.
    /// </summary>
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Reason for denial (if denied).
    /// </summary>
    public string? DenialReason { get; set; }

    /// <summary>
    /// LICK signature for verification.
    /// </summary>
    public string? LickSignature { get; set; }
}

/// <summary>
/// Tier action types.
/// </summary>
public static class TierActions
{
    public const string START_TIMER = "START_TIMER";
    public const string CORRELATE_IDS = "CORRELATE_IDS";
    public const string PASSIVE_POLL = "PASSIVE_POLL";
    public const string SEND_TECH_INQUIRY = "SEND_TECH_INQUIRY";
    public const string SEND_OPS_EVIDENCE = "SEND_OPS_EVIDENCE";
    public const string REQUEST_CLASSIFICATION = "REQUEST_CLASSIFICATION";
    public const string ISSUE_COMPLIANCE_NOTICE = "ISSUE_COMPLIANCE_NOTICE";
    public const string ISSUE_EXEC_BRIEF = "ISSUE_EXEC_BRIEF";
    public const string PREP_REGULATORY_PACK = "PREP_REGULATORY_PACK";
}

/// <summary>
/// Tier names.
/// </summary>
public static class TierNames
{
    public const string OBSERVATION = "OBSERVATION";
    public const string TECHNICAL_NUDGE = "TECHNICAL_NUDGE";
    public const string OPS_ESCALATION = "OPS_ESCALATION";
    public const string COMPLIANCE_NOTICE = "COMPLIANCE_NOTICE";
    public const string EXEC_NOTICE = "EXEC_NOTICE";
    public const string REGULATORY_READY = "REGULATORY_READY";
}

/// <summary>
/// Case statuses.
/// </summary>
public static class CaseStatuses
{
    public const string OPEN = "OPEN";
    public const string PENDING_ACK = "PENDING_ACK";
    public const string PENDING_HUMAN_GATE = "PENDING_HUMAN_GATE";
    public const string ESCALATED = "ESCALATED";
    public const string CLOSED = "CLOSED";
    public const string RESOLVED = "RESOLVED";
}

/// <summary>
/// Trigger conditions.
/// </summary>
public static class TriggerConditions
{
    public const string POSTED_INTERNAL_ACK_MISSING = "POSTED_INTERNAL && ACK_MISSING";
    public const string SLA_BREACH = "SLA_BREACH";
    public const string REPEATED_NON_RESPONSE = "REPEATED_NON_RESPONSE";
    public const string UNEXPLAINED_NON_RESPONSE = "UNEXPLAINED_NON_RESPONSE";
    public const string PROLONGED_NON_RESPONSE = "PROLONGED_NON_RESPONSE";
    public const string MATERIAL_OBSTRUCTION = "MATERIAL_OBSTRUCTION";
}

/// <summary>
/// Bank-specific SLA overrides configuration.
/// </summary>
public class SlaOverridesConfig
{
    /// <summary>
    /// Default SLA configuration when no bank match is found.
    /// </summary>
    public DefaultSlaConfig Default { get; set; } = new();

    /// <summary>
    /// Bank-specific SLA configurations.
    /// </summary>
    public Dictionary<string, BankSlaConfig> Banks { get; set; } = new();

    /// <summary>
    /// Gets the effective SLA configuration for a transaction based on SWIFT BIC.
    /// </summary>
    public BankSlaConfig? GetBankConfig(string? swiftBic, string? country = null)
    {
        if (string.IsNullOrEmpty(swiftBic))
            return null;

        foreach (var (bankName, config) in Banks)
        {
            if (config.Match.Matches(swiftBic, country))
                return config;
        }

        return null;
    }

    /// <summary>
    /// Gets the effective SLA hours for a tier, considering bank overrides.
    /// </summary>
    public int GetEffectiveSlaHours(int tier, string? swiftBic, string? country = null)
    {
        var bankConfig = GetBankConfig(swiftBic, country);
        if (bankConfig?.Sla != null)
        {
            return bankConfig.Sla.GetSlaHours(tier);
        }
        return Default.GetSlaHours(tier);
    }

    /// <summary>
    /// Gets the effective SLA timespan for a tier, considering bank overrides.
    /// </summary>
    public TimeSpan GetEffectiveSlaTimeSpan(int tier, string? swiftBic, string? country = null)
    {
        return TimeSpan.FromHours(GetEffectiveSlaHours(tier, swiftBic, country));
    }

    /// <summary>
    /// Gets the effective policies for a transaction, considering bank overrides.
    /// </summary>
    public BankPoliciesConfig GetEffectivePolicies(string? swiftBic, string? country = null)
    {
        var bankConfig = GetBankConfig(swiftBic, country);
        if (bankConfig?.Policies != null)
        {
            return bankConfig.Policies;
        }
        return new BankPoliciesConfig
        {
            BusinessHoursOnly = Default.BusinessHoursOnly
        };
    }
}

/// <summary>
/// Default SLA configuration.
/// </summary>
public class DefaultSlaConfig
{
    /// <summary>
    /// Tier 0 SLA in hours (24h default).
    /// </summary>
    public int Tier0Hours { get; set; } = 24;

    /// <summary>
    /// Tier 1 SLA in hours (48h default).
    /// </summary>
    public int Tier1Hours { get; set; } = 48;

    /// <summary>
    /// Tier 2 SLA in hours (72h default).
    /// </summary>
    public int Tier2Hours { get; set; } = 72;

    /// <summary>
    /// Tier 3 SLA in hours (120h default).
    /// </summary>
    public int Tier3Hours { get; set; } = 120;

    /// <summary>
    /// Tier 4 SLA in hours (168h default).
    /// </summary>
    public int Tier4Hours { get; set; } = 168;

    /// <summary>
    /// Materiality thresholds for escalation decisions.
    /// </summary>
    public MaterialityThresholds MaterialityThresholds { get; set; } = new();

    /// <summary>
    /// Whether to only count business hours for SLA.
    /// </summary>
    public bool BusinessHoursOnly { get; set; } = false;

    /// <summary>
    /// Gets the SLA hours for a specific tier.
    /// </summary>
    public int GetSlaHours(int tier) => tier switch
    {
        0 => Tier0Hours,
        1 => Tier1Hours,
        2 => Tier2Hours,
        3 => Tier3Hours,
        4 => Tier4Hours,
        _ => Tier4Hours
    };
}

/// <summary>
/// Materiality thresholds for escalation decisions.
/// </summary>
public class MaterialityThresholds
{
    /// <summary>
    /// High value threshold in USD.
    /// </summary>
    public decimal HighValueUsd { get; set; } = 1000000;

    /// <summary>
    /// Medium value threshold in USD.
    /// </summary>
    public decimal MediumValueUsd { get; set; } = 100000;
}

/// <summary>
/// Bank-specific SLA configuration.
/// </summary>
public class BankSlaConfig
{
    /// <summary>
    /// Matching criteria for this bank.
    /// </summary>
    public BankMatchConfig Match { get; set; } = new();

    /// <summary>
    /// SLA timers for this bank.
    /// </summary>
    public BankSlaTimers? Sla { get; set; }

    /// <summary>
    /// Policies for this bank.
    /// </summary>
    public BankPoliciesConfig? Policies { get; set; }
}

/// <summary>
/// Bank matching configuration.
/// </summary>
public class BankMatchConfig
{
    /// <summary>
    /// Exact SWIFT BIC codes to match.
    /// </summary>
    public List<string> SwiftBic { get; set; } = new();

    /// <summary>
    /// SWIFT BIC prefixes to match.
    /// </summary>
    public List<string> SwiftBicPrefix { get; set; } = new();

    /// <summary>
    /// Country code to match.
    /// </summary>
    public string? Country { get; set; }

    /// <summary>
    /// Checks if the given SWIFT BIC and country match this configuration.
    /// </summary>
    public bool Matches(string swiftBic, string? country = null)
    {
        // Check exact SWIFT BIC match
        if (SwiftBic.Count > 0)
        {
            if (SwiftBic.Any(bic => string.Equals(bic, swiftBic, StringComparison.OrdinalIgnoreCase)))
            {
                // If country is specified in config, it must also match
                if (!string.IsNullOrEmpty(Country) && !string.IsNullOrEmpty(country))
                {
                    return string.Equals(Country, country, StringComparison.OrdinalIgnoreCase);
                }
                return true;
            }
        }

        // Check SWIFT BIC prefix match
        if (SwiftBicPrefix.Count > 0)
        {
            if (SwiftBicPrefix.Any(prefix => swiftBic.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)))
            {
                return true;
            }
        }

        return false;
    }
}

/// <summary>
/// Bank-specific SLA timers.
/// </summary>
public class BankSlaTimers
{
    /// <summary>
    /// Tier 0 SLA in hours.
    /// </summary>
    public int Tier0Hours { get; set; }

    /// <summary>
    /// Tier 1 SLA in hours.
    /// </summary>
    public int Tier1Hours { get; set; }

    /// <summary>
    /// Tier 2 SLA in hours.
    /// </summary>
    public int Tier2Hours { get; set; }

    /// <summary>
    /// Tier 3 SLA in hours.
    /// </summary>
    public int Tier3Hours { get; set; }

    /// <summary>
    /// Tier 4 SLA in hours.
    /// </summary>
    public int Tier4Hours { get; set; }

    /// <summary>
    /// Gets the SLA hours for a specific tier.
    /// </summary>
    public int GetSlaHours(int tier) => tier switch
    {
        0 => Tier0Hours,
        1 => Tier1Hours,
        2 => Tier2Hours,
        3 => Tier3Hours,
        4 => Tier4Hours,
        _ => Tier4Hours
    };
}

/// <summary>
/// Bank-specific policies.
/// </summary>
public class BankPoliciesConfig
{
    /// <summary>
    /// Whether to only count business hours for SLA.
    /// </summary>
    public bool BusinessHoursOnly { get; set; } = false;

    /// <summary>
    /// Whether to escalate on weekends.
    /// </summary>
    public bool EscalateWeekends { get; set; } = true;

    /// <summary>
    /// Whether ops classification is required by tier 2.
    /// </summary>
    public bool RequireOpsClassificationByTier2 { get; set; } = false;

    /// <summary>
    /// Whether to fast-track if this is a treasury transfer.
    /// </summary>
    public bool FastTrackIfTreasuryTransfer { get; set; } = false;

    /// <summary>
    /// Whether to require UETR if available.
    /// </summary>
    public bool RequireUetrIfAvailable { get; set; } = false;

    /// <summary>
    /// Whether executive notice requires materiality threshold.
    /// </summary>
    public bool ExecutiveNoticeRequiresMateriality { get; set; } = false;

    /// <summary>
    /// Whether to fast-track if callback is missing.
    /// </summary>
    public bool FastTrackIfCallbackMissing { get; set; } = false;
}

/// <summary>
/// Known bank SWIFT BIC codes.
/// </summary>
public static class KnownBankBics
{
    // South African Banks
    public const string FNB = "FIRNZAJJ";
    public const string ABSA = "ABSAZAJJ";
    public const string INVESTEC = "INVEZAJJ";
    public const string NEDBANK = "NEDSZAJJ";
    public const string STANDARD_BANK = "SBZAZAJJ";

    // International Banks
    public const string WISE = "TRWIGB2L";

    // Bank prefixes
    public const string HSBC_PREFIX = "HBUK";
    public const string HSBC_PREFIX_ALT = "HSBC";
    public const string JPMORGAN_PREFIX = "CHAS";
}

/// <summary>
/// Templates configuration for escalation documents.
/// </summary>
public class TemplatesConfig
{
    /// <summary>
    /// Operations evidence pack template.
    /// </summary>
    public DocumentTemplate OpsEvidenceV1 { get; set; } = new()
    {
        TemplateId = "tpl_ops_evidence_v1",
        Title = "Operations Evidence Pack"
    };

    /// <summary>
    /// Compliance notice template.
    /// </summary>
    public DocumentTemplate ComplianceNoticeV1 { get; set; } = new()
    {
        TemplateId = "tpl_compliance_notice_v1",
        Title = "Compliance Notice — Request for Written Position"
    };

    /// <summary>
    /// Executive brief template.
    /// </summary>
    public DocumentTemplate ExecutiveBriefV1 { get; set; } = new()
    {
        TemplateId = "tpl_executive_brief_v1",
        Title = "Executive Brief — Unresolved Acknowledgement Gap"
    };

    /// <summary>
    /// Gets a template by its identifier.
    /// </summary>
    public DocumentTemplate? GetTemplate(string templateId)
    {
        return templateId switch
        {
            "tpl_ops_evidence_v1" => OpsEvidenceV1,
            "tpl_compliance_notice_v1" => ComplianceNoticeV1,
            "tpl_executive_brief_v1" => ExecutiveBriefV1,
            _ => null
        };
    }

    /// <summary>
    /// Gets all available templates.
    /// </summary>
    public IEnumerable<DocumentTemplate> GetAllTemplates()
    {
        yield return OpsEvidenceV1;
        yield return ComplianceNoticeV1;
        yield return ExecutiveBriefV1;
    }
}

/// <summary>
/// Document template definition with sections and variable placeholders.
/// </summary>
public class DocumentTemplate
{
    /// <summary>
    /// Unique template identifier.
    /// </summary>
    public string TemplateId { get; set; } = string.Empty;

    /// <summary>
    /// Document title.
    /// </summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// Template sections.
    /// </summary>
    public List<TemplateSection> Sections { get; set; } = new();

    /// <summary>
    /// Renders the template with the provided variables.
    /// </summary>
    public RenderedDocument Render(TemplateVariables variables)
    {
        var rendered = new RenderedDocument
        {
            TemplateId = TemplateId,
            Title = Title,
            RenderedAt = DateTime.UtcNow
        };

        foreach (var section in Sections)
        {
            rendered.Sections.Add(new RenderedSection
            {
                Heading = section.Heading,
                Body = RenderBody(section.Body, variables)
            });
        }

        return rendered;
    }

    private static string RenderBody(string body, TemplateVariables variables)
    {
        if (string.IsNullOrEmpty(body))
            return string.Empty; // Production: empty string return

        var result = body;

        // Replace mustache-style variables {{variable_name}}
        result = result.Replace("{{kore_id}}", variables.KoreId ?? "N/A");
        result = result.Replace("{{correlation_id}}", variables.CorrelationId ?? "N/A");
        result = result.Replace("{{uetr}}", variables.Uetr ?? "N/A");
        result = result.Replace("{{amount}}", variables.Amount?.ToString("N2") ?? "N/A");
        result = result.Replace("{{currency}}", variables.Currency ?? "N/A");
        result = result.Replace("{{value_date}}", variables.ValueDate?.ToString("yyyy-MM-dd") ?? "N/A");
        result = result.Replace("{{beneficiary_name}}", variables.BeneficiaryName ?? "N/A");
        result = result.Replace("{{beneficiary_account}}", variables.BeneficiaryAccount ?? "N/A");
        result = result.Replace("{{bank}}", variables.Bank ?? "N/A");
        result = result.Replace("{{channel}}", variables.Channel ?? "N/A");
        result = result.Replace("{{posting_timestamp}}", variables.PostingTimestamp?.ToString("O") ?? "N/A");
        result = result.Replace("{{ledger_hash}}", variables.LedgerHash ?? "N/A");
        result = result.Replace("{{posting_reference}}", variables.PostingReference ?? "N/A");
        result = result.Replace("{{now}}", DateTime.UtcNow.ToString("O"));
        result = result.Replace("{{absence_of_ack_proof}}", variables.AbsenceOfAckProof ?? "No external acknowledgement received within monitoring window.");
        result = result.Replace("{{timeline}}", variables.Timeline ?? "See attached timeline document.");
        result = result.Replace("{{open_questions}}", variables.OpenQuestions ?? "Awaiting clarification on transaction status.");
        result = result.Replace("{{evidence_index}}", variables.EvidenceIndex ?? "See attached evidence pack.");

        return result;
    }
}

/// <summary>
/// Template section definition.
/// </summary>
public class TemplateSection
{
    /// <summary>
    /// Section heading.
    /// </summary>
    public string Heading { get; set; } = string.Empty;

    /// <summary>
    /// Section body with mustache-style variable placeholders.
    /// </summary>
    public string Body { get; set; } = string.Empty;
}

/// <summary>
/// Variables for template rendering.
/// </summary>
public class TemplateVariables
{
    /// <summary>
    /// KoreNet transaction identifier.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Correlation identifier for tracing.
    /// </summary>
    public string? CorrelationId { get; set; }

    /// <summary>
    /// UETR (Unique End-to-End Transaction Reference) if available.
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Transaction amount.
    /// </summary>
    public decimal? Amount { get; set; }

    /// <summary>
    /// Transaction currency.
    /// </summary>
    public string? Currency { get; set; }

    /// <summary>
    /// Value date of the transaction.
    /// </summary>
    public DateTime? ValueDate { get; set; }

    /// <summary>
    /// Beneficiary name.
    /// </summary>
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Beneficiary account number.
    /// </summary>
    public string? BeneficiaryAccount { get; set; }

    /// <summary>
    /// Bank name.
    /// </summary>
    public string? Bank { get; set; }

    /// <summary>
    /// Payment channel.
    /// </summary>
    public string? Channel { get; set; }

    /// <summary>
    /// Posting timestamp.
    /// </summary>
    public DateTime? PostingTimestamp { get; set; }

    /// <summary>
    /// Ledger hash (SHA256).
    /// </summary>
    public string? LedgerHash { get; set; }

    /// <summary>
    /// Posting reference.
    /// </summary>
    public string? PostingReference { get; set; }

    /// <summary>
    /// Proof of absence of acknowledgement.
    /// </summary>
    public string? AbsenceOfAckProof { get; set; }

    /// <summary>
    /// Timeline for executive brief.
    /// </summary>
    public string? Timeline { get; set; }

    /// <summary>
    /// Open questions for executive brief.
    /// </summary>
    public string? OpenQuestions { get; set; }

    /// <summary>
    /// Evidence index for executive brief.
    /// </summary>
    public string? EvidenceIndex { get; set; }
}

/// <summary>
/// Rendered document output.
/// </summary>
public class RenderedDocument
{
    /// <summary>
    /// Template identifier used.
    /// </summary>
    public string TemplateId { get; set; } = string.Empty;

    /// <summary>
    /// Document title.
    /// </summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// Rendered sections.
    /// </summary>
    public List<RenderedSection> Sections { get; set; } = new();

    /// <summary>
    /// When the document was rendered.
    /// </summary>
    public DateTime RenderedAt { get; set; }

    /// <summary>
    /// Converts the rendered document to plain text.
    /// </summary>
    public string ToPlainText()
    {
        var sb = new StringBuilder();
        sb.AppendLine(new string('=', 60));
        sb.AppendLine(Title);
        sb.AppendLine(new string('=', 60));
        sb.AppendLine();

        foreach (var section in Sections)
        {
            sb.AppendLine(new string('-', 40));
            sb.AppendLine(section.Heading);
            sb.AppendLine(new string('-', 40));
            sb.AppendLine(section.Body);
            sb.AppendLine();
        }

        sb.AppendLine(new string('=', 60));
        sb.AppendLine($"Generated: {RenderedAt:O}");
        sb.AppendLine(new string('=', 60));

        return sb.ToString();
    }

    /// <summary>
    /// Converts the rendered document to JSON.
    /// </summary>
    public string ToJson()
    {
        return JsonSerializer.Serialize(this, new JsonSerializerOptions
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        });
    }
}

/// <summary>
/// Rendered section output.
/// </summary>
public class RenderedSection
{
    /// <summary>
    /// Section heading.
    /// </summary>
    public string Heading { get; set; } = string.Empty;

    /// <summary>
    /// Rendered section body.
    /// </summary>
    public string Body { get; set; } = string.Empty;
}

/// <summary>
/// Known template identifiers.
/// </summary>
public static class TemplateIds
{
    public const string OPS_EVIDENCE_V1 = "tpl_ops_evidence_v1";
    public const string COMPLIANCE_NOTICE_V1 = "tpl_compliance_notice_v1";
    public const string EXECUTIVE_BRIEF_V1 = "tpl_executive_brief_v1";
}

/// <summary>
/// ACK types monitored by Sentinel.
/// </summary>
public static class AckTypes
{
    public const string MT910 = "MT910";
    public const string MT950 = "MT950";
    public const string CAMT053 = "CAMT.053";
    public const string CAMT054 = "CAMT.054";
    public const string TREASURY_JOURNAL = "Treasury Journal";
    public const string PROVIDER_CALLBACKS = "Provider Callbacks";

    public static readonly string[] All = new[]
    {
        MT910, MT950, CAMT053, CAMT054, TREASURY_JOURNAL, PROVIDER_CALLBACKS
    };

    public static string GetMonitoredTypesString() => string.Join(", ", All);
}

/// <summary>
/// Dashboard configuration for Sentinel monitoring views.
/// </summary>
public class DashboardConfig
{
    /// <summary>
    /// Dashboard version.
    /// </summary>
    public string Version { get; set; } = "1.0";

    /// <summary>
    /// Entity definitions for the dashboard.
    /// </summary>
    public DashboardEntities Entities { get; set; } = new();

    /// <summary>
    /// View definitions for the dashboard.
    /// </summary>
    public DashboardViews Views { get; set; } = new();
}

/// <summary>
/// Dashboard entity definitions.
/// </summary>
public class DashboardEntities
{
    /// <summary>
    /// Transaction case entity definition.
    /// </summary>
    public EntityDefinition TransactionCase { get; set; } = new()
    {
        Keys = new List<string> { "kore_id" }
    };

    /// <summary>
    /// Escalation event entity definition.
    /// </summary>
    public EntityDefinition EscalationEvent { get; set; } = new()
    {
        Keys = new List<string> { "event_id" }
    };
}

/// <summary>
/// Entity definition with keys and fields.
/// </summary>
public class EntityDefinition
{
    /// <summary>
    /// Primary key fields.
    /// </summary>
    public List<string> Keys { get; set; } = new();

    /// <summary>
    /// Field definitions (field name -> type).
    /// </summary>
    public Dictionary<string, string> Fields { get; set; } = new();
}

/// <summary>
/// Dashboard view definitions.
/// </summary>
public class DashboardViews
{
    /// <summary>
    /// Board view for executive oversight.
    /// </summary>
    public DashboardViewDefinition BoardView { get; set; } = new()
    {
        Filters = new List<string> { "tier>=2", "materiality in (HIGH,MEDIUM)" },
        Columns = new List<string> { "kore_id", "bank", "amount", "currency", "tier", "ack_status", "sla_deadline_at", "risk_flags", "next_action" }
    };

    /// <summary>
    /// Regulator view for compliance reporting.
    /// </summary>
    public DashboardViewDefinition RegulatorView { get; set; } = new()
    {
        Filters = new List<string> { "tier>=3" },
        Columns = new List<string> { "kore_id", "bank", "channel", "amount", "currency", "value_date", "posted_at", "tier", "ack_status", "evidence_pack_uris", "audit_hash_manifest_uri" }
    };

    /// <summary>
    /// Operations cockpit for day-to-day monitoring.
    /// </summary>
    public DashboardViewDefinition OpsCockpit { get; set; } = new()
    {
        Filters = new List<string>(),
        Columns = new List<string> { "kore_id", "bank", "channel", "ack_types_seen", "tier", "sla_deadline_at", "last_response_classification", "next_action" }
    };

    /// <summary>
    /// Gets a view by name.
    /// </summary>
    public DashboardViewDefinition? GetView(string viewName)
    {
        return viewName switch
        {
            "BoardView" => BoardView,
            "RegulatorView" => RegulatorView,
            "OpsCockpit" => OpsCockpit,
            _ => null
        };
    }
}

/// <summary>
/// Dashboard view definition with filters and columns.
/// </summary>
public class DashboardViewDefinition
{
    /// <summary>
    /// Filter expressions for the view.
    /// </summary>
    public List<string> Filters { get; set; } = new();

    /// <summary>
    /// Columns to display in the view.
    /// </summary>
    public List<string> Columns { get; set; } = new();
}

/// <summary>
/// Transaction case entity for dashboard display.
/// </summary>
public class TransactionCaseEntity
{
    /// <summary>
    /// KoreNet transaction identifier (primary key).
    /// </summary>
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Correlation identifier for tracing.
    /// </summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// UETR (Unique End-to-End Transaction Reference) if available.
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Bank name.
    /// </summary>
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// Payment channel.
    /// </summary>
    public string Channel { get; set; } = string.Empty;

    /// <summary>
    /// Transaction amount.
    /// </summary>
    public decimal Amount { get; set; }

    /// <summary>
    /// Transaction currency.
    /// </summary>
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Value date of the transaction.
    /// </summary>
    public DateTime ValueDate { get; set; }

    /// <summary>
    /// When the transaction was posted.
    /// </summary>
    public DateTime PostedAt { get; set; }

    /// <summary>
    /// Ledger hash (SHA256).
    /// </summary>
    public string LedgerHash { get; set; } = string.Empty;

    /// <summary>
    /// Acknowledgement status.
    /// </summary>
    public AckStatus AckStatus { get; set; } = AckStatus.ACK_MISSING;

    /// <summary>
    /// ACK types that have been received.
    /// </summary>
    public List<string> AckTypesSeen { get; set; } = new();

    /// <summary>
    /// Current escalation tier (0-5).
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// When the current tier was entered.
    /// </summary>
    public DateTime TierEnteredAt { get; set; }

    /// <summary>
    /// SLA deadline for current tier.
    /// </summary>
    public DateTime SlaDeadlineAt { get; set; }

    /// <summary>
    /// Materiality classification.
    /// </summary>
    public Materiality Materiality { get; set; } = Materiality.LOW;

    /// <summary>
    /// Risk flags for the transaction.
    /// </summary>
    public List<string> RiskFlags { get; set; } = new();

    /// <summary>
    /// Next action to be taken.
    /// </summary>
    public string NextAction { get; set; } = string.Empty;

    /// <summary>
    /// Case owner.
    /// </summary>
    public string Owner { get; set; } = string.Empty;

    /// <summary>
    /// Last contact timestamp.
    /// </summary>
    public DateTime? LastContactAt { get; set; }

    /// <summary>
    /// Last response classification.
    /// </summary>
    public ResponseClassification? LastResponseClassification { get; set; }

    /// <summary>
    /// URIs to evidence pack documents.
    /// </summary>
    public List<string> EvidencePackUris { get; set; } = new();

    /// <summary>
    /// URI to audit hash manifest.
    /// </summary>
    public string? AuditHashManifestUri { get; set; }
}

/// <summary>
/// Escalation event entity for audit trail.
/// </summary>
public class EscalationEventEntity
{
    /// <summary>
    /// Unique event identifier (primary key).
    /// </summary>
    public string EventId { get; set; } = Guid.NewGuid().ToString();

    /// <summary>
    /// KoreNet transaction identifier.
    /// </summary>
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Event timestamp.
    /// </summary>
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Tier at time of event.
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// Action taken.
    /// </summary>
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Outcome of the action.
    /// </summary>
    public string Outcome { get; set; } = string.Empty;

    /// <summary>
    /// URI to artifact generated by the action.
    /// </summary>
    public string? ArtifactUri { get; set; }

    /// <summary>
    /// Hash for audit integrity.
    /// </summary>
    public string? Hash { get; set; }
}

/// <summary>
/// Acknowledgement status enumeration.
/// </summary>
public enum AckStatus
{
    ACK_RECEIVED,
    ACK_MISSING,
    ACK_PARTIAL,
    ACK_REJECTED
}

/// <summary>
/// Materiality classification enumeration.
/// </summary>
public enum Materiality
{
    LOW,
    MEDIUM,
    HIGH
}

/// <summary>
/// Response classification enumeration.
/// </summary>
public enum ResponseClassification
{
    CONFIRMED_DELAY,
    COMPLIANCE_REVIEW,
    UNEXPLAINED_NON_RESPONSE,
    WRITTEN_REFUSAL
}

/// <summary>
/// Dashboard view names.
/// </summary>
public static class DashboardViewNames
{
    public const string BOARD_VIEW = "BoardView";
    public const string REGULATOR_VIEW = "RegulatorView";
    public const string OPS_COCKPIT = "OpsCockpit";
}

/// <summary>
/// Transaction case field names.
/// </summary>
public static class TransactionCaseFields
{
    public const string KORE_ID = "kore_id";
    public const string CORRELATION_ID = "correlation_id";
    public const string UETR = "uetr";
    public const string BANK = "bank";
    public const string CHANNEL = "channel";
    public const string AMOUNT = "amount";
    public const string CURRENCY = "currency";
    public const string VALUE_DATE = "value_date";
    public const string POSTED_AT = "posted_at";
    public const string LEDGER_HASH = "ledger_hash";
    public const string ACK_STATUS = "ack_status";
    public const string ACK_TYPES_SEEN = "ack_types_seen";
    public const string TIER = "tier";
    public const string TIER_ENTERED_AT = "tier_entered_at";
    public const string SLA_DEADLINE_AT = "sla_deadline_at";
    public const string MATERIALITY = "materiality";
    public const string RISK_FLAGS = "risk_flags";
    public const string NEXT_ACTION = "next_action";
    public const string OWNER = "owner";
    public const string LAST_CONTACT_AT = "last_contact_at";
    public const string LAST_RESPONSE_CLASSIFICATION = "last_response_classification";
    public const string EVIDENCE_PACK_URIS = "evidence_pack_uris";
    public const string AUDIT_HASH_MANIFEST_URI = "audit_hash_manifest_uri";
}

/// <summary>
/// Escalation event field names.
/// </summary>
public static class EscalationEventFields
{
    public const string EVENT_ID = "event_id";
    public const string KORE_ID = "kore_id";
    public const string TIMESTAMP = "timestamp";
    public const string TIER = "tier";
    public const string ACTION = "action";
    public const string OUTCOME = "outcome";
    public const string ARTIFACT_URI = "artifact_uri";
    public const string HASH = "hash";
}

/// <summary>
/// KRPT (KoreNet Risk and Policy Triggering) configuration.
/// Event-driven trigger system for Sentinel escalation workflow.
/// </summary>
public class KrptConfig
{
    /// <summary>
    /// KRPT configuration version.
    /// </summary>
    public int Version { get; set; } = 1;

    /// <summary>
    /// KRPT namespace for event routing.
    /// </summary>
    public string Namespace { get; set; } = "korenet.krpt";

    /// <summary>
    /// Default settings for all triggers.
    /// </summary>
    public KrptDefaults Defaults { get; set; } = new();

    /// <summary>
    /// List of trigger definitions.
    /// </summary>
    public List<KrptTrigger> Triggers { get; set; } = new();

    /// <summary>
    /// Gets a trigger by name.
    /// </summary>
    public KrptTrigger? GetTrigger(string name)
    {
        return Triggers.FirstOrDefault(t => t.Name == name);
    }

    /// <summary>
    /// Gets all triggers that match a specific event type.
    /// </summary>
    public IEnumerable<KrptTrigger> GetTriggersForEvent(string eventType)
    {
        return Triggers.Where(t => t.When?.Event == eventType);
    }
}

/// <summary>
/// Default settings for KRPT triggers.
/// </summary>
public class KrptDefaults
{
    /// <summary>
    /// Whether to audit all trigger executions.
    /// </summary>
    public bool Audit { get; set; } = true;

    /// <summary>
    /// Whether human acknowledgment is required by default.
    /// </summary>
    public bool HumanAckRequired { get; set; } = true;

    /// <summary>
    /// Human acknowledgment configuration.
    /// </summary>
    public KrptHumanAckConfig HumanAck { get; set; } = new();

    /// <summary>
    /// Throttle settings for trigger execution.
    /// </summary>
    public KrptThrottles Throttles { get; set; } = new();

    /// <summary>
    /// Whether to run in dry-run mode (no actual actions).
    /// </summary>
    public bool DryRun { get; set; } = false;
}

/// <summary>
/// Human acknowledgment configuration for KRPT.
/// </summary>
public class KrptHumanAckConfig
{
    /// <summary>
    /// Acknowledgment mode: SINGLE_STEP, MULTI_STEP.
    /// </summary>
    public string Mode { get; set; } = "SINGLE_STEP";

    /// <summary>
    /// List of allowed actors for acknowledgment.
    /// </summary>
    public List<string> AllowedActors { get; set; } = new() { "bryan@korenet.cloud" };
}

/// <summary>
/// Throttle settings for KRPT trigger execution.
/// </summary>
public class KrptThrottles
{
    /// <summary>
    /// Maximum batch size for trigger execution.
    /// </summary>
    public int MaxBatchSize { get; set; } = 50;

    /// <summary>
    /// Maximum triggers per minute.
    /// </summary>
    public int MaxPerMinute { get; set; } = 200;
}

/// <summary>
/// KRPT trigger definition.
/// </summary>
public class KrptTrigger
{
    /// <summary>
    /// Unique trigger name.
    /// </summary>
    public string Name { get; set; } = string.Empty;

    /// <summary>
    /// When condition for the trigger.
    /// </summary>
    public KrptWhenCondition? When { get; set; }

    /// <summary>
    /// Action to execute when trigger fires.
    /// </summary>
    public KrptThenAction? Then { get; set; }
}

/// <summary>
/// When condition for a KRPT trigger.
/// </summary>
public class KrptWhenCondition
{
    /// <summary>
    /// Event type to match (e.g., LEDGER.POSTED, ACK.RECEIVED, TIMER.SLA_BREACH).
    /// </summary>
    public string Event { get; set; } = string.Empty;

    /// <summary>
    /// Event source (e.g., KoreLedger, ExternalAcks, Sentinel).
    /// </summary>
    public string Source { get; set; } = string.Empty;

    /// <summary>
    /// List of conditions that must all be true.
    /// </summary>
    public List<KrptCondition> Conditions { get; set; } = new();
}

/// <summary>
/// Individual condition for KRPT trigger matching.
/// </summary>
public class KrptCondition
{
    /// <summary>
    /// Field name to evaluate.
    /// </summary>
    public string Field { get; set; } = string.Empty;

    /// <summary>
    /// Comparison operator: ==, !=, >, <, >=, <=, exists, in.
    /// </summary>
    public string Op { get; set; } = "==";

    /// <summary>
    /// Value to compare against (for simple conditions).
    /// </summary>
    public object? Value { get; set; }

    /// <summary>
    /// Any-of conditions (OR logic within this condition).
    /// </summary>
    public List<KrptCondition>? Any { get; set; }

    /// <summary>
    /// Evaluates the condition against a field value.
    /// </summary>
    public bool Evaluate(object? fieldValue)
    {
        if (Any != null && Any.Count > 0)
        {
            return Any.Any(c => c.Evaluate(fieldValue));
        }

        return Op switch
        {
            "==" => Equals(fieldValue?.ToString(), Value?.ToString()),
            "!=" => !Equals(fieldValue?.ToString(), Value?.ToString()),
            ">" => CompareNumeric(fieldValue, Value) > 0,
            "<" => CompareNumeric(fieldValue, Value) < 0,
            ">=" => CompareNumeric(fieldValue, Value) >= 0,
            "<=" => CompareNumeric(fieldValue, Value) <= 0,
            "exists" => fieldValue != null,
            "in" => Value is IEnumerable<object> list && list.Any(v => Equals(fieldValue?.ToString(), v?.ToString())),
            _ => false
        };
    }

    private static int CompareNumeric(object? a, object? b)
    {
        if (a == null || b == null) return 0;
        if (decimal.TryParse(a.ToString(), out var aNum) && decimal.TryParse(b.ToString(), out var bNum))
        {
            return aNum.CompareTo(bNum);
        }
        return 0;
    }
}

/// <summary>
/// Action to execute when a KRPT trigger fires.
/// </summary>
public class KrptThenAction
{
    /// <summary>
    /// Workflow to invoke (e.g., sentinel.escalation).
    /// </summary>
    public string Workflow { get; set; } = string.Empty;

    /// <summary>
    /// Input parameters for the workflow.
    /// </summary>
    public KrptWorkflowInput Input { get; set; } = new();
}

/// <summary>
/// Input parameters for KRPT workflow execution.
/// </summary>
public class KrptWorkflowInput
{
    /// <summary>
    /// Action to perform (e.g., ENTER_TIER, CLOSE_CASE, PREP_TIER5_REGULATORY_PACK, MARK_READY_FOR_SUBMISSION).
    /// </summary>
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Target tier for tier-related actions.
    /// </summary>
    public int? Tier { get; set; }

    /// <summary>
    /// Whether this action requires human gate authorization.
    /// </summary>
    public bool RequiresHumanGate { get; set; } = false;
}

/// <summary>
/// KRPT event types.
/// </summary>
public static class KrptEventTypes
{
    public const string LEDGER_POSTED = "LEDGER.POSTED";
    public const string ACK_RECEIVED = "ACK.RECEIVED";
    public const string TIMER_SLA_BREACH = "TIMER.SLA_BREACH";
    public const string TIMER_NO_RESPONSE = "TIMER.NO_RESPONSE";
    public const string CASE_STATE = "CASE.STATE";
    public const string HUMAN_ACK = "HUMAN_ACK";
}

/// <summary>
/// KRPT event sources.
/// </summary>
public static class KrptEventSources
{
    public const string KORE_LEDGER = "KoreLedger";
    public const string EXTERNAL_ACKS = "ExternalAcks";
    public const string SENTINEL = "Sentinel";
}

/// <summary>
/// KRPT workflow actions.
/// </summary>
public static class KrptWorkflowActions
{
    public const string ENTER_TIER = "ENTER_TIER";
    public const string CLOSE_CASE = "CLOSE_CASE";
    public const string PREP_TIER5_REGULATORY_PACK = "PREP_TIER5_REGULATORY_PACK";
    public const string MARK_READY_FOR_SUBMISSION = "MARK_READY_FOR_SUBMISSION";
}

/// <summary>
/// KRPT trigger names.
/// </summary>
public static class KrptTriggerNames
{
    public const string TX_POSTED_INTERNAL_START_OBSERVATION = "tx_posted_internal_start_observation";
    public const string ACK_RECEIVED_CLOSE_CASE = "ack_received_close_case";
    public const string TIER0_SLA_BREACH_TO_TIER1 = "tier0_sla_breach_to_tier1";
    public const string TIER1_NO_RESPONSE_TO_TIER2 = "tier1_no_response_to_tier2";
    public const string TIER2_SILENCE_TO_TIER3 = "tier2_silence_to_tier3";
    public const string TIER3_SILENCE_TO_TIER4 = "tier3_silence_to_tier4";
    public const string TIER4_DENIAL_OR_SILENCE_TO_TIER5_PREPGATE = "tier4_denial_or_silence_to_tier5_prepgate";
    public const string TIER5_HUMAN_ACK_TO_READY_FOR_SUBMISSION = "tier5_human_ack_to_ready_for_submission";
}
