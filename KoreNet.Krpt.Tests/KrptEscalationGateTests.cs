using KoreNet.Common.Krpt;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// The decision the Sentinel worker makes before escalating a live case. Three ways it can
/// proceed - sanctioned, observing, or with no rules at all - and only the first is a positive
/// result. These pin that they stay distinguishable, because collapsing them is how a missing
/// config file reads as approval.
/// </summary>
public class KrptEscalationGateTests
{
    private static KrptTriggerEvaluator RealEvaluator()
    {
        var dir = AppContext.BaseDirectory;
        string? path = null;

        while (dir is not null)
        {
            var candidate = Path.Combine(dir, "config", "krpt", "triggers.yaml");
            if (File.Exists(candidate)) { path = candidate; break; }
            dir = Directory.GetParent(dir)?.FullName;
        }

        Assert.NotNull(path);

        var file = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build()
            .Deserialize<Wrapper>(File.ReadAllText(path!));

        return new KrptTriggerEvaluator(file.Triggers
            .Select(t => new KrptEscalationRule
            {
                Event = t.Event,
                Action = t.Action,
                TargetTier = t.TargetTier,
                Constraints = t.Constraints,
            })
            .ToArray());
    }

    private sealed class Wrapper
    {
        public List<Row> Triggers { get; set; } = [];
    }

    private sealed class Row
    {
        public string Event { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public int? TargetTier { get; set; }
        public List<string> Constraints { get; set; } = [];
    }

    [Fact]
    public void Tier_zero_waits_on_its_own_sla_every_other_tier_is_silence()
    {
        Assert.Equal(KrptEscalationGate.TierZeroEvent, KrptEscalationGate.EventForTier(0));

        foreach (var tier in new[] { 1, 2, 3, 4, 5 })
        {
            Assert.Equal(KrptEscalationGate.SilenceEvent, KrptEscalationGate.EventForTier(tier));
        }
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public void The_escalations_the_config_declares_are_sanctioned(int tier)
    {
        var decision = KrptEscalationGate.Decide(RealEvaluator(), tier, enforce: true);

        Assert.True(decision.Allowed, decision.Reason);
        Assert.True(decision.Sanctioned);
        Assert.False(decision.ObservedOnly);
        Assert.False(decision.NoRulesLoaded);
    }

    /// <summary>
    /// Tier 4 has no onward escalation - it prepares a regulatory pack, which is a different
    /// event. An unsanctioned tier must be blocked when enforcing.
    /// </summary>
    [Fact]
    public void An_undeclared_escalation_is_blocked_when_enforcing()
    {
        var decision = KrptEscalationGate.Decide(RealEvaluator(), currentTier: 4, enforce: true);

        Assert.False(decision.Allowed);
        Assert.False(decision.Sanctioned);
        Assert.NotNull(decision.Reason);
    }

    [Fact]
    public void The_same_escalation_proceeds_while_observing_and_says_so()
    {
        var decision = KrptEscalationGate.Decide(RealEvaluator(), currentTier: 4, enforce: false);

        Assert.True(decision.Allowed);
        Assert.False(decision.Sanctioned);
        Assert.True(decision.ObservedOnly);
        Assert.NotNull(decision.Reason);
    }

    /// <summary>
    /// A missing rule file must not stop payment chasing, but it must never look like approval
    /// either - it proceeds, unsanctioned, and flagged as a misconfiguration.
    /// </summary>
    [Fact]
    public void No_rules_proceeds_but_is_never_reported_as_sanctioned()
    {
        foreach (var enforce in new[] { true, false })
        {
            var empty = KrptEscalationGate.Decide(new KrptTriggerEvaluator([]), 2, enforce);
            Assert.True(empty.Allowed);
            Assert.False(empty.Sanctioned);
            Assert.True(empty.NoRulesLoaded);

            var missing = KrptEscalationGate.Decide(null, 2, enforce);
            Assert.True(missing.Allowed);
            Assert.False(missing.Sanctioned);
            Assert.True(missing.NoRulesLoaded);
        }
    }

    /// <summary>
    /// Enforcement must change only whether an unsanctioned escalation proceeds. It must never
    /// turn an unsanctioned one into a sanctioned one.
    /// </summary>
    [Fact]
    public void Enforcement_never_changes_whether_a_rule_matched()
    {
        var evaluator = RealEvaluator();

        foreach (var tier in new[] { 0, 1, 2, 3, 4, 5 })
        {
            Assert.Equal(
                KrptEscalationGate.Decide(evaluator, tier, enforce: true).Sanctioned,
                KrptEscalationGate.Decide(evaluator, tier, enforce: false).Sanctioned);
        }
    }
}
