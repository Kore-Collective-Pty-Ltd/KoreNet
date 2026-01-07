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
            "/app/config/sentinel",
            "/config/sentinel",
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
                    var coreWrapper = _yamlDeserializer.Deserialize<SentinelCoreWrapper>(yaml);
                    if (coreWrapper?.Sentinel != null)
                        merged.Core = MapSentinelCore(coreWrapper.Sentinel);
                    break;

                case "escalation_policy.yaml":
                    merged.EscalationPolicy = _yamlDeserializer.Deserialize<EscalationPolicyConfig>(yaml) ?? new();
                    break;

                case "documents.yaml":
                    merged.Documents = _yamlDeserializer.Deserialize<DocumentsConfig>(yaml) ?? new();
                    break;

                case "templates.yaml":
                    merged.Templates = _yamlDeserializer.Deserialize<TemplatesConfig>(yaml) ?? new();
                    break;

                case "sla_overrides.yaml":
                    merged.SlaOverrides = _yamlDeserializer.Deserialize<SlaOverridesConfig>(yaml) ?? new();
                    break;
            }
        }

        var krptPath = Path.Combine(Path.GetDirectoryName(_configBasePath) ?? _configBasePath, "krpt", "triggers.yaml");
        if (File.Exists(krptPath))
        {
            _logger.LogDebug("Loading KRPT triggers from: {Path}", krptPath);
            var krptYaml = File.ReadAllText(krptPath);
            merged.KrptTriggers = _yamlDeserializer.Deserialize<KrptTriggersConfig>(krptYaml) ?? new();
        }

        Validate(merged);

        _logger.LogInformation("Sentinel configuration loaded successfully with {TierCount} tiers and {TriggerCount} triggers",
            merged.EscalationPolicy.Sentinel.Tiers.Count,
            merged.KrptTriggers.Krpt.Triggers.Count);

        return merged;
    }

    private SentinelCoreConfig MapSentinelCore(SentinelCoreYaml yaml)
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
