// BankAcceptanceEngine.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
//
// INVARIANT: this engine never marks an institution accepted or approved without a
// bank-originated evidence reference. Every state assertion carries provenance —
// Actor, timestamp, and (for states at or beyond ParticipationApproved) a mandatory
// non-empty EvidenceRef recorded in the engagement's immutable StateHistory. The engine
// fails closed: unknown engagements, skipped or backward targets, missing evidence,
// and operations on declined engagements are all rejected without mutation.

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;

namespace Common.Fabric.BankAcceptance.Services;

/// <summary>
/// Implementation of <see cref="IBankAcceptanceEngine"/> — the GBAAF lifecycle state
/// machine. All rules are enforced before any mutation, and every applied transition
/// both appends to <see cref="BankEngagement.StateHistory"/> and emits a
/// <see cref="BankAcceptanceTransitioned"/> record suitable for event publication.
/// </summary>
public sealed class BankAcceptanceEngine : IBankAcceptanceEngine
{
    private readonly IBankEngagementStore _store;
    private readonly IBankAcceptanceEventSink? _eventSink;
    private readonly Func<DateTimeOffset> _clock;

    // Serializes get-check-mutate-save cycles so concurrent callers cannot produce
    // interleaved illegal transitions against a non-transactional store.
    private readonly SemaphoreSlim _gate = new(1, 1);

