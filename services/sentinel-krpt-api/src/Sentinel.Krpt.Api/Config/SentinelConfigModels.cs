namespace Sentinel.Krpt.Api.Config;

public sealed class SentinelCoreConfig
{
    public int Version { get; set; } = 1;
    public string Mode { get; set; } = "LIVE";
    public string Environment { get; set; } = "prod";
    public AuthorityConfig Authority { get; set; } = new();
    public InvariantsConfig Invariants { get; set; } = new();
    public IntegrationConfig Integration { get; set; } = new();
}

public sealed class AuthorityConfig
{
    public HumanGateConfig HumanGate { get; set; } = new();
}

public sealed class HumanGateConfig
{
    public string Mode { get; set; } = "SINGLE_STEP";
    public string RequiredActor { get; set; } = "bryan@korenet.cloud";
    public List<string> AllowedActors { get; set; } = new() { "bryan@korenet.cloud" };
    public bool AllowDelegation { get; set; } = false;
    public bool EnforceStrictIdentity { get; set; } = true;
}

public sealed class InvariantsConfig
{
    public bool NoSilentFailures { get; set; } = true;
    public bool MonotonicEscalation { get; set; } = true;
    public bool Tier5IsPrepOnly { get; set; } = true;
    public bool EvidenceRequiredForEscalation { get; set; } = true;
    public bool ImmutableAudit { get; set; } = true;
}

public sealed class IntegrationConfig
{
    public string LickValidationEndpoint { get; set; } = "https://lick.korenet.cloud";
    public StorageConfig Storage { get; set; } = new();
    public BusConfig Bus { get; set; } = new();
}

public sealed class StorageConfig
{
    public string BlobContainer { get; set; } = "sentinel";
    public string LetterheadsPath { get; set; } = "letterheads/";
    public string SignaturesPath { get; set; } = "signatures/";
    public string EscalationsPath { get; set; } = "escalations/";
    public string HashesPath { get; set; } = "hashes/";
    public string ExportsPath { get; set; } = "exports/";
}

public sealed class BusConfig
{
    public string Namespace { get; set; } = "korenet";
    public BusTopicsConfig Topics { get; set; } = new();
}

public sealed class BusTopicsConfig
{
    public string Commands { get; set; } = "sentinel.case.actions";
    public string Events { get; set; } = "sentinel.case.events";
    public string Notifications { get; set; } = "sentinel.notifications";
    public string Deadletter { get; set; } = "sentinel.deadletter.review";
}

public sealed class EscalationPolicyConfig
{
    public SentinelTiersConfig Sentinel { get; set; } = new();
}

public sealed class SentinelTiersConfig
{
    public List<TierConfig> Tiers { get; set; } = new();
}

public sealed class TierConfig
{
    public int Tier { get; set; }
    public string State { get; set; } = string.Empty;
    public bool Auto { get; set; } = true;
    public bool PrepOnly { get; set; } = false;
    public List<string> On { get; set; } = new();
    public List<string> Actions { get; set; } = new();
    public int? NextOnSlaBreach { get; set; }
    public int? NextOnNoResponse { get; set; }
    public int? NextOnSilence { get; set; }
    public int? NextOnDenialOrSilence { get; set; }
    public RequiredResponseConfig? RequiredResponse { get; set; }
    public TierHumanGateConfig? HumanGate { get; set; }
}

public sealed class RequiredResponseConfig
{
    public List<string> OneOf { get; set; } = new();
}

