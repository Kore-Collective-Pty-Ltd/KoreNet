using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;
using Common.Fabric.BankAcceptance.Services;
using Xunit;

namespace Common.Fabric.Tests.BankAcceptance;

public sealed class AcceptanceWorkflowTests
{
    private static readonly DateTimeOffset Now = new(2026, 6, 1, 12, 0, 0, TimeSpan.Zero);

    private static AcceptanceWorkflow CreateWorkflow(
        IReadOnlyDictionary<AcceptanceLifecycleState, TimeSpan>? slas = null) =>
        new(slas, () => Now);

    private static BankEngagement Engagement(
        AcceptanceLifecycleState state,
        DateTimeOffset? enteredAt = null,
        IReadOnlyList<OutstandingAction>? actions = null)
    {
        var entered = enteredAt ?? Now;
        return new BankEngagement
        {
            EngagementId = "eng-1",
            InstitutionId = "BANK_ZA",
            Jurisdiction = "ZA",
            CurrentState = state,
            SuspendedFromState = state == AcceptanceLifecycleState.EngagementSuspended
                ? AcceptanceLifecycleState.TechnicalReview
                : null,
            StateHistory = new List<StateTransitionEntry>
            {
                new()
                {
                    FromState = state,
                    State = state,
                    TransitionedAtUtc = entered,
                    Actor = "tester"
                }
            },
            OutstandingActions = actions ?? Array.Empty<OutstandingAction>(),
            CreatedAtUtc = entered,
            UpdatedAtUtc = entered
        };
    }

    private static OutstandingAction Action(string id, DateTimeOffset? due = null, bool completed = false) =>
        new()
        {
            ActionId = id,
            Description = $"Do {id}",
            DueAtUtc = due,
            Completed = completed
        };

    [Fact]
    public void GetOutstandingActions_FiltersCompletedAndOrdersByDue()
    {
        var actions = new List<OutstandingAction>
        {
            Action("b", due: Now.AddDays(3)),
            Action("done", due: Now.AddDays(-1), completed: true),
            Action("a", due: Now.AddDays(1)),
            Action("nodue")
        };
        var workflow = CreateWorkflow();

        var result = workflow.GetOutstandingActions(Engagement(AcceptanceLifecycleState.TechnicalReview, actions: actions));

        Assert.Equal(new[] { "a", "b", "nodue" }, result.Select(r => r.ActionId).ToArray());
    }

    [Fact]
    public void GetOverdueItems_FlagsPastDueActions()
    {
        var actions = new List<OutstandingAction>
        {
            Action("late", due: Now.AddDays(-2)),
            Action("ontime", due: Now.AddDays(2))
        };
        var workflow = CreateWorkflow();

        // Entered the state right now so only the action is overdue.
        var items = workflow.GetOverdueItems(
            Engagement(AcceptanceLifecycleState.TechnicalReview, enteredAt: Now, actions: actions));

        var item = Assert.Single(items);
        Assert.Equal("late", item.ItemId);
        Assert.Equal(OverdueItemKind.Action, item.Kind);
        Assert.Equal(TimeSpan.FromDays(2), item.OverdueBy);
    }

    [Fact]
    public void GetOverdueItems_FlagsStateDwellBeyondSla()
    {
        var slas = new Dictionary<AcceptanceLifecycleState, TimeSpan>
        {
            [AcceptanceLifecycleState.TechnicalReview] = TimeSpan.FromDays(10)
        };
        var workflow = CreateWorkflow(slas);

        var items = workflow.GetOverdueItems(
            Engagement(AcceptanceLifecycleState.TechnicalReview, enteredAt: Now.AddDays(-20)));

        var item = Assert.Single(items);
        Assert.Equal(OverdueItemKind.StateProgression, item.Kind);
        Assert.Equal("eng-1", item.ItemId);
        Assert.Equal(TimeSpan.FromDays(10), item.OverdueBy);
        Assert.Equal(Now.AddDays(-10), item.DueAtUtc);
    }

    [Fact]
    public void GetOverdueItems_NoSlaForContinuouslyMonitored()
    {
        var workflow = CreateWorkflow();

        var items = workflow.GetOverdueItems(
            Engagement(AcceptanceLifecycleState.ContinuouslyMonitored, enteredAt: Now.AddYears(-1)));

        Assert.Empty(items);
    }

    [Fact]
    public void RecommendNextAction_Declined_IsTerminal()
    {
        var workflow = CreateWorkflow();

        var rec = workflow.RecommendNextAction(Engagement(AcceptanceLifecycleState.BankDeclined));

        Assert.Contains("declined", rec.Recommendation, StringComparison.OrdinalIgnoreCase);
        Assert.Null(rec.SuggestedTargetState);
        Assert.Null(rec.ActionId);
    }

    [Fact]
    public void RecommendNextAction_Suspended_SuggestsResume()
    {
        var workflow = CreateWorkflow();

        var rec = workflow.RecommendNextAction(Engagement(AcceptanceLifecycleState.EngagementSuspended));

        Assert.Equal(AcceptanceLifecycleState.TechnicalReview, rec.SuggestedTargetState);
        Assert.Contains("resume", rec.Recommendation, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void RecommendNextAction_PicksEarliestDueAction()
    {
        var actions = new List<OutstandingAction>
        {
            Action("later", due: Now.AddDays(5)),
            Action("first", due: Now.AddDays(1))
        };
        var workflow = CreateWorkflow();

        var rec = workflow.RecommendNextAction(
            Engagement(AcceptanceLifecycleState.TechnicalReview, enteredAt: Now, actions: actions));

        Assert.Equal("first", rec.ActionId);
    }

    [Fact]
    public void RecommendNextAction_OverdueAction_BeatsOutstanding()
    {
        var actions = new List<OutstandingAction>
        {
            Action("late", due: Now.AddDays(-1)),
            Action("future", due: Now.AddDays(1))
        };
        var workflow = CreateWorkflow();

        var rec = workflow.RecommendNextAction(
            Engagement(AcceptanceLifecycleState.TechnicalReview, enteredAt: Now, actions: actions));

        Assert.Equal("late", rec.ActionId);
        Assert.Contains("overdue", rec.Recommendation, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void RecommendNextAction_StateSlaBreach_SuggestsEscalationAndNextState()
    {
        var slas = new Dictionary<AcceptanceLifecycleState, TimeSpan>
        {
            [AcceptanceLifecycleState.TechnicalReview] = TimeSpan.FromDays(10)
        };
        var workflow = CreateWorkflow(slas);

        var rec = workflow.RecommendNextAction(
            Engagement(AcceptanceLifecycleState.TechnicalReview, enteredAt: Now.AddDays(-30)));

        Assert.Equal(AcceptanceLifecycleState.LegalReview, rec.SuggestedTargetState);
        Assert.Contains("Escalate", rec.Recommendation);
    }

    [Fact]
    public void RecommendNextAction_NoWork_SuggestsNextLifecycleState()
    {
        var workflow = CreateWorkflow();

        var rec = workflow.RecommendNextAction(
            Engagement(AcceptanceLifecycleState.BankDiscovered, enteredAt: Now));

        Assert.Equal(AcceptanceLifecycleState.BankQualified, rec.SuggestedTargetState);
    }
}
