using KoreNet.Common.Krpt;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// Drives the evaluator with the real config/krpt/triggers.yaml rather than hand-written rules,
/// so these fail if the shipped file stops meaning what the tests assume.
/// </summary>
public class KrptTriggerEvaluatorTests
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
            .Deserialize<TriggerFile>(File.ReadAllText(path!));

        return new KrptTriggerEvaluator(file.Triggers
            .Select(t => new KrptEscalationRule
            {
                Event = t.Event,
                Action = t.Action,
                TargetTier = t.TargetTier,
                Description = t.Description,
                Constraints = t.Constraints,
            })
            .ToArray());
    }

    [Fact]
    public void A_posted_ledger_entry_with_a_missing_ack_starts_observation()
    {
        var result = RealEvaluator().Evaluate("LEDGER.POSTED", new Dictionary<string, string?>
        {
            ["amount"] = "1500.00",
            ["ack_status"] = "ACK_MISSING",
        });

        Assert.True(result.Matched, result.UnmetConstraint ?? result.Error);
        Assert.Equal("ENTER_TIER", result.Rule!.Action);
        Assert.Equal(0, result.Rule.TargetTier);
    }

    /// <summary>A zero-amount posting is not a payment to chase.</summary>
    [Fact]
    public void A_zero_amount_posting_does_not_start_observation()
    {
        var result = RealEvaluator().Evaluate("LEDGER.POSTED", new Dictionary<string, string?>
        {
            ["amount"] = "0",
            ["ack_status"] = "ACK_MISSING",
        });

        Assert.False(result.Matched);
        Assert.Contains("amount", result.UnmetConstraint);
    }

    [Fact]
    public void An_already_acknowledged_posting_does_not_start_observation()
    {
        var result = RealEvaluator().Evaluate("LEDGER.POSTED", new Dictionary<string, string?>
        {
            ["amount"] = "1500.00",
            ["ack_status"] = "ACK_RECEIVED",
        });

        Assert.False(result.Matched);
        Assert.Contains("ack_status", result.UnmetConstraint);
    }

    [Theory]
    [InlineData("0", 1)]
    [InlineData("1", 2)]
    [InlineData("2", 3)]
    [InlineData("3", 4)]
    public void Silence_escalates_exactly_one_tier(string currentTier, int expectedTarget)
    {
        var evaluator = RealEvaluator();
        var evt = currentTier == "0" ? "TIMER.SLA_BREACH" : "TIMER.NO_RESPONSE";

        var result = evaluator.Evaluate(evt, new Dictionary<string, string?> { ["current_tier"] = currentTier });

        Assert.True(result.Matched, result.UnmetConstraint ?? result.Error);
        Assert.Equal("ENTER_TIER", result.Rule!.Action);
        Assert.Equal(expectedTarget, result.Rule.TargetTier);
    }

    /// <summary>
    /// The tier the case is actually in decides the step. Without this the same timer event would
    /// match the first rule in the file regardless of where the case had reached.
    /// </summary>
    [Fact]
    public void A_timer_event_from_an_unknown_tier_matches_nothing()
    {
        var result = RealEvaluator().Evaluate("TIMER.NO_RESPONSE", new Dictionary<string, string?>());

        Assert.False(result.Matched);
    }

    [Fact]
    public void An_ack_closes_the_case_only_when_a_kore_id_is_present()
    {
        var evaluator = RealEvaluator();

        var withId = evaluator.Evaluate("ACK.RECEIVED", new Dictionary<string, string?>
        {
            ["kore_id"] = "8a1f0c9e-2b3d-4e5f-9a0b-1c2d3e4f5a6b",
        });
        Assert.True(withId.Matched, withId.UnmetConstraint);
        Assert.Equal("CLOSE_CASE", withId.Rule!.Action);

        var withoutId = evaluator.Evaluate("ACK.RECEIVED", new Dictionary<string, string?>());
        Assert.False(withoutId.Matched);

        var blankId = evaluator.Evaluate("ACK.RECEIVED", new Dictionary<string, string?> { ["kore_id"] = "  " });
        Assert.False(blankId.Matched);
    }

    [Fact]
    public void Tier_four_refusal_or_silence_prepares_the_regulatory_pack()
    {
        var evaluator = RealEvaluator();

        var refusal = evaluator.Evaluate("CASE.STATE", new Dictionary<string, string?>
        {
            ["current_tier"] = "4",
            ["last_response_classification"] = "WRITTEN_REFUSAL",
        });
        Assert.True(refusal.Matched, refusal.UnmetConstraint);
        Assert.Equal("PREP_TIER5_REGULATORY_PACK", refusal.Rule!.Action);

        var silence = evaluator.Evaluate("CASE.STATE", new Dictionary<string, string?>
        {
            ["current_tier"] = "4",
            ["timer_event"] = "NO_RESPONSE",
        });
        Assert.True(silence.Matched, silence.UnmetConstraint);
    }

    /// <summary>
    /// The irreversible step. Neither a wrong actor nor a missing one may authorize a regulatory
    /// submission, and an empty context must not read as "no objection".
    /// </summary>
    [Fact]
    public void Only_the_named_actor_can_authorize_a_regulatory_submission()
    {
        var evaluator = RealEvaluator();

        var authorized = evaluator.Evaluate("HUMAN_ACK", new Dictionary<string, string?>
        {
            ["requested_action"] = "AUTHORIZE_REGULATORY_SUBMISSION",
            ["actor"] = "bryan@korenet.cloud",
        });
        Assert.True(authorized.Matched, authorized.UnmetConstraint);
        Assert.Equal("MARK_READY_FOR_SUBMISSION", authorized.Rule!.Action);

        var wrongActor = evaluator.Evaluate("HUMAN_ACK", new Dictionary<string, string?>
        {
            ["requested_action"] = "AUTHORIZE_REGULATORY_SUBMISSION",
            ["actor"] = "someone.else@korenet.cloud",
        });
        Assert.False(wrongActor.Matched);

        var noActor = evaluator.Evaluate("HUMAN_ACK", new Dictionary<string, string?>
        {
            ["requested_action"] = "AUTHORIZE_REGULATORY_SUBMISSION",
        });
        Assert.False(noActor.Matched);

        Assert.False(evaluator.Evaluate("HUMAN_ACK", new Dictionary<string, string?>()).Matched);
    }

    [Fact]
    public void An_unknown_event_matches_nothing()
    {
        Assert.False(RealEvaluator().Evaluate("SOMETHING.ELSE", new Dictionary<string, string?>()).Matched);
        Assert.False(RealEvaluator().Evaluate("", new Dictionary<string, string?>()).Matched);
    }

    /// <summary>
    /// A constraint the evaluator cannot parse must refuse, not be skipped. Skipping it silently
    /// promotes a rule to "all conditions met" on the strength of a typo.
    /// </summary>
    [Fact]
    public void An_unparseable_constraint_refuses_rather_than_being_ignored()
    {
        var evaluator = new KrptTriggerEvaluator([
            new KrptEscalationRule
            {
                Event = "X",
                Action = "ENTER_TIER",
                TargetTier = 1,
                Constraints = ["current_tier ~= 0"],
            }
        ]);

        var result = evaluator.Evaluate("X", new Dictionary<string, string?> { ["current_tier"] = "0" });

        Assert.False(result.Matched);
        Assert.NotNull(result.Error);
        Assert.Contains("Unsupported constraint", result.Error);
    }

    [Fact]
    public void A_non_numeric_bound_refuses_rather_than_comparing_as_text()
    {
        var evaluator = new KrptTriggerEvaluator([
            new KrptEscalationRule { Event = "X", Action = "A", Constraints = ["amount > lots"] }
        ]);

        var result = evaluator.Evaluate("X", new Dictionary<string, string?> { ["amount"] = "5" });

        Assert.False(result.Matched);
        Assert.Contains("is not a number", result.Error);
    }
}