public sealed class TierHumanGateConfig
{
    public string RequiredForState { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Actor { get; set; } = string.Empty;
}

public sealed class DocumentsConfig
{
    public EvidenceRequirementsConfig EvidenceRequirements { get; set; } = new();
}

public sealed class EvidenceRequirementsConfig
{
    public List<string> Mandatory { get; set; } = new();
    public List<string> Optional { get; set; } = new();
    public List<string> AckTypesMonitored { get; set; } = new();
    public List<string> ResponseClassifications { get; set; } = new();
    public DocumentRetentionConfig DocumentRetention { get; set; } = new();
    public HashVerificationConfig HashVerification { get; set; } = new();
}

public sealed class DocumentRetentionConfig
{
    public int Years { get; set; } = 7;
    public bool Immutable { get; set; } = true;
}

public sealed class HashVerificationConfig
{
    public string Algorithm { get; set; } = "SHA256";
    public bool ChainValidation { get; set; } = true;
}

public sealed class TemplatesConfig
{
    public TemplatesDefinition Templates { get; set; } = new();
}

public sealed class TemplatesDefinition
{
    public List<string> Variables { get; set; } = new();
    public DocumentTemplate? TplOpsEvidenceV1 { get; set; }
    public DocumentTemplate? TplComplianceNoticeV1 { get; set; }
    public DocumentTemplate? TplExecutiveBriefV1 { get; set; }
}

public sealed class DocumentTemplate
{
    public string Id { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public List<TemplateSection> Sections { get; set; } = new();
}

public sealed class TemplateSection
{
    public string Heading { get; set; } = string.Empty;
    public string Body { get; set; } = string.Empty;
}

public sealed class SlaOverridesConfig
{
    public SentinelSlaConfig Sentinel { get; set; } = new();
}

public sealed class SentinelSlaConfig
{
    public SlaOverridesDefinition SlaOverrides { get; set; } = new();
}

public sealed class SlaOverridesDefinition
{
    public DefaultSlaConfig Default { get; set; } = new();
    public Dictionary<string, BankSlaConfig> Banks { get; set; } = new();
}

public sealed class DefaultSlaConfig
{
    public int Tier0Hours { get; set; } = 24;
    public int Tier1Hours { get; set; } = 48;
    public int Tier2Hours { get; set; } = 72;
    public int Tier3Hours { get; set; } = 120;
    public int Tier4Hours { get; set; } = 168;
    public MaterialityThresholdsConfig MaterialityThresholds { get; set; } = new();
    public bool BusinessHoursOnly { get; set; } = false;
}

public sealed class MaterialityThresholdsConfig
{
    public decimal HighValueUsd { get; set; } = 1000000;
    public decimal MediumValueUsd { get; set; } = 100000;
}

public sealed class BankSlaConfig
{
    public BankMatchConfig Match { get; set; } = new();
    public BankSlaTimersConfig Sla { get; set; } = new();
    public Dictionary<string, bool> Policies { get; set; } = new();
}

public sealed class BankMatchConfig
{
    public List<string>? SwiftBic { get; set; }
    public List<string>? SwiftBicPrefix { get; set; }
}

public sealed class BankSlaTimersConfig
{
    public int Tier0Hours { get; set; } = 24;
    public int Tier1Hours { get; set; } = 48;
    public int Tier2Hours { get; set; } = 72;
    public int Tier3Hours { get; set; } = 120;
    public int Tier4Hours { get; set; } = 168;
}

public sealed class KrptTriggersConfig
{
    public KrptConfig Krpt { get; set; } = new();
}

public sealed class KrptConfig
{
    public int Version { get; set; } = 1;
    public string Namespace { get; set; } = "korenet.krpt";
    public KrptDefaultsConfig Defaults { get; set; } = new();
    public List<KrptTriggerConfig> Triggers { get; set; } = new();
}

public sealed class KrptDefaultsConfig
{
    public bool Audit { get; set; } = true;
    public bool HumanAckRequired { get; set; } = true;
    public KrptHumanAckConfig HumanAck { get; set; } = new();
    public KrptThrottlesConfig Throttles { get; set; } = new();
    public bool DryRun { get; set; } = false;
}

public sealed class KrptHumanAckConfig
{
    public string Mode { get; set; } = "SINGLE_STEP";
    public List<string> AllowedActors { get; set; } = new() { "bryan@korenet.cloud" };
}

public sealed class KrptThrottlesConfig
{
    public int MaxBatchSize { get; set; } = 50;
    public int MaxPerMinute { get; set; } = 200;
}

public sealed class KrptTriggerConfig
{
    public string Name { get; set; } = string.Empty;
    public KrptWhenConfig When { get; set; } = new();
    public KrptThenConfig Then { get; set; } = new();
}

public sealed class KrptWhenConfig
{
    public string Event { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public List<KrptConditionConfig> Conditions { get; set; } = new();
}

public sealed class KrptConditionConfig
{
    public string? Field { get; set; }
    public string? Op { get; set; }
    public object? Value { get; set; }
    public List<KrptConditionConfig>? Any { get; set; }
}

public sealed class KrptThenConfig
{
    public string Workflow { get; set; } = string.Empty;
    public KrptInputConfig Input { get; set; } = new();
}

public sealed class KrptInputConfig
{
    public string Action { get; set; } = string.Empty;
    public int? Tier { get; set; }
    public bool? RequiresHumanGate { get; set; }
}

public sealed class MergedSentinelConfig
{
    public SentinelCoreConfig Core { get; set; } = new();
    public EscalationPolicyConfig EscalationPolicy { get; set; } = new();
    public DocumentsConfig Documents { get; set; } = new();
    public TemplatesConfig Templates { get; set; } = new();
    public SlaOverridesConfig SlaOverrides { get; set; } = new();
    public KrptTriggersConfig KrptTriggers { get; set; } = new();
}
