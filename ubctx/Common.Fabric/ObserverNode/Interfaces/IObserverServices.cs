// IObserverServices.cs
// Observer Node evidence tier — service contracts.
// The observer tier is a DISTINCT tier from agent nodes: independent
// evidence watchers whose records can never be conflated with agent
// self-reports. Observers record; they never create evidence, promote
// state, or execute operations.

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ObserverNode.Models;

namespace Common.Fabric.ObserverNode.Interfaces;

/// <summary>
/// An evidence observer bound to an <see cref="ObserverIdentity"/>. Started
/// and stopped per <see cref="ObservationScope"/>; while running it records
/// observations into an <see cref="IObservedEvidenceStore"/>.
/// </summary>
public interface IEvidenceObserver
{
    /// <summary>The observer's validated identity.</summary>
    ObserverIdentity Identity { get; }

    /// <summary>Whether the observer is currently running for any scope.</summary>
    bool IsRunning { get; }

    /// <summary>
    /// Starts observing the given scope. Implementations must validate the
    /// identity fail-closed (an invalid identity never runs) and must refuse
    /// scopes outside <see cref="ObserverIdentity.InstitutionScope"/>.
    /// </summary>
    Task StartAsync(ObservationScope scope, CancellationToken ct = default);

    /// <summary>Stops observing. Idempotent — stopping a stopped observer succeeds.</summary>
    Task StopAsync(CancellationToken ct = default);
}

/// <summary>
/// Append-only store of <see cref="ObservedEvidence"/>. There are deliberately
/// no update or delete methods: evidence is never mutated, only superseded by
/// later observations.
/// </summary>
public interface IObservedEvidenceStore
{
    /// <summary>
    /// Appends an observation. Idempotent on <see cref="ObservedEvidence.ObservationId"/>:
    /// re-appending an identical record returns the stored record without
    /// duplication; re-appending different content under the same id MUST fail
    /// (fail-closed — the store never silently overwrites).
    /// </summary>
    /// <returns>The stored record (the appended one, or the pre-existing identical one).</returns>
    Task<ObservedEvidence> AppendAsync(ObservedEvidence evidence, CancellationToken ct = default);

    /// <summary>
    /// Queries observations by subject, observer, kind, provenance class and
    /// captured-at time range. All supplied filter fields are ANDed.
    /// </summary>
    Task<IReadOnlyList<ObservedEvidence>> QueryAsync(
        ObservationQuery query, CancellationToken ct = default);
}

/// <summary>
/// Classifies how much genuine independence exists behind the evidence for a
/// subject. Read-only: it produces a <see cref="CorroborationReport"/> for
/// consumers (truth promotion, alerting, audit) and never changes state
/// itself.
/// </summary>
public interface ICorroborationService
{
    /// <summary>
    /// Builds the corroboration report for a subject — the observations held,
    /// the provenance classes present and corroborating, any normative-fact
    /// conflicts, and the resulting <see cref="CorroborationVerdict"/>.
    /// </summary>
    /// <param name="subjectRef">UETR / transaction / posting / statement ref.</param>
    Task<CorroborationReport> FindCorroborationAsync(
        string subjectRef, CancellationToken ct = default);
}
