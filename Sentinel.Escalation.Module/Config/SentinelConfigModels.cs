using System.Text.Json.Serialization;

namespace Sentinel.Escalation.Module.Config;

/// <summary>
/// Root configuration model for sentinel.core.yaml
/// </summary>
public sealed class SentinelCoreConfig
{
    public string Version { get; set; } = string.Empty;
    public string Module { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public AuthorityConfig Authority { get; set; } = new();
    public InvariantsConfig Invariants { get; set; } = new();
    public IntegrationConfig Integration { get; set; } = new();
    public AuditConfig Audit { get; set; } = new();
}

public sealed class AuthorityConfig
{
    public HumanGateConfig HumanGate { get; set; } = new();
}

public sealed class HumanGateConfig
{
    public string Mode { get; set; } = "SINGLE_STEP";
    public string RequiredActor { get; set; } = string.Empty;
    public List<string> AllowedActors { get; set; } = new();
    public bool DelegationAllowed { get; set; } = false;
}

public sealed class InvariantsConfig
{
    public bool MonotonicEscalation { get; set; } = true;
    public bool Tier5PrepOnly { get; set; } = true;
    public bool EvidenceRequiredForEscalation { get; set; } = true;
    public bool Sha256HashRequired { get; set; } = true;
}

public sealed class IntegrationConfig
{
    public ServiceBusConfig ServiceBus { get; set; } = new();
    public StorageConfig Storage { get; set; } = new();
}

public sealed class ServiceBusConfig
{
    public string Topic { get; set; } = string.Empty;
}

public sealed class StorageConfig
{
    public string ArtifactContainer { get; set; } = string.Empty;
    public int SignedUrlExpiryMinutes { get; set; } = 15;
}

public sealed class AuditConfig
{
    public bool LogConfigHashAtStartup { get; set; } = true;
    public bool EmitSev1OnConfigChange { get; set; } = true;
}

/// <summary>
/// SLA overrides configuration model for sla_overrides.yaml
/// </summary>
public sealed class SlaOverridesConfig
{
    public string Version { get; set; } = string.Empty;
    public DefaultSlaConfig Default { get; set; } = new();
    public List<BankSlaOverride> Banks { get; set; } = new();
}

public sealed class DefaultSlaConfig
{
    public int Tier0Hours { get; set; }
    public int Tier1Hours { get; set; }
    public int Tier2Hours { get; set; }
    public int Tier3Hours { get; set; }
    public int Tier4Hours { get; set; }
}

public sealed class BankSlaOverride
{
    public string? SwiftBic { get; set; }
    public string? SwiftBicPrefix { get; set; }
    public string? Country { get; set; }
    public string? BankName { get; set; }
    public int Tier0Hours { get; set; }
    public int Tier1Hours { get; set; }
    public int Tier2Hours { get; set; }
    public int Tier3Hours { get; set; }
    public int Tier4Hours { get; set; }
}

/// <summary>
/// Escalation policy configuration model for escalation_policy.yaml
/// </summary>
public sealed class EscalationPolicyConfig
{
    public string Version { get; set; } = string.Empty;
    public List<TierDefinition> Tiers { get; set; } = new();
    public List<string> TerminalStates { get; set; } = new();
}

public sealed class TierDefinition
{
    public int Tier { get; set; }
    public string Name { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public AutoEscalationConfig? AutoEscalation { get; set; }
    public List<string> RequiredEvidence { get; set; } = new();
    public string? DocumentType { get; set; }
    public bool DocumentMandatory { get; set; }
    public bool HumanGateRequired { get; set; }
}

public sealed class AutoEscalationConfig
{
    public bool Enabled { get; set; }
    public string Trigger { get; set; } = string.Empty;
}

/// <summary>
/// Documents configuration model for documents.yaml
/// </summary>
public sealed class DocumentsConfig
{
    public string Version { get; set; } = string.Empty;
    public PdfGenerationConfig PdfGeneration { get; set; } = new();
    public HashManifestConfig HashManifest { get; set; } = new();
}

public sealed class PdfGenerationConfig
{
    public string LetterheadPath { get; set; } = string.Empty;
    public SignatureConfig Signature { get; set; } = new();
    public RenderingConfig Rendering { get; set; } = new();
}

public sealed class SignatureConfig
{
    public bool Enabled { get; set; }
    public string SignatoryName { get; set; } = string.Empty;
    public string SignatoryTitle { get; set; } = string.Empty;
    public string SignatureImagePath { get; set; } = string.Empty;
}

public sealed class RenderingConfig
{
    public bool Deterministic { get; set; } = true;
    public string FontFamily { get; set; } = string.Empty;
    public int FontSize { get; set; }
}

public sealed class HashManifestConfig
{
    public string Algorithm { get; set; } = "SHA256";
    public bool IncludeInputPayloadHash { get; set; } = true;
    public bool IncludeTemplateId { get; set; } = true;
    public bool IncludeTimestamp { get; set; } = true;
}

/// <summary>
/// Templates configuration model for templates.yaml
/// </summary>
public sealed class TemplatesConfig
{
    public string Version { get; set; } = string.Empty;
    public Dictionary<string, TemplateDefinition> Templates { get; set; } = new();
}

public sealed class TemplateDefinition
{
    public string Name { get; set; } = string.Empty;
    public string Path { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public List<string> RequiredFields { get; set; } = new();
}

/// <summary>
/// Dashboard schema configuration model for dashboard.schema.json
/// </summary>
public sealed class DashboardSchemaConfig
{
    [JsonPropertyName("$schema")]
    public string Schema { get; set; } = string.Empty;
    public string Version { get; set; } = string.Empty;
    public Dictionary<string, DashboardViewDefinition> Views { get; set; } = new();
}

public sealed class DashboardViewDefinition
{
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public List<string> Columns { get; set; } = new();
    public List<string> AllowedRoles { get; set; } = new();
    public bool ExportOnly { get; set; }
    public List<string> AllowedExportFormats { get; set; } = new();
}

/// <summary>
/// KRPT triggers configuration model for triggers.yaml
/// </summary>
public sealed class KrptTriggersConfig
{
    public string Version { get; set; } = string.Empty;
    public List<KrptTriggerDefinition> Triggers { get; set; } = new();
}

public sealed class KrptTriggerDefinition
{
    public string Event { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public int? TargetTier { get; set; }
    public string Description { get; set; } = string.Empty;
    public List<string> Constraints { get; set; } = new();
}

/// <summary>
/// Combined configuration bundle for Sentinel Escalation Workflow
/// </summary>
public sealed class SentinelConfigBundle
{
    public SentinelCoreConfig Core { get; set; } = new();
    public SlaOverridesConfig SlaOverrides { get; set; } = new();
    public EscalationPolicyConfig EscalationPolicy { get; set; } = new();
    public DocumentsConfig Documents { get; set; } = new();
    public TemplatesConfig Templates { get; set; } = new();
    public DashboardSchemaConfig DashboardSchema { get; set; } = new();
    public KrptTriggersConfig KrptTriggers { get; set; } = new();
    
    /// <summary>
    /// SHA256 hash of the concatenated normalized configs
    /// </summary>
    public string ConfigBundleHash { get; set; } = string.Empty;
    
    /// <summary>
    /// Timestamp when the config was loaded
    /// </summary>
    public DateTimeOffset LoadedAtUtc { get; set; }
}
