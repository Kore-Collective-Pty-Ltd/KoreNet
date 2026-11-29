// InMemoryBankEngagementStore.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// In-memory engagement store for tests and development; production uses an IBankEngagementStore
// backed by durable persistence.

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;

namespace Common.Fabric.BankAcceptance.Services;

/// <summary>
/// Thread-safe in-memory <see cref="IBankEngagementStore"/> for tests and development.
/// Save is an upsert keyed on <see cref="BankEngagement.EngagementId"/>.
/// </summary>
public sealed class InMemoryBankEngagementStore : IBankEngagementStore
{
    private readonly ConcurrentDictionary<string, BankEngagement> _engagements =
        new(StringComparer.Ordinal);

    /// <inheritdoc />
    public Task<BankEngagement?> GetAsync(string engagementId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(engagementId);
        _engagements.TryGetValue(engagementId, out var engagement);
        return Task.FromResult(engagement);
    }

    /// <inheritdoc />
    public Task SaveAsync(BankEngagement engagement, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(engagement);
        _engagements[engagement.EngagementId] = engagement;
        return Task.CompletedTask;
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<BankEngagement>> ListByStateAsync(AcceptanceLifecycleState state, CancellationToken ct = default)
    {
        IReadOnlyList<BankEngagement> result = _engagements.Values
            .Where(e => e.CurrentState == state)
            .OrderBy(e => e.EngagementId, StringComparer.Ordinal)
            .ToList();
        return Task.FromResult(result);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<BankEngagement>> ListByInstitutionAsync(string institutionId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(institutionId);
        IReadOnlyList<BankEngagement> result = _engagements.Values
            .Where(e => string.Equals(e.InstitutionId, institutionId, StringComparison.OrdinalIgnoreCase))
            .OrderBy(e => e.EngagementId, StringComparer.Ordinal)
            .ToList();
        return Task.FromResult(result);
    }
}
