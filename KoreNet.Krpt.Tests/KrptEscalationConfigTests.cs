using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// config/krpt/triggers.yaml drives Sentinel tier escalation up to a regulatory submission.
/// Nothing evaluates it today - the worker has no YAML deserializer and never calls GetTrigger -
/// so these pin the safety shape of the config before anything starts acting on it. Weakening
/// the file should fail here rather than the first time it is honoured.
/// </summary>
public class KrptEscalationConfigTests
{
    private sealed class TriggerFile
    {
        public string Version { get; set; } = string.Empty;
        public List<TriggerRule> Triggers { get; set; } = [];
    }

    private sealed class TriggerRule
    {
        public string Event { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public int? TargetTier { get; set; }
        public string Description { get; set; } = string.Empty;
        public List<string> Constraints { get; set; } = [];
    }

    private const string HumanAckEvent = "HUMAN_ACK";

    /// <summary>Actions that authorize something leaving KoreNet and reaching a regulator.</summary>
    private static readonly string[] ExternalSubmissionActions = ["MARK_READY_FOR_SUBMISSION"];

    private static string ConfigPath()
    {
        var dir = AppContext.BaseDirectory;

        while (dir is not null)
        {
            var candidate = Path.Combine(dir, "config", "krpt", "triggers.yaml");
            if (File.Exists(candidate))
            {
                return candidate;
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException("Could not locate config/krpt/triggers.yaml.");
    }

    private static TriggerFile Load(string? path = null)
    {
        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        return deserializer.Deserialize<TriggerFile>(File.ReadAllText(path ?? ConfigPath()));
    }

    [Fact]
    public void Config_loads_and_declares_triggers()
    {
        var config = Load();

        Assert.False(string.IsNullOrWhiteSpace(config.Version));
        Assert.NotEmpty(config.Triggers);
    }

    [Fact]
    public void Every_trigger_declares_an_event_an_action_and_a_description()
    {
        var incomplete = Load().Triggers
            .Where(t => string.IsNullOrWhiteSpace(t.Event)
                     || string.IsNullOrWhiteSpace(t.Action)
                     || string.IsNullOrWhiteSpace(t.Description))
            .ToArray();

        Assert.True(incomplete.Length == 0,
            $"{incomplete.Length} trigger(s) missing event, action or description.");
    }

    /// <summary>
    /// The one irreversible step in this file. Reaching a regulator must require a human, and a
    /// named one - "a human acknowledged" with no actor constraint is satisfied by any caller.
    /// </summary>
    [Fact]
    public void External_submission_requires_a_human_ack_from_a_named_actor()
    {
        var submissions = Load().Triggers
            .Where(t => ExternalSubmissionActions.Contains(t.Action, StringComparer.OrdinalIgnoreCase))
            .ToArray();

        Assert.NotEmpty(submissions);

        foreach (var rule in submissions)
        {
            Assert.True(
                string.Equals(rule.Event, HumanAckEvent, StringComparison.OrdinalIgnoreCase),
                $"'{rule.Action}' is triggered by '{rule.Event}' rather than {HumanAckEvent}.");

            Assert.True(
                rule.Constraints.Any(c => c.Contains("actor", StringComparison.OrdinalIgnoreCase)
                                       && c.Contains("==", StringComparison.Ordinal)),
                $"'{rule.Action}' has no actor equality constraint; any caller would satisfy it.");
        }
    }

    /// <summary>
    /// Preparing a regulatory pack is autonomous; submitting it is not. If an action ever both
    /// prepares and submits, the human step has been engineered out.
    /// </summary>
    [Fact]
    public void Preparing_a_regulatory_pack_does_not_also_submit_it()
    {
        var preparing = Load().Triggers
            .Where(t => t.Action.Contains("PREP", StringComparison.OrdinalIgnoreCase))
            .ToArray();

        Assert.NotEmpty(preparing);

        foreach (var rule in preparing)
        {
            Assert.False(
                rule.Action.Contains("SUBMIT", StringComparison.OrdinalIgnoreCase)
                || rule.Action.Contains("SEND", StringComparison.OrdinalIgnoreCase),
                $"'{rule.Action}' both prepares and submits; the human gate is bypassed.");
        }
    }

    /// <summary>
    /// An escalation with no current_tier constraint can fire from any tier, which turns a
    /// staged escalation into a jump straight to the top.
    /// </summary>
    [Fact]
    public void Every_escalation_is_guarded_by_the_tier_it_escalates_from()
    {
        var unguarded = Load().Triggers
            .Where(t => string.Equals(t.Action, "ENTER_TIER", StringComparison.OrdinalIgnoreCase)
                     && t.TargetTier is > 0
                     && !t.Constraints.Any(c => c.Contains("current_tier", StringComparison.OrdinalIgnoreCase)))
            .Select(t => $"{t.Event} -> tier {t.TargetTier}")
            .ToArray();

        Assert.True(unguarded.Length == 0,
            $"Unguarded escalation(s): {string.Join(", ", unguarded)}");
    }

    /// <summary>
    /// Each escalation should advance one tier. A rule that skips tiers silently removes the
    /// intervening SLA windows and the contact attempts they represent.
    /// </summary>
    [Fact]
    public void Escalations_advance_a_single_tier_at_a_time()
    {
        var skipping = new List<string>();

        foreach (var rule in Load().Triggers.Where(t =>
                     string.Equals(t.Action, "ENTER_TIER", StringComparison.OrdinalIgnoreCase) && t.TargetTier is > 0))
        {
            var from = rule.Constraints
                .Select(c => System.Text.RegularExpressions.Regex.Match(c, @"current_tier\s*==\s*(\d+)"))
                .FirstOrDefault(m => m.Success);

            if (from is null)
            {
                continue;
            }

            if (rule.TargetTier - int.Parse(from.Groups[1].Value) != 1)
            {
                skipping.Add($"{from.Groups[1].Value} -> {rule.TargetTier}");
            }
        }

        Assert.True(skipping.Count == 0, $"Tier-skipping escalation(s): {string.Join(", ", skipping)}");
    }

    /// <summary>
    /// The repo copy and the Helm-mounted copy must agree on content. Line endings differ and
    /// that is not a drift; a differing rule set is.
    /// </summary>
    [Fact]
    public void The_helm_mounted_copy_matches_the_repo_copy()
    {
        var repo = ConfigPath();
        var helm = Path.Combine(
            Directory.GetParent(repo)!.Parent!.Parent!.FullName,
            "Infrastructure", "helm", "sentinel-escalation-seed", "files", "krpt.triggers.yaml");

        if (!File.Exists(helm))
        {
            return;
        }

        var a = Load(repo);
        var b = Load(helm);

        Assert.Equal(a.Version, b.Version);
        Assert.Equal(a.Triggers.Count, b.Triggers.Count);

        foreach (var (x, y) in a.Triggers.Zip(b.Triggers))
        {
            Assert.Equal(x.Event, y.Event);
            Assert.Equal(x.Action, y.Action);
            Assert.Equal(x.TargetTier, y.TargetTier);
            Assert.Equal(x.Constraints, y.Constraints);
        }
    }
}