    /// <summary>
    /// Creates the engine.
    /// </summary>
    /// <param name="store">Engagement persistence.</param>
    /// <param name="clock">Injectable clock; defaults to <see cref="DateTimeOffset.UtcNow"/>.</param>
    /// <param name="eventSink">Optional publisher for emitted transition records.</param>
    public BankAcceptanceEngine(
        IBankEngagementStore store,
        Func<DateTimeOffset>? clock = null,
        IBankAcceptanceEventSink? eventSink = null)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));
        _clock = clock ?? (() => DateTimeOffset.UtcNow);
        _eventSink = eventSink;
    }

    /// <inheritdoc />
    public Task<BankEngagement?> GetAsync(string engagementId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(engagementId);
        return _store.GetAsync(engagementId, ct);
    }

    /// <inheritdoc />
    public async Task<BankEngagement> CreateAsync(
        string institutionId,
        string jurisdiction,
        string actor,
        string? bankProfileRef = null,
        string? assignedOwner = null,
        string? engagementId = null,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(institutionId);
        ArgumentException.ThrowIfNullOrWhiteSpace(jurisdiction);
        ArgumentException.ThrowIfNullOrWhiteSpace(actor);

        var now = _clock();
        var id = string.IsNullOrWhiteSpace(engagementId)
            ? $"gbaaf-{institutionId}-{Guid.NewGuid():N}"
            : engagementId;

        var existing = await _store.GetAsync(id, ct).ConfigureAwait(false);
        if (existing is not null)
        {
            return existing;
        }

        var engagement = new BankEngagement
        {
            EngagementId = id,
            InstitutionId = institutionId,
            BankProfileRef = bankProfileRef,
            Jurisdiction = jurisdiction,
            CurrentState = AcceptanceLifecycleState.BankDiscovered,
            StateHistory = new List<StateTransitionEntry>
            {
                new()
                {
                    FromState = AcceptanceLifecycleState.BankDiscovered,
                    State = AcceptanceLifecycleState.BankDiscovered,
                    TransitionedAtUtc = now,
                    Actor = actor,
                    EvidenceRef = evidenceRef,
                    Note = note ?? "Engagement registered."
                }
            },
            AssignedOwner = assignedOwner,
            CreatedAtUtc = now,
            UpdatedAtUtc = now
        };

        await _store.SaveAsync(engagement, ct).ConfigureAwait(false);
        return engagement;
    }

    /// <inheritdoc />
    public async Task<AcceptanceTransitionResult> TransitionAsync(
        string engagementId,
        AcceptanceLifecycleState target,
        string actor,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(engagementId);
        ArgumentException.ThrowIfNullOrWhiteSpace(actor);

        await _gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            var engagement = await _store.GetAsync(engagementId, ct).ConfigureAwait(false);
            if (engagement is null)
            {
                return Reject(engagementId,
                    $"Engagement '{engagementId}' not found. Fail-closed: no state may be asserted for an unknown engagement.");
            }

            // Idempotent replay: the engagement already sits in the requested state and the
            // last history entry asserts it — return the recorded assertion, change nothing.
            if (target == engagement.CurrentState)
            {
                var last = engagement.StateHistory[engagement.StateHistory.Count - 1];
                return new AcceptanceTransitionResult
                {
                    Accepted = true,
                    IsIdempotentReplay = true,
                    Transition = new BankAcceptanceTransitioned
                    {
                        EngagementId = engagement.EngagementId,
                        InstitutionId = engagement.InstitutionId,
                        FromState = last.FromState,
                        ToState = last.State,
                        Actor = last.Actor,
                        EvidenceRef = last.EvidenceRef,
                        Note = last.Note,
                        OccurredAtUtc = last.TransitionedAtUtc,
                        CorrelationId = engagement.EngagementId
                    },
                    Engagement = engagement
                };
            }

            if (engagement.CurrentState == AcceptanceLifecycleState.BankDeclined)
            {
                return Reject(engagement, engagementId,
                    $"Engagement '{engagementId}' is BANK_DECLINED (terminal, irreversible). No further transitions are permitted.");
            }

            if (engagement.CurrentState == AcceptanceLifecycleState.EngagementSuspended)
            {
                return Reject(engagement, engagementId,
                    $"Engagement '{engagementId}' is ENGAGEMENT_SUSPENDED. ResumeAsync must restore the prior state before any forward transition.");
            }

            if (target == AcceptanceLifecycleState.BankDeclined)
            {
                return Reject(engagement, engagementId,
                    "BANK_DECLINED must be entered via DeclineAsync so a decline reason is recorded.");
            }

            if (target == AcceptanceLifecycleState.EngagementSuspended)
            {
                return Reject(engagement, engagementId,
                    "ENGAGEMENT_SUSPENDED must be entered via SuspendAsync so the pre-suspension state is recorded.");
            }

            if (!AcceptanceLifecycle.IsLegalSequentialTransition(engagement.CurrentState, target))
            {
                return Reject(engagement, engagementId,
                    $"Illegal transition {engagement.CurrentState} -> {target}. Only the immediate next lifecycle state is permitted; no state may be skipped or revisited.");
            }

            if (AcceptanceLifecycle.RequiresBankEvidence(target) && string.IsNullOrWhiteSpace(evidenceRef))
            {
                return Reject(engagement, engagementId,
                    $"Transition into {target} asserts bank acceptance and requires a non-empty bank-originated evidence reference. Fail-closed.");
            }

            return await ApplyTransitionAsync(engagement, target, actor, evidenceRef, note, ct)
                .ConfigureAwait(false);
        }
        finally
        {
            _gate.Release();
        }
    }

    /// <inheritdoc />
    public async Task<AcceptanceTransitionResult> DeclineAsync(
        string engagementId,
        string actor,
        string declineReason,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(engagementId);
        ArgumentException.ThrowIfNullOrWhiteSpace(actor);
        ArgumentException.ThrowIfNullOrWhiteSpace(declineReason);

        await _gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            var engagement = await _store.GetAsync(engagementId, ct).ConfigureAwait(false);
            if (engagement is null)
            {
                return Reject(engagementId,
                    $"Engagement '{engagementId}' not found. Fail-closed: no state may be asserted for an unknown engagement.");
            }

            if (engagement.CurrentState == AcceptanceLifecycleState.BankDeclined)
            {
                return Reject(engagement, engagementId,
                    $"Engagement '{engagementId}' is already BANK_DECLINED. The terminal state is irreversible.");
            }

            // From suspension, decline legality is judged on the underlying pre-suspension state.
            var effectiveState = engagement.CurrentState == AcceptanceLifecycleState.EngagementSuspended
                ? engagement.SuspendedFromState ?? engagement.CurrentState
                : engagement.CurrentState;

            if (!AcceptanceLifecycle.CanDeclineFrom(effectiveState))
            {
                return Reject(engagement, engagementId,
                    $"BANK_DECLINED is reachable only from states before PARTICIPATION_APPROVED. Effective state is {effectiveState}.");
            }

            var now = _clock();
            var history = new List<StateTransitionEntry>(engagement.StateHistory)
            {
                new()
                {
                    FromState = engagement.CurrentState,
                    State = AcceptanceLifecycleState.BankDeclined,
                    TransitionedAtUtc = now,
                    Actor = actor,
                    EvidenceRef = evidenceRef,
                    Note = note
                }
            };

            var updated = engagement with
            {
                CurrentState = AcceptanceLifecycleState.BankDeclined,
                SuspendedFromState = null,
                DeclineReason = declineReason,
                StateHistory = history,
                UpdatedAtUtc = now
            };

            await _store.SaveAsync(updated, ct).ConfigureAwait(false);
            var transitioned = Emit(engagement, updated, actor, evidenceRef, note, now);
            await PublishAsync(transitioned, ct).ConfigureAwait(false);
            return Accept(updated, transitioned);
        }
        finally
        {
            _gate.Release();
        }
    }

    /// <inheritdoc />
    public async Task<AcceptanceTransitionResult> SuspendAsync(
        string engagementId,
        string actor,
        string? note = null,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(engagementId);
        ArgumentException.ThrowIfNullOrWhiteSpace(actor);

        await _gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            var engagement = await _store.GetAsync(engagementId, ct).ConfigureAwait(false);
            if (engagement is null)
            {
                return Reject(engagementId,
                    $"Engagement '{engagementId}' not found. Fail-closed: no state may be asserted for an unknown engagement.");
            }

            if (!AcceptanceLifecycle.CanSuspendFrom(engagement.CurrentState))
            {
                return Reject(engagement, engagementId,
                    $"Engagement '{engagementId}' cannot be suspended from {engagement.CurrentState}.");
            }

            var now = _clock();
            var history = new List<StateTransitionEntry>(engagement.StateHistory)
            {
                new()
                {
                    FromState = engagement.CurrentState,
                    State = AcceptanceLifecycleState.EngagementSuspended,
                    TransitionedAtUtc = now,
                    Actor = actor,
                    Note = note
                }
            };

            var updated = engagement with
            {
                SuspendedFromState = engagement.CurrentState,
                CurrentState = AcceptanceLifecycleState.EngagementSuspended,
                StateHistory = history,
                UpdatedAtUtc = now
            };

            await _store.SaveAsync(updated, ct).ConfigureAwait(false);
            var transitioned = Emit(engagement, updated, actor, evidenceRef: null, note, now);
            await PublishAsync(transitioned, ct).ConfigureAwait(false);
            return Accept(updated, transitioned);
        }
        finally
        {
            _gate.Release();
        }
    }

    /// <inheritdoc />
    public async Task<AcceptanceTransitionResult> ResumeAsync(
        string engagementId,
        string actor,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(engagementId);
        ArgumentException.ThrowIfNullOrWhiteSpace(actor);

        await _gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            var engagement = await _store.GetAsync(engagementId, ct).ConfigureAwait(false);
            if (engagement is null)
            {
                return Reject(engagementId,
                    $"Engagement '{engagementId}' not found. Fail-closed: no state may be asserted for an unknown engagement.");
            }

            if (engagement.CurrentState != AcceptanceLifecycleState.EngagementSuspended ||
                engagement.SuspendedFromState is null)
            {
                return Reject(engagement, engagementId,
                    $"Engagement '{engagementId}' is not suspended; there is no prior state to resume to.");
            }

            var resumeTo = engagement.SuspendedFromState.Value;
            var now = _clock();
            var history = new List<StateTransitionEntry>(engagement.StateHistory)
            {
                new()
                {
                    FromState = AcceptanceLifecycleState.EngagementSuspended,
                    State = resumeTo,
                    TransitionedAtUtc = now,
                    Actor = actor,
                    EvidenceRef = evidenceRef,
                    Note = note ?? $"Resumed to pre-suspension state {resumeTo}."
                }
            };

            var updated = engagement with
            {
                CurrentState = resumeTo,
                SuspendedFromState = null,
                StateHistory = history,
                UpdatedAtUtc = now
            };

            await _store.SaveAsync(updated, ct).ConfigureAwait(false);
            var transitioned = Emit(engagement, updated, actor, evidenceRef, note, now);
            await PublishAsync(transitioned, ct).ConfigureAwait(false);
            return Accept(updated, transitioned);
        }
        finally
        {
            _gate.Release();
        }
    }

    private async Task<AcceptanceTransitionResult> ApplyTransitionAsync(
        BankEngagement engagement,
        AcceptanceLifecycleState target,
        string actor,
        string? evidenceRef,
        string? note,
        CancellationToken ct)
    {
        var now = _clock();
        var history = new List<StateTransitionEntry>(engagement.StateHistory)
        {
            new()
            {
                FromState = engagement.CurrentState,
                State = target,
                TransitionedAtUtc = now,
                Actor = actor,
                EvidenceRef = evidenceRef,
                Note = note
            }
        };

        var updated = engagement with
        {
            CurrentState = target,
            StateHistory = history,
            UpdatedAtUtc = now
        };

        await _store.SaveAsync(updated, ct).ConfigureAwait(false);
        var transitioned = Emit(engagement, updated, actor, evidenceRef, note, now);
        await PublishAsync(transitioned, ct).ConfigureAwait(false);
        return Accept(updated, transitioned);
    }

    private static BankAcceptanceTransitioned Emit(
        BankEngagement before,
        BankEngagement after,
        string actor,
        string? evidenceRef,
        string? note,
        DateTimeOffset occurredAtUtc) =>
        new()
        {
            EngagementId = after.EngagementId,
            InstitutionId = after.InstitutionId,
            FromState = before.CurrentState,
            ToState = after.CurrentState,
            Actor = actor,
            EvidenceRef = evidenceRef,
            Note = note,
            OccurredAtUtc = occurredAtUtc,
            CorrelationId = after.EngagementId
        };

    private Task PublishAsync(BankAcceptanceTransitioned transitioned, CancellationToken ct) =>
        _eventSink is null ? Task.CompletedTask : _eventSink.PublishAsync(transitioned, ct);

    private static AcceptanceTransitionResult Accept(BankEngagement engagement, BankAcceptanceTransitioned transitioned) =>
        new()
        {
            Accepted = true,
            Transition = transitioned,
            Engagement = engagement
        };

    private static AcceptanceTransitionResult Reject(string engagementId, string reason) =>
        new()
        {
            Accepted = false,
            RejectionReason = reason
        };

    private static AcceptanceTransitionResult Reject(BankEngagement engagement, string engagementId, string reason) =>
        new()
        {
            Accepted = false,
            RejectionReason = reason,
            Engagement = engagement
        };
}
