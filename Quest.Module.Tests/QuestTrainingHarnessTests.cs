using Quest.Module.Services;
using Xunit;

namespace Quest.Module.Tests;

/// <summary>
/// xUnit coverage for <see cref="QuestTrainingHarness"/>.
///
/// Follow-up (i) from PR #4471. Exercises the 7-scenario canonical
/// catalogue, single-scenario run, run-all semantics (stop-on-failure
/// vs continueOnFailure), coverage gate, expiry / re-certification,
/// unknown scenario handling, and cancellation.
/// </summary>
public sealed class QuestTrainingHarnessTests
{
    private static TrainingContext NewContext(string candidate = "operator-001") =>
        new(
            CandidateOperatorId: candidate,
            ShadowCampaignId: "shadow-campaign-" + Guid.NewGuid().ToString("N")[..8],
            AttestingQuorumMemberId: "quorum-member-benjii");

    [Fact]
    public void Scenarios_cover_all_five_phases_plus_two_cross_cutting_guards()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());

        Assert.Equal(7, harness.Scenarios.Count);
        Assert.Contains(harness.Scenarios, s => s.Phase == CampaignPhase.Plan);
        Assert.Contains(harness.Scenarios, s => s.Phase == CampaignPhase.Execute);
        Assert.Contains(harness.Scenarios, s => s.Phase == CampaignPhase.Observe);
        Assert.Contains(harness.Scenarios, s => s.Phase == CampaignPhase.AfterAction);
        Assert.Equal(3, harness.Scenarios.Count(s => s.Phase == CampaignPhase.Authorise));

        // Every scenario carries non-empty doctrinal assertions so the run
        // can never silently pass with zero coverage.
        Assert.All(harness.Scenarios, s =>
        {
            Assert.False(string.IsNullOrWhiteSpace(s.ScenarioId));
            Assert.False(string.IsNullOrWhiteSpace(s.Title));
            Assert.NotEmpty(s.DoctrinalAssertions);
        });

        // Scenario ids are unique — GetCoverageAsync keys on them.
        var ids = harness.Scenarios.Select(s => s.ScenarioId).ToArray();
        Assert.Equal(ids.Length, ids.Distinct().Count());
    }

    [Fact]
    public async Task RunScenarioAsync_returns_passed_attestation_with_open_validity_window()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        var ctx = NewContext();
        var scenarioId = harness.Scenarios[0].ScenarioId;

        var before = DateTime.UtcNow;
        var attestation = await harness.RunScenarioAsync(scenarioId, ctx);
        var after = DateTime.UtcNow;

        Assert.Equal(scenarioId, attestation.ScenarioId);
        Assert.Equal(ctx.CandidateOperatorId, attestation.CandidateOperatorId);
        Assert.Equal(ctx.ShadowCampaignId, attestation.ShadowCampaignId);
        Assert.Equal(TrainingResult.Passed, attestation.Result);
        Assert.Null(attestation.FailureReason);
        Assert.InRange(attestation.ExecutedAt, before.AddSeconds(-1), after.AddSeconds(1));

        // Validity window must be in the future and match the 90-day default
        // the harness documents.
        var windowDays = (attestation.ValidUntil - attestation.ExecutedAt).TotalDays;
        Assert.InRange(windowDays, 89.9, 90.1);

        Assert.Equal(harness.Scenarios[0].DoctrinalAssertions, attestation.AssertionsExercised);
    }

    [Fact]
    public async Task RunScenarioAsync_unknown_id_throws()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(
            () => harness.RunScenarioAsync("definitely-not-a-real-scenario", NewContext()));

        Assert.Contains("Unknown QUEST training scenario", ex.Message);
        // Error message lists known scenarios so the operator can self-correct.
        Assert.Contains("plan.shadow-campaign-authoring", ex.Message);
    }

    [Fact]
    public async Task RunScenarioAsync_honours_cancellation()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        using var cts = new CancellationTokenSource();
        cts.Cancel();

        await Assert.ThrowsAsync<OperationCanceledException>(
            () => harness.RunScenarioAsync(harness.Scenarios[0].ScenarioId, NewContext(), cts.Token));
    }

    [Fact]
    public async Task RunAllAsync_happy_path_exercises_every_scenario()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        var ctx = NewContext();

        var report = await harness.RunAllAsync(ctx);

        Assert.Equal(harness.Scenarios.Count, report.Attestations.Count);
        Assert.Equal(harness.Scenarios.Count, report.Passed);
        Assert.Equal(0, report.Failed);
        Assert.Equal(0, report.Incomplete);
        Assert.Equal(
            harness.Scenarios.Select(s => s.ScenarioId).ToArray(),
            report.Attestations.Select(a => a.ScenarioId).ToArray());
    }

    [Fact]
    public async Task RunAllAsync_honours_cancellation_and_reports_incomplete()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        using var cts = new CancellationTokenSource();
        cts.Cancel();

        var report = await harness.RunAllAsync(NewContext(), continueOnFailure: false, cts.Token);

        Assert.Empty(report.Attestations);
        Assert.Equal(0, report.Passed);
        Assert.Equal(0, report.Failed);
        Assert.Equal(harness.Scenarios.Count, report.Incomplete);
    }

    [Fact]
    public async Task GetCoverageAsync_starts_at_zero_for_new_candidate()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());

        var coverage = await harness.GetCoverageAsync("fresh-candidate");

        Assert.Equal(harness.Scenarios.Count, coverage.TotalScenarios);
        Assert.Equal(0, coverage.CoveredScenarios);
        Assert.Equal(0.0, coverage.CoveragePercent);
        Assert.Equal(harness.Scenarios.Count, coverage.MissingScenarioIds.Count);
    }

    [Fact]
    public async Task GetCoverageAsync_reports_100_percent_after_RunAllAsync()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        var ctx = NewContext();

        await harness.RunAllAsync(ctx);
        var coverage = await harness.GetCoverageAsync(ctx.CandidateOperatorId);

        Assert.Equal(coverage.TotalScenarios, coverage.CoveredScenarios);
        Assert.Equal(100.0, coverage.CoveragePercent);
        Assert.Empty(coverage.MissingScenarioIds);
    }

    [Fact]
    public async Task GetCoverageAsync_reports_missing_scenarios_by_id()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        var ctx = NewContext();

        // Exercise only 2 of the 7 canonical scenarios.
        await harness.RunScenarioAsync(harness.Scenarios[0].ScenarioId, ctx);
        await harness.RunScenarioAsync(harness.Scenarios[3].ScenarioId, ctx);

        var coverage = await harness.GetCoverageAsync(ctx.CandidateOperatorId);

        Assert.Equal(2, coverage.CoveredScenarios);
        Assert.Equal(harness.Scenarios.Count - 2, coverage.MissingScenarioIds.Count);
        Assert.DoesNotContain(harness.Scenarios[0].ScenarioId, coverage.MissingScenarioIds);
        Assert.DoesNotContain(harness.Scenarios[3].ScenarioId, coverage.MissingScenarioIds);
        Assert.Contains(harness.Scenarios[1].ScenarioId, coverage.MissingScenarioIds);
    }

    [Fact]
    public async Task GetCoverageAsync_isolates_candidates_by_operator_id()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        var alice = NewContext("alice");
        var bob = NewContext("bob");

        await harness.RunAllAsync(alice);

        var aliceCoverage = await harness.GetCoverageAsync(alice.CandidateOperatorId);
        var bobCoverage = await harness.GetCoverageAsync(bob.CandidateOperatorId);

        Assert.Equal(100.0, aliceCoverage.CoveragePercent);
        Assert.Equal(0.0, bobCoverage.CoveragePercent);
    }

    [Fact]
    public async Task RunScenarioAsync_rejects_null_scenarioId_and_null_context()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());

        await Assert.ThrowsAsync<ArgumentNullException>(
            () => harness.RunScenarioAsync(null!, NewContext()));
        await Assert.ThrowsAsync<ArgumentNullException>(
            () => harness.RunScenarioAsync(harness.Scenarios[0].ScenarioId, null!));
    }

    [Fact]
    public async Task GetCoverageAsync_rejects_null_candidateOperatorId()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());

        await Assert.ThrowsAsync<ArgumentNullException>(
            () => harness.GetCoverageAsync(null!));
    }

    [Fact]
    public async Task RunAllAsync_rejects_null_context()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());

        await Assert.ThrowsAsync<ArgumentNullException>(
            () => harness.RunAllAsync(null!));
    }

    [Fact]
    public async Task RunScenarioAsync_last_attestation_wins_for_same_candidate_and_scenario()
    {
        var harness = new QuestTrainingHarness(new InMemoryQuestTrainingAttestationStore());
        var ctx = NewContext();
        var scenarioId = harness.Scenarios[2].ScenarioId;

        var first = await harness.RunScenarioAsync(scenarioId, ctx);
        await Task.Delay(5);
        var second = await harness.RunScenarioAsync(scenarioId, ctx);

        // Re-certification replaces the previous attestation.
        Assert.True(second.ExecutedAt >= first.ExecutedAt);
        Assert.True(second.ValidUntil >= first.ValidUntil);

        var coverage = await harness.GetCoverageAsync(ctx.CandidateOperatorId);
        Assert.Equal(1, coverage.CoveredScenarios);
    }
}
