// IBankAcceptanceServices.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// Invariant: no institution may be asserted as accepted/approved without bank-originated evidence

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.BankAcceptance.Models;

namespace Common.Fabric.BankAcceptance.Interfaces;

/// <summary>
/// The GBAAF lifecycle engine. Enforces the ordered transition table
/// (<see cref="AcceptanceLifecycle"/>), the evidence gate at and beyond
/// <see cref="AcceptanceLifecycleState.ParticipationApproved"/>, decline
/// irreversibility, and suspend/resume semantics. Every mutating call returns a
/// fail-closed <see cref="AcceptanceTransitionResult"/> — rejections never mutate
/// the engagement.
/// </summary>
public interface IBankAcceptanceEngine
{
    /// <summary>Loads an engagement, or null when unknown.</summary>
    Task<BankEngagement?> GetAsync(string engagementId, CancellationToken ct = default);

    /// <summary>
    /// Registers a new engagement in <see cref="AcceptanceLifecycleState.BankDiscovered"/>.
    /// </summary>
    /// <param name="institutionId">Institution identifier.</param>
    /// <param name="jurisdiction">ISO jurisdiction.</param>
    /// <param name="actor">Actor registering the engagement.</param>
    /// <param name="bankProfileRef">Optional bank-profile registry key (bankCode).</param>
    /// <param name="assignedOwner">Optional KoreNet-side owner.</param>
    /// <param name="engagementId">Optional explicit engagement id; generated when omitted.</param>
    /// <param name="evidenceRef">Optional evidence for the discovery assertion.</param>
    /// <param name="note">Optional note recorded on the initial history entry.</param>
    /// <param name="ct">Cancellation token.</param>
    Task<BankEngagement> CreateAsync(
        string institutionId,
        string jurisdiction,
        string actor,
        string? bankProfileRef = null,
        string? assignedOwner = null,
        string? engagementId = null,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default);

    /// <summary>
    /// Attempts a forward transition along the sequential path.
    /// Rejects (fail-closed) unknown engagements, illegal or skipped targets, targets at
    /// or beyond <see cref="AcceptanceLifecycleState.ParticipationApproved"/> without a
    /// non-empty <paramref name="evidenceRef"/>, and any transition on a declined or
    /// suspended engagement. Re-requesting the current state is an idempotent replay.
    /// </summary>
    Task<AcceptanceTransitionResult> TransitionAsync(
        string engagementId,
        AcceptanceLifecycleState target,
        string actor,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default);

    /// <summary>
    /// Terminally declines an engagement. Legal only from states strictly before
    /// <see cref="AcceptanceLifecycleState.ParticipationApproved"/> (including while
    /// suspended from such a state). <paramref name="declineReason"/> is required.
    /// </summary>
    Task<AcceptanceTransitionResult> DeclineAsync(
        string engagementId,
        string actor,
        string declineReason,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default);

    /// <summary>
    /// Suspends an engagement, recording the pre-suspension state for later resumption.
    /// Legal from any state except declined and already-suspended.
    /// </summary>
    Task<AcceptanceTransitionResult> SuspendAsync(
        string engagementId,
        string actor,
        string? note = null,
        CancellationToken ct = default);

    /// <summary>
    /// Resumes a suspended engagement back to its recorded pre-suspension state.
    /// Legal only while suspended.
    /// </summary>
    Task<AcceptanceTransitionResult> ResumeAsync(
        string engagementId,
        string actor,
        string? evidenceRef = null,
        string? note = null,
        CancellationToken ct = default);
}

/// <summary>Persistence abstraction for <see cref="BankEngagement"/> records.</summary>
public interface IBankEngagementStore
{
    /// <summary>Loads an engagement by id, or null when unknown.</summary>
    Task<BankEngagement?> GetAsync(string engagementId, CancellationToken ct = default);

    /// <summary>Persists (upserts) an engagement.</summary>
    Task SaveAsync(BankEngagement engagement, CancellationToken ct = default);

    /// <summary>Lists engagements currently in the given state.</summary>
    Task<IReadOnlyList<BankEngagement>> ListByStateAsync(AcceptanceLifecycleState state, CancellationToken ct = default);

    /// <summary>Lists engagements for one institution.</summary>
    Task<IReadOnlyList<BankEngagement>> ListByInstitutionAsync(string institutionId, CancellationToken ct = default);
}

/// <summary>
/// Optional sink for emitted <see cref="BankAcceptanceTransitioned"/> records, e.g. an
/// event-bus publisher. When supplied to the engine it receives every applied
/// transition; publication failures do not roll back the state change (the durable
/// record is the engagement's own history).
/// </summary>
public interface IBankAcceptanceEventSink
{
    /// <summary>Publishes one applied transition.</summary>
    Task PublishAsync(BankAcceptanceTransitioned transitioned, CancellationToken ct = default);
}

/// <summary>
/// Supplies the raw package sections for an institution — the tailoring source (config,
/// dossier generator, or content service).
/// </summary>
public interface IAcceptancePackageSectionProvider
{
    /// <summary>Returns the sections to assemble for the institution's package.</summary>
    Task<IReadOnlyList<AcceptancePackageSection>> GetSectionsAsync(string institutionId, CancellationToken ct = default);
}

/// <summary>Builds and validates tailored acceptance packages.</summary>
public interface IAcceptancePackageBuilder
{
    /// <summary>
    /// Builds the package for an institution and validates it. Unverifiable claims are
    /// reported in <see cref="AcceptancePackageBuildResult.Validation"/> — never silently
    /// included.
    /// </summary>
    Task<AcceptancePackageBuildResult> BuildAsync(string institutionId, CancellationToken ct = default);
}

/// <summary>
/// Pure-function workflow analysis over engagement records: outstanding actions,
/// overdue items against per-state SLAs, and deterministic next-action recommendation.
/// Implementations hold an injected clock; nothing here mutates state.
/// </summary>
public interface IAcceptanceWorkflow
{
    /// <summary>Incomplete outstanding actions, ordered by due instant then id.</summary>
    IReadOnlyList<OutstandingAction> GetOutstandingActions(BankEngagement engagement);

    /// <summary>
    /// Overdue items: actions past their due instant, plus a state-progression item when
    /// the engagement has dwelt in its current state beyond that state's SLA.
    /// </summary>
    IReadOnlyList<OverdueItem> GetOverdueItems(BankEngagement engagement);

    /// <summary>Deterministic next-action recommendation for the engagement.</summary>
    NextActionRecommendation RecommendNextAction(BankEngagement engagement);
}
