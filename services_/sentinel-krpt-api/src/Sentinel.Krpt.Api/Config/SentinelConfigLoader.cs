using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace Sentinel.Krpt.Api.Config;

public interface ISentinelConfigLoader
{
    MergedSentinelConfig Load();
    void Validate(MergedSentinelConfig config);
}

public sealed class SentinelConfigLoader : ISentinelConfigLoader
{
    private readonly ILogger<SentinelConfigLoader> _logger;
    private readonly string _configBasePath;
    private readonly IDeserializer _yamlDeserializer;

    private static readonly string[] LoadOrder = new[]
    {
        "sentinel.core.yaml",
        "escalation_policy.yaml",
        "documents.yaml",
        "templates.yaml",
        "sla_overrides.yaml"
    };

    public SentinelConfigLoader(ILogger<SentinelConfigLoader> logger, string? configBasePath = null)
    {
        _logger = logger;
        _configBasePath = configBasePath ?? GetDefaultConfigPath();
        _yamlDeserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();
    }

    private static string GetDefaultConfigPath()
    {
        var envPath = Environment.GetEnvironmentVariable("SENTINEL_CONFIG_PATH");
        if (!string.IsNullOrEmpty(envPath))
            return envPath;

        var candidates = new[]
        {
            "/config/sentinel",
            "/app/config/sentinel",
            Path.Combine(AppContext.BaseDirectory, "config", "sentinel"),
            Path.Combine(Directory.GetCurrentDirectory(), "config", "sentinel"),
            Path.Combine(Directory.GetCurrentDirectory(), "..", "..", "..", "..", "..", "config", "sentinel")
        };

        foreach (var candidate in candidates)
        {
            if (Directory.Exists(candidate))
                return candidate;
        }

        return candidates[0];
    }

    public MergedSentinelConfig Load()
    {
        _logger.LogInformation("Loading Sentinel configuration from {Path}", _configBasePath);

        var merged = new MergedSentinelConfig();

        foreach (var fileName in LoadOrder)
        {
            var filePath = Path.Combine(_configBasePath, fileName);
            if (!File.Exists(filePath))
            {
                _logger.LogWarning("Config file not found: {FilePath}", filePath);
                continue;
            }

            _logger.LogDebug("Loading config file: {FileName}", fileName);
            var yaml = File.ReadAllText(filePath);

            switch (fileName)
            {
                case "sentinel.core.yaml":
                    merged.Core = LoadSentinelCore(yaml);
                    break;

                case "escalation_policy.yaml":
                    merged.EscalationPolicy = LoadEscalationPolicy(yaml);
                    break;

                case "documents.yaml":
                    merged.Documents = _yamlDeserializer.Deserialize<DocumentsConfig>(yaml) ?? new();
                    break;

                case "templates.yaml":
                    merged.Templates = _yamlDeserializer.Deserialize<TemplatesConfig>(yaml) ?? new();
                    break;

                case "sla_overrides.yaml":
                    merged.SlaOverrides = LoadSlaOverrides(yaml);
                    break;
            }
        }

        var krptPath = ResolveKrptTriggersPath();
        if (File.Exists(krptPath))
        {
            _logger.LogDebug("Loading KRPT triggers from: {Path}", krptPath);
            var krptYaml = File.ReadAllText(krptPath);
            merged.KrptTriggers = LoadKrptTriggers(krptYaml);
        }
        else
        {
            _logger.LogWarning(
                "KRPT trigger file not found: {FilePath} (derived from SENTINEL_CONFIG_PATH={ConfigBasePath})",
                krptPath,
                _configBasePath);
        }

        Validate(merged);

        _logger.LogInformation("Sentinel configuration loaded successfully with {TierCount} tiers and {TriggerCount} triggers",
            merged.EscalationPolicy.Sentinel.Tiers.Count,
            merged.KrptTriggers.Krpt.Triggers.Count);

        return merged;
    }

