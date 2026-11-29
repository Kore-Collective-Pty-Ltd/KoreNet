// BankEngagement.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// Invariant: no field on this record may assert bank acceptance without an EvidenceRef

using System;
using System.Collections.Generic;

namespace Common.Fabric.BankAcceptance.Models;

/// <summary>
/// One immutable entry in an engagement's state history. Every assertion of a
/// lifecycle state carries its provenance: who asserted it, when, and — for
/// acceptance-bearing states — the bank-originated evidence that authorizes it.
/// </summary>
public sealed record StateTransitionEntry
{
    /// <summary>The state the engagement transitioned from.</summary>
    public required AcceptanceLifecycleState FromState { get; init; }

    /// <summary>The state asserted by this entry.</summary>
    public required AcceptanceLifecycleState State { get; init; }

    /// <summary>UTC timestamp at which the transition was applied.</summary>
    public required DateTimeOffset TransitionedAtUtc { get; init; }

    /// <summary>Identity of the actor that performed the transition.</summary>
    public required string Actor { get; init; }

    /// <summary>
    /// Reference to supporting evidence (document id, signed artefact hash, mail id…).
    /// Mandatory for transitions into states at or beyond
    /// <see cref="AcceptanceLifecycleState.ParticipationApproved"/> — enforced by the engine.
    /// </summary>
    public string? EvidenceRef { get; init; }

    /// <summary>Optional human-readable note.</summary>
    public string? Note { get; init; }
}

/// <summary>Named contact points at the institution, by role.</summary>
public sealed record EngagementContactPoints
{
    /// <summary>Relationship / business sponsor contact.</summary>
    public string? Relationship { get; init; }

    /// <summary>Technical integration contact.</summary>
    public string? Technical { get; init; }

    /// <summary>Operations contact.</summary>
    public string? Operations { get; init; }

    /// <summary>Escalation contact.</summary>
    public string? Escalation { get; init; }
}

/// <summary>An outstanding work item on the engagement.</summary>
public sealed record OutstandingAction
{
    /// <summary>Stable identifier of the action.</summary>
    public required string ActionId { get; init; }

    /// <summary>What must be done.</summary>
    public required string Description { get; init; }

    /// <summary>Who is expected to do it.</summary>
    public string? AssignedTo { get; init; }

    /// <summary>Due instant (UTC). Null when the action has no deadline.</summary>
    public DateTimeOffset? DueAtUtc { get; init; }

    /// <summary>True once the action is complete.</summary>
    public bool Completed { get; init; }

    /// <summary>Evidence backing completion, when applicable.</summary>
    public string? EvidenceRef { get; init; }
}

/// <summary>An open question raised during the engagement.</summary>
public sealed record OpenQuestion
{
    /// <summary>Stable identifier of the question.</summary>
    public required string QuestionId { get; init; }

    /// <summary>The question text.</summary>
    public required string Question { get; init; }

    /// <summary>Who raised it.</summary>
    public string? AskedBy { get; init; }

    /// <summary>Who answered it, when resolved.</summary>
    public string? AnsweredBy { get; init; }

    /// <summary>The answer, when resolved.</summary>
    public string? Answer { get; init; }

    /// <summary>Evidence backing the answer, when applicable.</summary>
    public string? EvidenceRef { get; init; }

    /// <summary>True once an answer has been recorded.</summary>
    public bool Resolved => !string.IsNullOrWhiteSpace(Answer);
}

/// <summary>
/// The engagement record — the GBAAF aggregate. Tracks one institution's journey
/// through <see cref="AcceptanceLifecycleState"/>.
/// <para>
/// Invariant: no field may assert bank acceptance without an <c>EvidenceRef</c>.
/// <see cref="CurrentState"/> is only ever mutated through the engine, which refuses
/// to assert any state at or beyond
/// <see cref="AcceptanceLifecycleState.ParticipationApproved"/> without a non-empty
/// evidence reference recorded in <see cref="StateHistory"/>.
/// </para>
/// </summary>
public sealed record BankEngagement
{
    /// <summary>Unique engagement identifier (e.g. <c>gbaaf-{institution}-{guid}</c>).</summary>
    public required string EngagementId { get; init; }

    /// <summary>Institution identifier the engagement belongs to.</summary>
    public required string InstitutionId { get; init; }

    /// <summary>
    /// Optional reference key into the bank-profile registry (the <c>bankCode</c> of the
    /// institution's <c>BankProfile</c> in /config/banks). Kept as an opaque key so this
    /// library stays dependency-free; resolution happens in the consuming service.
    /// </summary>
    public string? BankProfileRef { get; init; }

    /// <summary>ISO jurisdiction the institution operates under.</summary>
    public required string Jurisdiction { get; init; }

    /// <summary>Current lifecycle state.</summary>
    public required AcceptanceLifecycleState CurrentState { get; init; }

    /// <summary>
    /// The state held immediately before suspension. Set only while
    /// <see cref="CurrentState"/> is <see cref="AcceptanceLifecycleState.EngagementSuspended"/>;
    /// resumption restores this value.
    /// </summary>
    public AcceptanceLifecycleState? SuspendedFromState { get; init; }

