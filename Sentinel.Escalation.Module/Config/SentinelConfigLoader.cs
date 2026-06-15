using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace Sentinel.Escalation.Module.Config;

/// <summary>
/// Config bundle loader for Sentinel Escalation Workflow.
/// Loads configs in EXACT order with fail-fast validation.
/// </summary>
public sealed class SentinelConfigLoader
{
    private const string BRYAN_EMAIL = "bryan@korenet.cloud";
    
    private readonly ILogger<SentinelConfigLoader> _logger;
    private readonly string _configBasePath;
    
    private static readonly string[] RequiredConfigFiles = new[]
    {
        "sentinel/sentinel.core.yaml",
        "sentinel/sla_overrides.yaml",
        "sentinel/escalation_policy.yaml",
        "sentinel/documents.yaml",
        "sentinel/templates.yaml",
        "sentinel/dashboard.schema.json",
        "krpt/triggers.yaml"
    };

    public SentinelConfigLoader(ILogger<SentinelConfigLoader> logger, string configBasePath)
    {
        _logger = logger;
        _configBasePath = configBasePath;
    }

    /// <summary>
    /// Load and validate all config files. Fails fast if any validation fails.
    /// </summary>
    public SentinelConfigBundle LoadAndValidate()
    {
        _logger.LogInformation("Loading Sentinel config bundle from {BasePath}", _configBasePath);
        
        // Verify all required files exist
        foreach (var file in RequiredConfigFiles)
        {
            var fullPath = Path.Combine(_configBasePath, file);
            if (!File.Exists(fullPath))
            {
                throw new SentinelConfigException($"Required config file missing: {file}");
            }
        }

        var yamlDeserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        var bundle = new SentinelConfigBundle
        {
            LoadedAtUtc = DateTimeOffset.UtcNow
        };

        // Load in EXACT order
        bundle.Core = LoadYamlConfig<SentinelCoreConfig>(yamlDeserializer, "sentinel/sentinel.core.yaml");
        bundle.SlaOverrides = LoadYamlConfig<SlaOverridesConfig>(yamlDeserializer, "sentinel/sla_overrides.yaml");
        bundle.EscalationPolicy = LoadYamlConfig<EscalationPolicyConfig>(yamlDeserializer, "sentinel/escalation_policy.yaml");
        bundle.Documents = LoadYamlConfig<DocumentsConfig>(yamlDeserializer, "sentinel/documents.yaml");
        bundle.Templates = LoadYamlConfig<TemplatesConfig>(yamlDeserializer, "sentinel/templates.yaml");
        bundle.DashboardSchema = LoadJsonConfig<DashboardSchemaConfig>("sentinel/dashboard.schema.json");
        bundle.KrptTriggers = LoadYamlConfig<KrptTriggersConfig>(yamlDeserializer, "krpt/triggers.yaml");

        // Validate the bundle
        ValidateBundle(bundle);

        // Compute config bundle hash
        bundle.ConfigBundleHash = ComputeConfigBundleHash();

        _logger.LogInformation("Sentinel config bundle loaded successfully. Hash: {Hash}", bundle.ConfigBundleHash);

        return bundle;
    }

    private T LoadYamlConfig<T>(IDeserializer deserializer, string relativePath) where T : new()
    {
        var fullPath = Path.Combine(_configBasePath, relativePath);
        _logger.LogDebug("Loading YAML config: {Path}", fullPath);
        
        try
        {
            var content = File.ReadAllText(fullPath);
            var config = deserializer.Deserialize<T>(content);
            return config ?? new T();
        }
        catch (Exception ex)
        {
            throw new SentinelConfigException($"Failed to load YAML config {relativePath}: {ex.Message}", ex);
        }
    }