    private SentinelCoreConfig LoadSentinelCore(string yaml)
    {
        // Try nested format first (sentinel: wrapper key)
        var coreWrapper = _yamlDeserializer.Deserialize<SentinelCoreWrapper>(yaml);
        if (coreWrapper?.Sentinel != null)
        {
            return MapNestedSentinelCore(coreWrapper.Sentinel);
        }

        // Flat format: properties at root level
        _logger.LogDebug("sentinel.core.yaml uses flat format, applying compatibility mapping");
        var flat = _yamlDeserializer.Deserialize<FlatSentinelCoreConfig>(yaml);
        return MapFlatSentinelCore(flat);
    }

    private EscalationPolicyConfig LoadEscalationPolicy(string yaml)
    {
        // Try nested format first
        var nested = _yamlDeserializer.Deserialize<EscalationPolicyConfig>(yaml);
        if (nested?.Sentinel?.Tiers?.Count > 0)
        {
            return nested;
        }

        // Flat format: tiers at root level
        _logger.LogDebug("escalation_policy.yaml uses flat format, applying compatibility mapping");
        var flat = _yamlDeserializer.Deserialize<FlatEscalationPolicyConfig>(yaml);
        return MapFlatEscalationPolicy(flat);
    }

    private SlaOverridesConfig LoadSlaOverrides(string yaml)
    {
        // Try nested format first
        var nested = _yamlDeserializer.Deserialize<SlaOverridesConfig>(yaml);
        if (nested?.Sentinel?.SlaOverrides?.Banks?.Count > 0)
        {
            return nested;
        }

        // Flat format: default and banks at root level
        _logger.LogDebug("sla_overrides.yaml uses flat format, applying compatibility mapping");
        var flat = _yamlDeserializer.Deserialize<FlatSlaOverridesConfig>(yaml);
        return MapFlatSlaOverrides(flat);
    }

    private KrptTriggersConfig LoadKrptTriggers(string yaml)
    {
        // Try nested format first
        var nested = _yamlDeserializer.Deserialize<KrptTriggersConfig>(yaml);
        if (nested?.Krpt?.Triggers?.Count > 0)
        {
            return nested;
        }

        // Flat format: triggers at root level
        _logger.LogDebug("triggers.yaml uses flat format, applying compatibility mapping");
        var flat = _yamlDeserializer.Deserialize<FlatKrptTriggersConfig>(yaml);
        return MapFlatKrptTriggers(flat);
    }

    private SentinelCoreConfig MapNestedSentinelCore(SentinelCoreYaml yaml)
    {
        return new SentinelCoreConfig
        {
            Version = yaml.Version,
            Mode = yaml.Mode,
            Environment = yaml.Environment,
            Authority = new AuthorityConfig
            {
                HumanGate = new HumanGateConfig
                {
                    Mode = yaml.Authority?.HumanGate?.Mode ?? "SINGLE_STEP",
                    RequiredActor = yaml.Authority?.HumanGate?.RequiredActor ?? "bryan@korenet.cloud",
                    AllowedActors = yaml.Authority?.HumanGate?.AllowedActors ?? new List<string> { "bryan@korenet.cloud" },
                    AllowDelegation = yaml.Authority?.HumanGate?.AllowDelegation ?? false,
                    EnforceStrictIdentity = yaml.Authority?.HumanGate?.EnforceStrictIdentity ?? true
                }
            },
            Invariants = new InvariantsConfig
            {
                NoSilentFailures = yaml.Invariants?.NoSilentFailures ?? true,
                MonotonicEscalation = yaml.Invariants?.MonotonicEscalation ?? true,
                Tier5IsPrepOnly = yaml.Invariants?.Tier5IsPrepOnly ?? true,
                EvidenceRequiredForEscalation = yaml.Invariants?.EvidenceRequiredForEscalation ?? true,
                ImmutableAudit = yaml.Invariants?.ImmutableAudit ?? true
            },
            Integration = new IntegrationConfig
            {
                LickValidationEndpoint = yaml.Integration?.LickValidationEndpoint ?? "https://lick.korenet.cloud",
                Storage = new StorageConfig
                {
                    BlobContainer = yaml.Integration?.Storage?.BlobContainer ?? "sentinel",
                    LetterheadsPath = yaml.Integration?.Storage?.LetterheadsPath ?? "letterheads/",
                    SignaturesPath = yaml.Integration?.Storage?.SignaturesPath ?? "signatures/",
                    EscalationsPath = yaml.Integration?.Storage?.EscalationsPath ?? "escalations/",
                    HashesPath = yaml.Integration?.Storage?.HashesPath ?? "hashes/",
                    ExportsPath = yaml.Integration?.Storage?.ExportsPath ?? "exports/"
                },
                Bus = new BusConfig
                {
                    Namespace = yaml.Integration?.Bus?.Namespace ?? "korenet",
                    Topics = new BusTopicsConfig
                    {
                        Commands = yaml.Integration?.Bus?.Topics?.Commands ?? "sentinel.case.actions",
                        Events = yaml.Integration?.Bus?.Topics?.Events ?? "sentinel.case.events",
                        Notifications = yaml.Integration?.Bus?.Topics?.Notifications ?? "sentinel.notifications",
                        Deadletter = yaml.Integration?.Bus?.Topics?.Deadletter ?? "sentinel.deadletter.review"
                    }
                }
            }
        };
    }

