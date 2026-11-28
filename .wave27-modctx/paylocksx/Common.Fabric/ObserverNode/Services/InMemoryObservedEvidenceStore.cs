// InMemoryObservedEvidenceStore.cs
// Observer Node evidence tier — thread-safe in-memory observation store for
// development and tests. Enforces append-only semantics: no update, no
// delete, idempotent append on ObservationId, fail-closed on a conflicting
// re-append.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ObserverNode.Interfaces;
using Common.Fabric.ObserverNode.Models;

namespace Common.Fabric.ObserverNode.Services;

/// <summary>
/// Thread-safe in-memory <see cref="IObservedEvidenceStore"/> for dev and
/// test workloads. Records are held in insertion order; queries snapshot
/// under the lock so enumeration is race-free.
/// </summary>
/// <remarks>
/// Append semantics: re-appending the same <see cref="ObservedEvidence.ObservationId"/>
/// with identical content returns the stored record (idempotent delivery —
/// observers may retry after transport failure). Re-appending the same id
/// with different content throws <see cref="InvalidOperationException"/>:
/// an append-only store never silently overwrites.
/// </remarks>
public sealed class InMemoryObservedEvidenceStore : IObservedEvidenceStore
{
    private readonly object _gate = new();
    private readonly Dictionary<string, ObservedEvidence> _byId = new(StringComparer.Ordinal);
    private readonly List<ObservedEvidence> _ordered = new();

    /// <inheritdoc />
    public Task<ObservedEvidence> AppendAsync(
        ObservedEvidence evidence, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(evidence);
        ct.ThrowIfCancellationRequested();

        var errors = evidence.Validate();
        if (errors.Count > 0)
        {
            throw new ArgumentException(
                $"ObservedEvidence '{evidence.ObservationId}' is invalid: {string.Join("; ", errors)}",
                nameof(evidence));
        }

        lock (_gate)
        {
            if (_byId.TryGetValue(evidence.ObservationId, out var existing))
            {
                if (!existing.ContentEquals(evidence))
                {
                    throw new InvalidOperationException(
                        $"ObservationId '{evidence.ObservationId}' was already appended with "
                        + "different content; the store is append-only and cannot overwrite.");
                }
                return Task.FromResult(existing);
            }

            _byId.Add(evidence.ObservationId, evidence);
            _ordered.Add(evidence);
            return Task.FromResult(evidence);
        }
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<ObservedEvidence>> QueryAsync(
        ObservationQuery query, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(query);
        ct.ThrowIfCancellationRequested();

        List<ObservedEvidence> snapshot;
        lock (_gate)
        {
            snapshot = _ordered.ToList();
        }

        IEnumerable<ObservedEvidence> results = snapshot;
        if (query.SubjectRef is not null)
            results = results.Where(e => string.Equals(e.SubjectRef, query.SubjectRef, StringComparison.Ordinal));
        if (query.ObserverId is not null)
            results = results.Where(e => string.Equals(e.ObserverId, query.ObserverId, StringComparison.Ordinal));
        if (query.Kind is { } kind)
            results = results.Where(e => e.Kind == kind);
        if (query.ProvenanceClass is { } provenance)
            results = results.Where(e => e.ProvenanceClass == provenance);
        if (query.FromCapturedUtc is { } from)
            results = results.Where(e => e.CapturedAtUtc >= from);
        if (query.ToCapturedUtc is { } to)
            results = results.Where(e => e.CapturedAtUtc <= to);

        IReadOnlyList<ObservedEvidence> ordered = results
            .OrderBy(e => e.CapturedAtUtc)
            .ThenBy(e => e.ReceivedAtUtc)
            .ToList();
        return Task.FromResult(ordered);
    }
}
