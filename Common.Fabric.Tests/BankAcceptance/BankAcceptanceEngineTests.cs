using Common.Fabric.BankAcceptance.Models;
using Common.Fabric.BankAcceptance.Services;
using Xunit;

namespace Common.Fabric.Tests.BankAcceptance;

public sealed class BankAcceptanceEngineTests
{
    private static readonly DateTimeOffset T0 = new(2026, 1, 1, 0, 0, 0, TimeSpan.Zero);

    private static BankAcceptanceEngine CreateEngine(out InMemoryBankEngagementStore store)
    {
        store = new InMemoryBankEngagementStore();
        return new BankAcceptanceEngine(store, () => T0);
    }

    private static async Task<BankEngagement> CreateEngagementAsync(BankAcceptanceEngine engine, string institution = "BANK_ZA")
    {
        return await engine.CreateAsync(
            institutionId: institution,
            jurisdiction: "ZA",
            actor: "tester",
            bankProfileRef: "BANK_ZA",
            assignedOwner: "owner@korenet.cloud",
            engagementId: $"eng-{institution}");
    }

    [Fact]
    public async Task FullPath_EverySequentialTransition_IsAcceptedInOrder()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);
        Assert.Equal(AcceptanceLifecycleState.BankDiscovered, engagement.CurrentState);

        var path = AcceptanceLifecycle.SequentialPath;
        for (var i = 1; i < path.Count; i++)
        {
            var target = path[i];
            var needsEvidence = AcceptanceLifecycle.RequiresBankEvidence(target);
            var result = await engine.TransitionAsync(
                engagement.EngagementId,
                target,
                actor: "tester",
                evidenceRef: needsEvidence ? $"ev-{target}" : null);

            Assert.True(result.Accepted, $"Transition to {target} was rejected: {result.RejectionReason}");
            Assert.Equal(target, result.Engagement!.CurrentState);
            Assert.Equal(path[i - 1], result.Transition!.FromState);
            Assert.Equal(target, result.Transition.ToState);
        }

        var final = await engine.GetAsync(engagement.EngagementId);
        Assert.Equal(AcceptanceLifecycleState.ContinuouslyMonitored, final!.CurrentState);
        // One entry per transition plus the creation entry.
        Assert.Equal(path.Count, final.StateHistory.Count);
    }

    [Fact]
    public async Task SkippedState_IsRejected()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);

        var result = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.RelationshipIdentified, "tester");

        Assert.False(result.Accepted);
        Assert.Contains("Illegal transition", result.RejectionReason);
        // Fail-closed: nothing mutated.
        var stored = await engine.GetAsync(engagement.EngagementId);
        Assert.Equal(AcceptanceLifecycleState.BankDiscovered, stored!.CurrentState);
        Assert.Single(stored.StateHistory);
    }

    [Fact]
    public async Task BackwardTransition_IsRejected()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);
        var forward = await engine.TransitionAsync(engagement.EngagementId, AcceptanceLifecycleState.BankQualified, "tester");
        Assert.True(forward.Accepted);

        var result = await engine.TransitionAsync(engagement.EngagementId, AcceptanceLifecycleState.BankDiscovered, "tester");

        Assert.False(result.Accepted);
        Assert.Equal(AcceptanceLifecycleState.BankQualified, result.Engagement!.CurrentState);
    }

    [Fact]
    public async Task UnknownEngagement_IsRejectedFailClosed()
    {
        var engine = CreateEngine(out _);

        var result = await engine.TransitionAsync("eng-missing", AcceptanceLifecycleState.BankQualified, "tester");

        Assert.False(result.Accepted);
        Assert.Contains("not found", result.RejectionReason);
        Assert.Null(result.Engagement);
    }

    [Fact]
    public async Task ParticipationApproved_WithoutEvidence_IsRejected()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);

        // Walk to CommercialReview — the state immediately before PARTICIPATION_APPROVED.
        foreach (var target in AcceptanceLifecycle.SequentialPath
                     .Skip(1)
                     .TakeWhile(s => s != AcceptanceLifecycleState.ParticipationApproved))
        {
            var r = await engine.TransitionAsync(engagement.EngagementId, target, "tester");
            Assert.True(r.Accepted);
        }

        var noEvidence = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.ParticipationApproved, "tester");
        Assert.False(noEvidence.Accepted);
        Assert.Contains("evidence", noEvidence.RejectionReason, StringComparison.OrdinalIgnoreCase);

        var blankEvidence = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.ParticipationApproved, "tester", evidenceRef: "   ");
        Assert.False(blankEvidence.Accepted);

        var withEvidence = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.ParticipationApproved, "tester",
            evidenceRef: "bank-board-resolution-2026-014");
        Assert.True(withEvidence.Accepted);
        Assert.Equal("bank-board-resolution-2026-014", withEvidence.Transition!.EvidenceRef);
    }

    [Fact]
    public async Task PostApprovalStates_AlsoRequireEvidence()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);

        foreach (var target in AcceptanceLifecycle.SequentialPath
                     .Skip(1)
                     .TakeWhile(s => s != AcceptanceLifecycleState.IntegrationAgreementExecuted))
        {
            var r = await engine.TransitionAsync(
                engagement.EngagementId, target, "tester",
                evidenceRef: AcceptanceLifecycle.RequiresBankEvidence(target) ? "ev" : null);
            Assert.True(r.Accepted);
        }

        var rejected = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.IntegrationAgreementExecuted, "tester");
        Assert.False(rejected.Accepted);
        Assert.Equal(AcceptanceLifecycleState.ParticipationApproved, rejected.Engagement!.CurrentState);
    }

    [Fact]
    public async Task Decline_IsTerminalAndIrreversible()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);
        await engine.TransitionAsync(engagement.EngagementId, AcceptanceLifecycleState.BankQualified, "tester");

        var declined = await engine.DeclineAsync(
            engagement.EngagementId, "tester", declineReason: "Institution withdrew.");
        Assert.True(declined.Accepted);
        Assert.Equal(AcceptanceLifecycleState.BankDeclined, declined.Engagement!.CurrentState);
        Assert.Equal("Institution withdrew.", declined.Engagement.DeclineReason);

        var forward = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.RelationshipIdentified, "tester", evidenceRef: "ev");
        Assert.False(forward.Accepted);

        var declineAgain = await engine.DeclineAsync(engagement.EngagementId, "tester", "again");
        Assert.False(declineAgain.Accepted);

        var resume = await engine.ResumeAsync(engagement.EngagementId, "tester");
        Assert.False(resume.Accepted);

        var stored = await engine.GetAsync(engagement.EngagementId);
        Assert.Equal(AcceptanceLifecycleState.BankDeclined, stored!.CurrentState);
    }

    [Fact]
    public async Task Decline_AfterParticipationApproved_IsRejected()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);

        foreach (var target in AcceptanceLifecycle.SequentialPath
                     .Skip(1)
                     .TakeWhile(s => s != AcceptanceLifecycleState.IntegrationAgreementExecuted))
        {
            var r = await engine.TransitionAsync(
                engagement.EngagementId, target, "tester",
                evidenceRef: AcceptanceLifecycle.RequiresBankEvidence(target) ? "ev" : null);
            Assert.True(r.Accepted);
        }

        var declined = await engine.DeclineAsync(engagement.EngagementId, "tester", "too late");
        Assert.False(declined.Accepted);
        Assert.Equal(AcceptanceLifecycleState.ParticipationApproved, declined.Engagement!.CurrentState);
    }

    [Fact]
    public async Task SuspendResume_RestoresPreSuspensionState()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);

        // Advance to TechnicalReview.
        foreach (var target in AcceptanceLifecycle.SequentialPath
                     .Skip(1)
                     .TakeWhile(s => s != AcceptanceLifecycleState.LegalReview))
        {
            var r = await engine.TransitionAsync(engagement.EngagementId, target, "tester");
            Assert.True(r.Accepted);
        }

        var suspended = await engine.SuspendAsync(engagement.EngagementId, "tester", "bank requested pause");
        Assert.True(suspended.Accepted);
        Assert.Equal(AcceptanceLifecycleState.EngagementSuspended, suspended.Engagement!.CurrentState);
        Assert.Equal(AcceptanceLifecycleState.TechnicalReview, suspended.Engagement.SuspendedFromState);

        // No forward progress while suspended.
        var blocked = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.LegalReview, "tester");
        Assert.False(blocked.Accepted);

        var resumed = await engine.ResumeAsync(engagement.EngagementId, "tester");
        Assert.True(resumed.Accepted);
        Assert.Equal(AcceptanceLifecycleState.TechnicalReview, resumed.Engagement!.CurrentState);
        Assert.Null(resumed.Engagement.SuspendedFromState);

        // Forward progress works again after resume.
        var next = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.LegalReview, "tester");
        Assert.True(next.Accepted);
    }

    [Fact]
    public async Task IdempotentReplay_OfCurrentState_ChangesNothing()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);
        await engine.TransitionAsync(engagement.EngagementId, AcceptanceLifecycleState.BankQualified, "tester");

        var replay = await engine.TransitionAsync(
            engagement.EngagementId, AcceptanceLifecycleState.BankQualified, "tester");

        Assert.True(replay.Accepted);
        Assert.True(replay.IsIdempotentReplay);

        var stored = await engine.GetAsync(engagement.EngagementId);
        Assert.Equal(2, stored!.StateHistory.Count); // create + one transition only
    }

    [Fact]
    public async Task Decline_WhileSuspended_UsesPreSuspensionState()
    {
        var engine = CreateEngine(out _);
        var engagement = await CreateEngagementAsync(engine);
        await engine.TransitionAsync(engagement.EngagementId, AcceptanceLifecycleState.BankQualified, "tester");
        await engine.SuspendAsync(engagement.EngagementId, "tester");

        var declined = await engine.DeclineAsync(engagement.EngagementId, "tester", "withdrew during pause");
        Assert.True(declined.Accepted);
        Assert.Equal(AcceptanceLifecycleState.BankDeclined, declined.Engagement!.CurrentState);
    }

    [Fact]
    public async Task Store_ListsByStateAndInstitution()
    {
        var engine = CreateEngine(out var store);
        var a = await CreateEngagementAsync(engine, "BANK_A");
        await CreateEngagementAsync(engine, "BANK_B");
        await engine.TransitionAsync(a.EngagementId, AcceptanceLifecycleState.BankQualified, "tester");

        var qualified = await store.ListByStateAsync(AcceptanceLifecycleState.BankQualified);
        Assert.Single(qualified);
        Assert.Equal(a.EngagementId, qualified[0].EngagementId);

        var forA = await store.ListByInstitutionAsync("bank_a");
        Assert.Single(forA);
    }
}
