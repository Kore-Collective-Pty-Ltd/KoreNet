// AcceptanceWorkflow.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// Pure-function workflow analysis: outstanding actions, overdue detection against
// per-state SLAs, deterministic next-action recommendation. Nothing here mutates state.

using System;
using System.Collections.Generic;
using System.Linq;
using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;

namespace Common.Fabric.BankAcceptance.Services;

/// <summary>
/// Implementation of <see cref="IAcceptanceWorkflow"/>. All computations are pure
/// functions over <see cref="BankEngagement"/> records; the only inputs are the record,
/// the configured per-state SLAs, and the injected clock.
/// </summary>
public sealed class AcceptanceWorkflow : IAcceptanceWorkflow
{
    private readonly IReadOnlyDictionary<AcceptanceLifecycleState, TimeSpan> _stateSlas;
    private readonly Func<DateTimeOffset> _clock;

    /// <summary>
    /// Default dwell-time SLAs per sequential state. States absent from this map (e.g.
    /// <see cref="AcceptanceLifecycleState.ContinuouslyMonitored"/>, a steady state) have
    /// no progression deadline and can never produce a state-progression overdue item.
    /// </summary>
    public static IReadOnlyDictionary<AcceptanceLifecycleState, TimeSpan> DefaultStateSlas { get; } =
        new Dictionary<AcceptanceLifecycleState, TimeSpan>
        {
            [AcceptanceLifecycleState.BankDiscovered] = TimeSpan.FromDays(30),
            [AcceptanceLifecycleState.BankQualified] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.RelationshipIdentified] = TimeSpan.FromDays(21),
            [AcceptanceLifecycleState.EngagementPrepared] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.ContactAuthorized] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.EngagementInitiated] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.BankResponseReceived] = TimeSpan.FromDays(21),
            [AcceptanceLifecycleState.TechnicalReview] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.LegalReview] = TimeSpan.FromDays(21),
            [AcceptanceLifecycleState.SecurityReview] = TimeSpan.FromDays(21),
            [AcceptanceLifecycleState.CommercialReview] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.ParticipationApproved] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.IntegrationAgreementExecuted] = TimeSpan.FromDays(21),
            [AcceptanceLifecycleState.CredentialsProvisioned] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.NetworkApproved] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.HandshakeCompleted] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.NodeEnrolled] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.IntegrationTested] = TimeSpan.FromDays(14),
            [AcceptanceLifecycleState.ProductionApproved] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.BankActivated] = TimeSpan.FromDays(7),
            [AcceptanceLifecycleState.OperationsAccepted] = TimeSpan.FromDays(14)
        };

    /// <summary>
    /// Creates the workflow analyzer.
    /// </summary>
    /// <param name="stateSlas">
    /// Dwell-time SLA per state; defaults to <see cref="DefaultStateSlas"/>.
    /// </param>
    /// <param name="clock">Injectable clock; defaults to <see cref="DateTimeOffset.UtcNow"/>.</param>
    public AcceptanceWorkflow(
        IReadOnlyDictionary<AcceptanceLifecycleState, TimeSpan>? stateSlas = null,
        Func<DateTimeOffset>? clock = null)
    {
        _stateSlas = stateSlas ?? DefaultStateSlas;
        _clock = clock ?? (() => DateTimeOffset.UtcNow);
    }

    /// <inheritdoc />
    public IReadOnlyList<OutstandingAction> GetOutstandingActions(BankEngagement engagement)
    {
        ArgumentNullException.ThrowIfNull(engagement);
        return engagement.OutstandingActions
            .Where(a => !a.Completed)
            .OrderBy(a => a.DueAtUtc ?? DateTimeOffset.MaxValue)
            .ThenBy(a => a.ActionId, StringComparer.Ordinal)
            .ToList();
    }

    /// <inheritdoc />
    public IReadOnlyList<OverdueItem> GetOverdueItems(BankEngagement engagement)
    {
        ArgumentNullException.ThrowIfNull(engagement);
        var now = _clock();
        var items = new List<OverdueItem>();

        foreach (var action in GetOutstandingActions(engagement))
        {
            if (action.DueAtUtc is { } due && due < now)
            {
                items.Add(new OverdueItem
                {
                    ItemId = action.ActionId,
                    Kind = OverdueItemKind.Action,
                    Description = action.Description,
                    DueAtUtc = due,
                    OverdueBy = now - due
                });
            }
        }

        if (_stateSlas.TryGetValue(engagement.CurrentState, out var sla))
        {
            var entered = engagement.CurrentStateEnteredAtUtc;
            var due = entered + sla;
            if (due < now)
            {
                items.Add(new OverdueItem
                {
                    ItemId = engagement.EngagementId,
                    Kind = OverdueItemKind.StateProgression,
                    Description = $"Engagement has dwelt in {engagement.CurrentState} beyond the {sla} state SLA.",
                    DueAtUtc = due,
                    OverdueBy = now - due
                });
            }
        }

        return items
            .OrderBy(i => i.DueAtUtc)
            .ThenBy(i => i.ItemId, StringComparer.Ordinal)
            .ToList();
    }

    /// <inheritdoc />
    public NextActionRecommendation RecommendNextAction(BankEngagement engagement)
    {
        ArgumentNullException.ThrowIfNull(engagement);

        // 1. Terminal state — nothing further can happen.
        if (engagement.CurrentState == AcceptanceLifecycleState.BankDeclined)
        {
            return Recommend(engagement,
                "Engagement is terminally declined; no further action is possible.");
        }

        // 2. Suspended — resume before anything else can proceed.
        if (engagement.CurrentState == AcceptanceLifecycleState.EngagementSuspended)
        {
            return Recommend(engagement,
                $"Engagement is suspended; resume to restore {engagement.SuspendedFromState}.",
                suggestedTarget: engagement.SuspendedFromState);
        }

        // 3. Steady state — monitor only.
        if (engagement.CurrentState == AcceptanceLifecycleState.ContinuouslyMonitored)
        {
            return Recommend(engagement,
                "Institution is activated and continuously monitored; no progression action remains.");
        }

        // 4. Overdue items first — the most-overdue (earliest due) item wins deterministically.
        var overdue = GetOverdueItems(engagement);
        var stateOverdue = overdue.FirstOrDefault(i => i.Kind == OverdueItemKind.StateProgression);
        if (stateOverdue is not null)
        {
            return Recommend(engagement,
                $"Escalate: {stateOverdue.Description} Overdue by {stateOverdue.OverdueBy}.",
                suggestedTarget: AcceptanceLifecycle.NextState(engagement.CurrentState));
        }

        var actionOverdue = overdue.FirstOrDefault(i => i.Kind == OverdueItemKind.Action);
        if (actionOverdue is not null)
        {
            return Recommend(engagement,
                $"Complete overdue action '{actionOverdue.ItemId}': {actionOverdue.Description}",
                actionId: actionOverdue.ItemId);
        }

        // 5. Next outstanding action by due instant.
        var next = GetOutstandingActions(engagement).FirstOrDefault();
        if (next is not null)
        {
            return Recommend(engagement,
                $"Complete action '{next.ActionId}': {next.Description}",
                actionId: next.ActionId);
        }

        // 6. Nothing outstanding — advance to the next lifecycle state.
        var nextState = AcceptanceLifecycle.NextState(engagement.CurrentState);
        return nextState is { } target
            ? Recommend(engagement,
                $"Advance the engagement to {target}.",
                suggestedTarget: target)
            : Recommend(engagement, "No outstanding actions or progression available.");
    }

    private static NextActionRecommendation Recommend(
        BankEngagement engagement,
        string recommendation,
        string? actionId = null,
        AcceptanceLifecycleState? suggestedTarget = null) =>
        new()
        {
            CurrentState = engagement.CurrentState,
            Recommendation = recommendation,
            ActionId = actionId,
            SuggestedTargetState = suggestedTarget
        };
}