    // ========== Flat format mapping methods ==========

    private SentinelCoreConfig MapFlatSentinelCore(FlatSentinelCoreConfig? flat)
    {
        if (flat == null) return new SentinelCoreConfig();

        return new SentinelCoreConfig
        {
            Version = int.TryParse(flat.Version, out var v) ? v : 1,
            Mode = "LIVE",
            Environment = "prod",
            Authority = new AuthorityConfig
            {
                HumanGate = new HumanGateConfig
                {
                    Mode = flat.Authority?.HumanGate?.Mode ?? "SINGLE_STEP",
                    RequiredActor = flat.Authority?.HumanGate?.RequiredActor ?? "bryan@korenet.cloud",
                    AllowedActors = flat.Authority?.HumanGate?.AllowedActors ?? new List<string> { "bryan@korenet.cloud" },
                    AllowDelegation = flat.Authority?.HumanGate?.DelegationAllowed ?? false,
                    EnforceStrictIdentity = true
                }
            },
            Invariants = new InvariantsConfig
            {
                NoSilentFailures = true,
                MonotonicEscalation = flat.Invariants?.MonotonicEscalation ?? true,
                Tier5IsPrepOnly = flat.Invariants?.Tier5PrepOnly ?? true,
                EvidenceRequiredForEscalation = flat.Invariants?.EvidenceRequiredForEscalation ?? true,
                ImmutableAudit = true
            },
            Integration = new IntegrationConfig
            {
                LickValidationEndpoint = "https://lick.korenet.cloud",
                Storage = new StorageConfig
                {
                    BlobContainer = flat.Integration?.Storage?.ArtifactContainer ?? "sentinel",
                    LetterheadsPath = "letterheads/",
                    SignaturesPath = "signatures/",
                    EscalationsPath = "escalations/",
                    HashesPath = "hashes/",
                    ExportsPath = "exports/"
                },
                Bus = new BusConfig
                {
                    Namespace = "korenet",
                    Topics = new BusTopicsConfig
                    {
                        Commands = flat.Integration?.ServiceBus?.Topic ?? "sentinel.case.actions",
                        Events = "sentinel.case.events",
                        Notifications = "sentinel.notifications",
                        Deadletter = "sentinel.deadletter.review"
                    }
                }
            }
        };
    }