    private T LoadJsonConfig<T>(string relativePath) where T : new()
    {
        var fullPath = Path.Combine(_configBasePath, relativePath);
        _logger.LogDebug("Loading JSON config: {Path}", fullPath);
        
        try
        {
            var content = File.ReadAllText(fullPath);
            var options = new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true,
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            };
            var config = JsonSerializer.Deserialize<T>(content, options);
            return config ?? new T();
        }
        catch (Exception ex)
        {
            throw new SentinelConfigException($"Failed to load JSON config {relativePath}: {ex.Message}", ex);
        }
    }

    private void ValidateBundle(SentinelConfigBundle bundle)
    {
        var errors = new List<string>();

        // Validate SLA hours > 0
        ValidateSlaHours(bundle.SlaOverrides, errors);

        // Validate Bryan email appears as required_actor and in allowed_actors
        ValidateBryanEmail(bundle.Core, errors);

        // Validate tier transitions are monotonic
        ValidateMonotonicTiers(bundle.EscalationPolicy, errors);

        // Validate required templates exist for required doc types
        ValidateTemplates(bundle.EscalationPolicy, bundle.Templates, errors);

        // Validate dashboard schema version is pinned
        ValidateDashboardSchema(bundle.DashboardSchema, errors);

        // Validate human_gate cannot be loosened
        ValidateHumanGate(bundle.Core, errors);

        // Validate Tier 5 cannot be set to auto-submit
        ValidateTier5NoAutoSubmit(bundle.EscalationPolicy, errors);

        if (errors.Count > 0)
        {
            var message = $"Config validation failed with {errors.Count} error(s):\n" + 
                          string.Join("\n", errors.Select((e, i) => $"  {i + 1}. {e}"));
            throw new SentinelConfigException(message);
        }
    }

    private void ValidateSlaHours(SlaOverridesConfig config, List<string> errors)
    {
        // Validate default SLA hours
        if (config.Default.Tier0Hours <= 0)
            errors.Add("Default SLA tier0_hours must be > 0");
        if (config.Default.Tier1Hours <= 0)
            errors.Add("Default SLA tier1_hours must be > 0");
        if (config.Default.Tier2Hours <= 0)
            errors.Add("Default SLA tier2_hours must be > 0");
        if (config.Default.Tier3Hours <= 0)
            errors.Add("Default SLA tier3_hours must be > 0");
        if (config.Default.Tier4Hours <= 0)
            errors.Add("Default SLA tier4_hours must be > 0");

        // Validate bank-specific SLA hours
        foreach (var bank in config.Banks)
        {
            var bankId = bank.SwiftBic ?? bank.SwiftBicPrefix ?? bank.BankName ?? "unknown";
            if (bank.Tier0Hours <= 0)
                errors.Add($"Bank {bankId} SLA tier0_hours must be > 0");
            if (bank.Tier1Hours <= 0)
                errors.Add($"Bank {bankId} SLA tier1_hours must be > 0");
            if (bank.Tier2Hours <= 0)
                errors.Add($"Bank {bankId} SLA tier2_hours must be > 0");
            if (bank.Tier3Hours <= 0)
                errors.Add($"Bank {bankId} SLA tier3_hours must be > 0");
            if (bank.Tier4Hours <= 0)
                errors.Add($"Bank {bankId} SLA tier4_hours must be > 0");
        }
    }

    private void ValidateBryanEmail(SentinelCoreConfig config, List<string> errors)
    {
        if (config.Authority.HumanGate.RequiredActor != BRYAN_EMAIL)
        {
            errors.Add($"authority.human_gate.required_actor must be {BRYAN_EMAIL}");
        }

        if (!config.Authority.HumanGate.AllowedActors.Contains(BRYAN_EMAIL))
        {
            errors.Add($"authority.human_gate.allowed_actors must contain {BRYAN_EMAIL}");
        }
    }

    private void ValidateMonotonicTiers(EscalationPolicyConfig config, List<string> errors)
    {
        var tiers = config.Tiers.OrderBy(t => t.Tier).ToList();
        
        for (int i = 0; i < tiers.Count - 1; i++)
        {
            if (tiers[i + 1].Tier != tiers[i].Tier + 1)
            {
                errors.Add($"Tier transitions must be monotonic: gap between tier {tiers[i].Tier} and {tiers[i + 1].Tier}");
            }
        }
    }

    private void ValidateTemplates(EscalationPolicyConfig policy, TemplatesConfig templates, List<string> errors)
    {
        foreach (var tier in policy.Tiers)
        {
            if (tier.DocumentMandatory && !string.IsNullOrEmpty(tier.DocumentType))
            {
                if (!templates.Templates.ContainsKey(tier.DocumentType))
                {
                    errors.Add($"Required template '{tier.DocumentType}' for tier {tier.Tier} not found in templates config");
                }
            }
        }
    }

    private void ValidateDashboardSchema(DashboardSchemaConfig config, List<string> errors)
    {
        if (string.IsNullOrEmpty(config.Version))
        {
            errors.Add("Dashboard schema version must be pinned");
        }

        // Validate required views exist
        var requiredViews = new[] { "OpsCockpit", "BoardView", "RegulatorView" };
        foreach (var view in requiredViews)
        {
            if (!config.Views.ContainsKey(view))
            {
                errors.Add($"Required dashboard view '{view}' not found in schema");
            }
        }

        // Validate RegulatorView is export-only
        if (config.Views.TryGetValue("RegulatorView", out var regulatorView))
        {
            if (!regulatorView.ExportOnly)
            {
                errors.Add("RegulatorView must be export-only");
            }
        }
    }

    private void ValidateHumanGate(SentinelCoreConfig config, List<string> errors)
    {
        // Human gate mode must be SINGLE_STEP
        if (config.Authority.HumanGate.Mode != "SINGLE_STEP")
        {
            errors.Add("authority.human_gate.mode must be SINGLE_STEP (cannot be loosened)");
        }

        // Delegation must not be allowed
        if (config.Authority.HumanGate.DelegationAllowed)
        {
            errors.Add("authority.human_gate.delegation_allowed must be false (cannot be loosened)");
        }
    }

    private void ValidateTier5NoAutoSubmit(EscalationPolicyConfig config, List<string> errors)
    {
        var tier5 = config.Tiers.FirstOrDefault(t => t.Tier == 5);
        if (tier5 != null)
        {
            if (tier5.AutoEscalation?.Enabled == true)
            {
                errors.Add("Tier 5 cannot have auto-escalation enabled (cannot auto-submit)");
            }

            if (!tier5.HumanGateRequired)
            {
                errors.Add("Tier 5 must require human gate (Bryan-only)");
            }
        }
    }

    private string ComputeConfigBundleHash()
    {
        var sb = new StringBuilder();
        
        foreach (var file in RequiredConfigFiles)
        {
            var fullPath = Path.Combine(_configBasePath, file);
            var content = File.ReadAllText(fullPath);
            // Normalize: trim whitespace and use consistent line endings
            var normalized = content.Trim().Replace("\r\n", "\n");
            sb.Append(normalized);
        }

        var bytes = Encoding.UTF8.GetBytes(sb.ToString());
        var hash = SHA256.HashData(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}

/// <summary>
/// Exception thrown when Sentinel config validation fails.
/// </summary>
public sealed class SentinelConfigException : Exception
{
    public SentinelConfigException(string message) : base(message) { }
    public SentinelConfigException(string message, Exception innerException) : base(message, innerException) { }
}
