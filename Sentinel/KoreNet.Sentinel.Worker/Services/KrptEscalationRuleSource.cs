using KoreNet.Common.Krpt;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Loads config/krpt/triggers.yaml and exposes it as an evaluator.
///
/// Two deliberate postures. A config that cannot be read yields zero rules rather than a
/// permissive default, so a missing mount can never read as "everything is allowed". And
/// enforcement is off unless switched on, because this decides whether a live escalation
/// proceeds - it ships observing what it would have blocked, and is turned on once those
/// logs show it agrees with what the service already does.
/// </summary>
public sealed class KrptEscalationRuleSource
{
    private sealed class TriggerFile
    {
        public List<Rule> Triggers { get; set; } = [];
    }

    private sealed class Rule
    {
        public string Event { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public int? TargetTier { get; set; }
        public string Description { get; set; } = string.Empty;
        public List<string> Constraints { get; set; } = [];
    }

    private readonly ILogger<KrptEscalationRuleSource> _logger;

    public KrptEscalationRuleSource(IConfiguration configuration, ILogger<KrptEscalationRuleSource> logger)
    {
        _logger = logger;

        Enforce = configuration.GetValue("Krpt:EnforceTriggerRules", false);

        var path = configuration["Krpt:TriggersPath"] ?? "/config/krpt/triggers.yaml";

        Evaluator = new KrptTriggerEvaluator(Load(path));
        RuleCount = Evaluator.Rules.Count;

        if (RuleCount == 0)
        {
            _logger.LogError(
                "KRPT trigger rules unavailable from {Path}; no escalation will be rule-sanctioned. " +
                "Enforcement is {Mode}", path, Enforce ? "ON and will block every escalation" : "off");
        }
        else
        {
            _logger.LogInformation(
                "Loaded {Count} KRPT escalation rules from {Path}; enforcement {Mode}",
                RuleCount, path, Enforce ? "ON" : "off (observe only)");
        }
    }

    public KrptTriggerEvaluator Evaluator { get; }

    public int RuleCount { get; }

    public bool Enforce { get; }

    private IReadOnlyList<KrptEscalationRule> Load(string path)
    {
        try
        {
            if (!File.Exists(path))
            {
                return [];
            }

            var file = new DeserializerBuilder()
                .WithNamingConvention(UnderscoredNamingConvention.Instance)
                .IgnoreUnmatchedProperties()
                .Build()
                .Deserialize<TriggerFile>(File.ReadAllText(path));

            return file.Triggers
                .Select(t => new KrptEscalationRule
                {
                    Event = t.Event,
                    Action = t.Action,
                    TargetTier = t.TargetTier,
                    Description = t.Description,
                    Constraints = t.Constraints,
                })
                .ToArray();
        }
        catch (Exception ex)
        {
            // A malformed file is not a reason to escalate freely.
            _logger.LogError(ex, "Failed to parse KRPT trigger rules from {Path}", path);
            return [];
        }
    }
}