    private EscalationPolicyConfig MapFlatEscalationPolicy(FlatEscalationPolicyConfig? flat)
    {
        if (flat == null) return new EscalationPolicyConfig();

        var tiers = flat.Tiers.Select(ft => new TierConfig
        {
            Tier = ft.Tier,
            State = ft.State,
            Auto = ft.AutoEscalation?.Enabled ?? true,
            PrepOnly = ft.HumanGateRequired && ft.Tier == 5,
            On = new List<string>(),
            Actions = ft.DocumentMandatory && !string.IsNullOrEmpty(ft.DocumentType)
                ? new List<string> { $"GENERATE_DOC:{ft.DocumentType}" }
                : new List<string>(),
            NextOnSlaBreach = ft.AutoEscalation?.Trigger == "SLA_BREACH" ? ft.Tier + 1 : null,
            NextOnNoResponse = ft.AutoEscalation?.Trigger == "NO_RESPONSE" ? ft.Tier + 1 : null,
            NextOnSilence = ft.AutoEscalation?.Trigger is "SILENCE" or "SILENCE_OR_NON_RESPONSE" ? ft.Tier + 1 : null,
            NextOnDenialOrSilence = ft.AutoEscalation?.Trigger == "PROLONGED_NON_RESPONSE" ? ft.Tier + 1 : null,
            HumanGate = ft.HumanGateRequired ? new TierHumanGateConfig
            {
                RequiredForState = "READY_FOR_SUBMISSION",
                Action = "AUTHORIZE_REGULATORY_SUBMISSION",
                Actor = "bryan@korenet.cloud"
            } : null
        }).ToList();

        return new EscalationPolicyConfig
        {
            Sentinel = new SentinelTiersConfig
            {
                Tiers = tiers
            }
        };
    }

    private SlaOverridesConfig MapFlatSlaOverrides(FlatSlaOverridesConfig? flat)
    {
        if (flat == null) return new SlaOverridesConfig();

        var banks = new Dictionary<string, BankSlaConfig>();
        foreach (var bank in flat.Banks)
        {
            var name = bank.BankName ?? bank.SwiftBic ?? bank.SwiftBicPrefix ?? "Unknown";
            banks[name] = new BankSlaConfig
            {
                Match = new BankMatchConfig
                {
                    SwiftBic = bank.SwiftBic != null ? new List<string> { bank.SwiftBic } : null,
                    SwiftBicPrefix = bank.SwiftBicPrefix != null ? new List<string> { bank.SwiftBicPrefix } : null
                },
                Sla = new BankSlaTimersConfig
                {
                    Tier0Hours = bank.Tier0Hours,
                    Tier1Hours = bank.Tier1Hours,
                    Tier2Hours = bank.Tier2Hours,
                    Tier3Hours = bank.Tier3Hours,
                    Tier4Hours = bank.Tier4Hours
                }
            };
        }

        return new SlaOverridesConfig
        {
            Sentinel = new SentinelSlaConfig
            {
                SlaOverrides = new SlaOverridesDefinition
                {
                    Default = new DefaultSlaConfig
                    {
                        Tier0Hours = flat.Default.Tier0Hours,
                        Tier1Hours = flat.Default.Tier1Hours,
                        Tier2Hours = flat.Default.Tier2Hours,
                        Tier3Hours = flat.Default.Tier3Hours,
                        Tier4Hours = flat.Default.Tier4Hours
                    },
                    Banks = banks
                }
            }
        };
    }

    private KrptTriggersConfig MapFlatKrptTriggers(FlatKrptTriggersConfig? flat)
    {
        if (flat == null) return new KrptTriggersConfig();

        var triggers = flat.Triggers.Select((ft, i) => new KrptTriggerConfig
        {
            Name = $"trigger_{i + 1}_{ft.Event.ToLowerInvariant().Replace(".", "_")}",
            When = new KrptWhenConfig
            {
                Event = ft.Event,
                Source = "sentinel",
                Conditions = ParseConstraints(ft.Constraints)
            },
            Then = new KrptThenConfig
            {
                Workflow = "sentinel-escalation",
                Input = new KrptInputConfig
                {
                    Action = ft.Action,
                    Tier = ft.TargetTier,
                    RequiresHumanGate = ft.Action == "MARK_READY_FOR_SUBMISSION" ? true : null
                }
            }
        }).ToList();

        return new KrptTriggersConfig
        {
            Krpt = new KrptConfig
            {
                Version = int.TryParse(flat.Version, out var v) ? v : 1,
                Triggers = triggers
            }
        };
    }

