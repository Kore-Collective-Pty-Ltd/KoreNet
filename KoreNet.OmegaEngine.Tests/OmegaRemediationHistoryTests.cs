using FluentAssertions;
using KoreNet.OmegaEngine.EndState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>§6: remediation history — append-only records and repeated-failure detection.</summary>
public class OmegaRemediationHistoryTests
{
    private static OmegaRemediationAction Act(string id, string outcome = "failed", int minutesAgo = 0) =>
        new($"a-{id}", "OMEGA-01", "restart pod", "ops", outcome, null,
            DateTimeOffset.UtcNow.AddMinutes(-minutesAgo));

    [Fact]
    public async Task Action_store_keeps_append_only_history_and_latest()
    {
        var store = new InMemoryRemediationActionStore();
        store.PersistenceMode.Should().Be("memory-session");
        await store.SaveAsync(Act("1", "failed", 5));
        await store.SaveAsync(Act("2", "succeeded", 1));

        var history = await store.GetHistoryAsync("OMEGA-01");
        history.Should().HaveCount(2);
        history.Select(a => a.ActionId).Should().Equal("a-1", "a-2");

        var latest = await store.GetLatestAsync();
        latest["OMEGA-01"].Outcome.Should().Be("succeeded");
    }

    [Fact]
    public void Queue_flags_repeated_failures_for_root_cause_first()
    {
        var entries = new List<OmegaCatalogueEntry>
        {
            new("OMEGA-01", "T", OmegaTier.Omega20, "s", null, [], []),
        };
        var evidence = new Dictionary<string, OmegaEndStateEvidence>
        {
            ["OMEGA-01"] = new("OMEGA-01", true, OmegaImplementationStatus.None,
                OmegaAcceptance.None, [], [], []),
        };
        var report = new OmegaOmegaEvaluator().EvaluateAll(entries, evidence);
        var history = new Dictionary<string, IReadOnlyList<OmegaRemediationAction>>
        {
            ["OMEGA-01"] = [Act("1", "failed", 10), Act("2", "failed", 5)],
        };

        var queue = OmegaRemediationQueue.Build(report, entries, history);

        queue[0].FailedActionCount.Should().Be(2);
        queue[0].LastAction!.Outcome.Should().Be("failed");
        queue[0].SuggestedActions[0].Should().Contain("root-cause investigation",
            "§6: the same unsuccessful repair is never silently repeated");
    }

    [Fact]
    public void Queue_without_history_still_works()
    {
        var entries = new List<OmegaCatalogueEntry>
        {
            new("OMEGA-01", "T", OmegaTier.Omega20, "s", null, [], []),
        };
        var report = new OmegaOmegaEvaluator().EvaluateAll(entries, new Dictionary<string, OmegaEndStateEvidence>());
        var queue = OmegaRemediationQueue.Build(report, entries);

        queue.Should().ContainSingle();
        queue[0].FailedActionCount.Should().Be(0);
        queue[0].LastAction.Should().BeNull();
    }
}