    /// <summary>Append-only history of state assertions, oldest first.</summary>
    public required IReadOnlyList<StateTransitionEntry> StateHistory { get; init; }

    /// <summary>KoreNet-side owner accountable for the engagement.</summary>
    public string? AssignedOwner { get; init; }

    /// <summary>Institution-side contact points by role.</summary>
    public EngagementContactPoints ContactPoints { get; init; } = new();

    /// <summary>Open work items on the engagement.</summary>
    public IReadOnlyList<OutstandingAction> OutstandingActions { get; init; } = Array.Empty<OutstandingAction>();

    /// <summary>Unresolved questions on the engagement.</summary>
    public IReadOnlyList<OpenQuestion> OpenQuestions { get; init; } = Array.Empty<OpenQuestion>();

    /// <summary>Why the engagement was declined. Set only in the terminal declined state.</summary>
    public string? DeclineReason { get; init; }

    /// <summary>UTC timestamp the engagement was created.</summary>
    public required DateTimeOffset CreatedAtUtc { get; init; }

    /// <summary>UTC timestamp the record was last mutated.</summary>
    public required DateTimeOffset UpdatedAtUtc { get; init; }

    /// <summary>UTC instant the current state was entered (last history entry, or creation).</summary>
    public DateTimeOffset CurrentStateEnteredAtUtc =>
        StateHistory.Count > 0 ? StateHistory[StateHistory.Count - 1].TransitionedAtUtc : CreatedAtUtc;
}

/// <summary>
/// Domain record emitted for every applied lifecycle transition. Carries the fields
/// needed for correlation-ready event publication; a publisher may fill
/// <see cref="CorrelationId"/> and place the record on the event bus unchanged.
/// </summary>
public sealed record BankAcceptanceTransitioned
{
    /// <summary>Engagement the transition applies to.</summary>
    public required string EngagementId { get; init; }

    /// <summary>Institution the engagement belongs to.</summary>
    public required string InstitutionId { get; init; }

    /// <summary>State transitioned from.</summary>
    public required AcceptanceLifecycleState FromState { get; init; }

    /// <summary>State asserted by the transition.</summary>
    public required AcceptanceLifecycleState ToState { get; init; }

    /// <summary>Actor that performed the transition.</summary>
    public required string Actor { get; init; }

    /// <summary>Evidence reference backing the assertion, when supplied/required.</summary>
    public string? EvidenceRef { get; init; }

    /// <summary>Optional note recorded with the transition.</summary>
    public string? Note { get; init; }

    /// <summary>UTC instant the transition was applied.</summary>
    public required DateTimeOffset OccurredAtUtc { get; init; }

    /// <summary>Correlation identifier for downstream event publication.</summary>
    public string? CorrelationId { get; init; }
}

/// <summary>
/// Fail-closed result of an engine operation. <see cref="Accepted"/> is false on any
/// refusal; <see cref="RejectionReason"/> then explains why. A rejected operation
/// never mutates the engagement.
/// </summary>
public sealed record AcceptanceTransitionResult
{
    /// <summary>True when the requested state change was applied.</summary>
    public required bool Accepted { get; init; }

    /// <summary>Why the request was refused, when <see cref="Accepted"/> is false.</summary>
    public string? RejectionReason { get; init; }

    /// <summary>
    /// True when the request replayed an already-applied transition — the engagement
    /// already sat in the target state, so no new history was appended.
    /// </summary>
    public bool IsIdempotentReplay { get; init; }

    /// <summary>The emitted transition record, when a transition was applied or replayed.</summary>
    public BankAcceptanceTransitioned? Transition { get; init; }

    /// <summary>The engagement after the operation (unchanged on rejection).</summary>
    public BankEngagement? Engagement { get; init; }
}

/// <summary>Kind of an overdue workflow item.</summary>
public enum OverdueItemKind
{
    /// <summary>An outstanding action past its due instant.</summary>
    Action,

    /// <summary>The engagement has dwelt in its current state beyond the state SLA.</summary>
    StateProgression
}

/// <summary>One overdue item computed by the acceptance workflow.</summary>
public sealed record OverdueItem
{
    /// <summary>Stable identifier (action id, or the engagement id for state progression).</summary>
    public required string ItemId { get; init; }

    /// <summary>Which kind of item is overdue.</summary>
    public required OverdueItemKind Kind { get; init; }

    /// <summary>Human-readable description.</summary>
    public required string Description { get; init; }

    /// <summary>UTC instant the item became due.</summary>
    public required DateTimeOffset DueAtUtc { get; init; }

    /// <summary>How far past due the item is.</summary>
    public required TimeSpan OverdueBy { get; init; }
}

/// <summary>Deterministic next-action recommendation.</summary>
public sealed record NextActionRecommendation
{
    /// <summary>The engagement's state at evaluation time.</summary>
    public required AcceptanceLifecycleState CurrentState { get; init; }

    /// <summary>Human-readable recommendation.</summary>
    public required string Recommendation { get; init; }

    /// <summary>The outstanding action to work next, when the recommendation is action-driven.</summary>
    public string? ActionId { get; init; }

    /// <summary>The lifecycle target to pursue, when the recommendation is progression-driven.</summary>
    public AcceptanceLifecycleState? SuggestedTargetState { get; init; }
}