    private static List<KrptConditionConfig> ParseConstraints(List<string> constraints)
    {
        var conditions = new List<KrptConditionConfig>();
        foreach (var constraint in constraints)
        {
            if (constraint.Contains("||"))
            {
                var orParts = constraint.Split("||").Select(p => p.Trim()).ToList();
                var anyConditions = orParts
                    .Select(ParseSingleConstraint)
                    .Where(c => c != null)
                    .ToList();
                conditions.Add(new KrptConditionConfig { Any = anyConditions! });
            }
            else
            {
                var condition = ParseSingleConstraint(constraint);
                if (condition != null)
                    conditions.Add(condition);
            }
        }
        return conditions;
    }

    private static KrptConditionConfig? ParseSingleConstraint(string constraint)
    {
        var trimmed = constraint.Trim();

        if (trimmed.EndsWith(" exists"))
        {
            var field = trimmed[..^" exists".Length].Trim();
            return new KrptConditionConfig { Field = field, Op = "exists" };
        }

        var operators = new[] { "==", "!=", ">=", "<=", ">", "<" };
        foreach (var op in operators)
        {
            var idx = trimmed.IndexOf(op, StringComparison.Ordinal);
            if (idx > 0)
            {
                return new KrptConditionConfig
                {
                    Field = trimmed[..idx].Trim(),
                    Op = op,
                    Value = trimmed[(idx + op.Length)..].Trim()
                };
            }
        }

        return null;
    }

    /// <summary>
    /// The KRPT registry is mounted as a sibling of the sentinel config directory, so the
    /// deployment's krpt volumeMount must equal dirname(SENTINEL_CONFIG_PATH)/krpt.
    /// </summary>
    private string ResolveKrptTriggersPath() =>
        Path.Combine(Path.GetDirectoryName(_configBasePath) ?? _configBasePath, "krpt", "triggers.yaml");

    public void Validate(MergedSentinelConfig config)
    {
        var errors = new List<string>();

        if (config.Core.Version < 1)
            errors.Add("Core config version must be >= 1");

        if (string.IsNullOrEmpty(config.Core.Mode) || (config.Core.Mode != "LIVE" && config.Core.Mode != "DRY_RUN"))
            errors.Add("Core config mode must be LIVE or DRY_RUN");

        if (string.IsNullOrEmpty(config.Core.Authority.HumanGate.RequiredActor))
            errors.Add("Human gate required_actor must be specified");

        if (!IsValidEmail(config.Core.Authority.HumanGate.RequiredActor))
            errors.Add($"Human gate required_actor must be a valid email: {config.Core.Authority.HumanGate.RequiredActor}");

        var tiers = config.EscalationPolicy.Sentinel.Tiers;
        var tierNumbers = tiers.Select(t => t.Tier).ToHashSet();

        foreach (var tier in tiers)
        {
            if (tier.Tier < 0 || tier.Tier > 5)
                errors.Add($"Tier {tier.Tier} is out of range (0-5)");

            if (string.IsNullOrEmpty(tier.State))
                errors.Add($"Tier {tier.Tier} must have a state");

            if (tier.Tier == 5)
            {
                if (!tier.PrepOnly)
                    errors.Add("Tier 5 must have prep_only: true");

                if (tier.HumanGate == null)
                    errors.Add("Tier 5 must have a human_gate configuration");
                else if (string.IsNullOrEmpty(tier.HumanGate.Actor) || !IsValidEmail(tier.HumanGate.Actor))
                    errors.Add("Tier 5 human_gate actor must be a valid email");
            }
        }

        var sla = config.SlaOverrides.Sentinel.SlaOverrides.Default;
        if (sla.Tier0Hours <= 0) errors.Add("Default SLA tier_0_hours must be positive");
        if (sla.Tier1Hours <= 0) errors.Add("Default SLA tier_1_hours must be positive");
        if (sla.Tier2Hours <= 0) errors.Add("Default SLA tier_2_hours must be positive");
        if (sla.Tier3Hours <= 0) errors.Add("Default SLA tier_3_hours must be positive");
        if (sla.Tier4Hours <= 0) errors.Add("Default SLA tier_4_hours must be positive");

        // An empty registry means nothing is armed. In LIVE mode refuse to start rather than report healthy.
        if (config.Core.Mode == "LIVE")
        {
            if (tiers.Count == 0)
                errors.Add("LIVE mode requires at least one escalation tier; none were loaded");

            if (config.KrptTriggers.Krpt.Triggers.Count == 0)
            {
                var krptPath = ResolveKrptTriggersPath();
                errors.Add(
                    $"LIVE mode requires at least one KRPT trigger; none were loaded from {krptPath} " +
                    $"(SENTINEL_CONFIG_PATH={_configBasePath}, file present: {File.Exists(krptPath)})");
            }
        }

        if (errors.Count > 0)
        {
            var message = $"Sentinel configuration validation failed:\n{string.Join("\n", errors.Select(e => $"  - {e}"))}";
            _logger.LogError(message);
            throw new ConfigValidationException(message, errors);
        }

        _logger.LogInformation("Sentinel configuration validation passed");
    }

    private static bool IsValidEmail(string email)
    {
        if (string.IsNullOrWhiteSpace(email))
            return false;

        try
        {
            var addr = new System.Net.Mail.MailAddress(email);
            return addr.Address == email;
        }
        catch
        {
            return false;
        }
    }
}

public sealed class ConfigValidationException : Exception
{
    public IReadOnlyList<string> Errors { get; }

    public ConfigValidationException(string message, IEnumerable<string> errors) : base(message)
    {
        Errors = errors.ToList().AsReadOnly();
    }
}

internal sealed class SentinelCoreWrapper
{
    public SentinelCoreYaml? Sentinel { get; set; }
}

internal sealed class SentinelCoreYaml
{
    public int Version { get; set; } = 1;
    public string Mode { get; set; } = "LIVE";
    public string Environment { get; set; } = "prod";
    public AuthorityYaml? Authority { get; set; }
    public InvariantsYaml? Invariants { get; set; }
    public IntegrationYaml? Integration { get; set; }
}

internal sealed class AuthorityYaml
{
    public HumanGateYaml? HumanGate { get; set; }
}

internal sealed class HumanGateYaml
{
    public string Mode { get; set; } = "SINGLE_STEP";
    public string RequiredActor { get; set; } = "bryan@korenet.cloud";
    public List<string> AllowedActors { get; set; } = new();
    public bool AllowDelegation { get; set; } = false;
    public bool EnforceStrictIdentity { get; set; } = true;
}

internal sealed class InvariantsYaml
{
    public bool NoSilentFailures { get; set; } = true;
    public bool MonotonicEscalation { get; set; } = true;
    public bool Tier5IsPrepOnly { get; set; } = true;
    public bool EvidenceRequiredForEscalation { get; set; } = true;
    public bool ImmutableAudit { get; set; } = true;
}

internal sealed class IntegrationYaml
{
    public string LickValidationEndpoint { get; set; } = "https://lick.korenet.cloud";
    public StorageYaml? Storage { get; set; }
    public BusYaml? Bus { get; set; }
}

internal sealed class StorageYaml
{
    public string BlobContainer { get; set; } = "sentinel";
    public string LetterheadsPath { get; set; } = "letterheads/";
    public string SignaturesPath { get; set; } = "signatures/";
    public string EscalationsPath { get; set; } = "escalations/";
    public string HashesPath { get; set; } = "hashes/";
    public string ExportsPath { get; set; } = "exports/";
}

internal sealed class BusYaml
{
    public string Namespace { get; set; } = "korenet";
    public BusTopicsYaml? Topics { get; set; }
}

internal sealed class BusTopicsYaml
{
    public string Commands { get; set; } = "sentinel.case.actions";
    public string Events { get; set; } = "sentinel.case.events";
    public string Notifications { get; set; } = "sentinel.notifications";
    public string Deadletter { get; set; } = "sentinel.deadletter.review";
}

// ========== Flat format YAML models ==========

internal sealed class FlatSentinelCoreConfig
{
    public string Version { get; set; } = string.Empty;
    public string Module { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public FlatAuthorityConfig? Authority { get; set; }
    public FlatInvariantsConfig? Invariants { get; set; }
    public FlatIntegrationConfig? Integration { get; set; }
    public FlatAuditConfig? Audit { get; set; }
}

internal sealed class FlatAuthorityConfig
{
    public FlatHumanGateConfig? HumanGate { get; set; }
}

internal sealed class FlatHumanGateConfig
{
    public string Mode { get; set; } = "SINGLE_STEP";
    public string RequiredActor { get; set; } = "bryan@korenet.cloud";
    public List<string> AllowedActors { get; set; } = new();
    public bool DelegationAllowed { get; set; } = false;
}

internal sealed class FlatInvariantsConfig
{
    public bool MonotonicEscalation { get; set; } = true;
    public bool Tier5PrepOnly { get; set; } = true;
    public bool EvidenceRequiredForEscalation { get; set; } = true;
    public bool Sha256HashRequired { get; set; } = true;
}

internal sealed class FlatIntegrationConfig
{
    public FlatServiceBusConfig? ServiceBus { get; set; }
    public FlatStorageConfig? Storage { get; set; }
}

internal sealed class FlatServiceBusConfig
{
    public string Topic { get; set; } = string.Empty;
}

internal sealed class FlatStorageConfig
{
    public string ArtifactContainer { get; set; } = string.Empty;
    public int SignedUrlExpiryMinutes { get; set; } = 15;
}

internal sealed class FlatAuditConfig
{
    public bool LogConfigHashAtStartup { get; set; } = true;
    public bool EmitSev1OnConfigChange { get; set; } = true;
}

internal sealed class FlatEscalationPolicyConfig
{
    public string Version { get; set; } = string.Empty;
    public List<FlatTierConfig> Tiers { get; set; } = new();
    public List<string> TerminalStates { get; set; } = new();
}

internal sealed class FlatTierConfig
{
    public int Tier { get; set; }
    public string Name { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public FlatAutoEscalationConfig? AutoEscalation { get; set; }
    public List<string> RequiredEvidence { get; set; } = new();
    public string? DocumentType { get; set; }
    public bool DocumentMandatory { get; set; }
    public bool HumanGateRequired { get; set; }
}

internal sealed class FlatAutoEscalationConfig
{
    public bool Enabled { get; set; }
    public string Trigger { get; set; } = string.Empty;
}

internal sealed class FlatSlaOverridesConfig
{
    public string Version { get; set; } = string.Empty;
    public FlatDefaultSlaConfig Default { get; set; } = new();
    public List<FlatBankSlaConfig> Banks { get; set; } = new();
}

internal sealed class FlatDefaultSlaConfig
{
    public int Tier0Hours { get; set; } = 24;
    public int Tier1Hours { get; set; } = 48;
    public int Tier2Hours { get; set; } = 72;
    public int Tier3Hours { get; set; } = 120;
    public int Tier4Hours { get; set; } = 168;
}

internal sealed class FlatBankSlaConfig
{
    public string? SwiftBic { get; set; }
    public string? SwiftBicPrefix { get; set; }
    public string? BankName { get; set; }
    public int Tier0Hours { get; set; } = 24;
    public int Tier1Hours { get; set; } = 48;
    public int Tier2Hours { get; set; } = 72;
    public int Tier3Hours { get; set; } = 120;
    public int Tier4Hours { get; set; } = 168;
}

internal sealed class FlatKrptTriggersConfig
{
    public string Version { get; set; } = string.Empty;
    public List<FlatKrptTriggerConfig> Triggers { get; set; } = new();
}

internal sealed class FlatKrptTriggerConfig
{
    public string Event { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public int? TargetTier { get; set; }
    public string Description { get; set; } = string.Empty;
    public List<string> Constraints { get; set; } = new();
}
