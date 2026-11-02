using System.Collections.Concurrent;

namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §6 one remediation attempt against a catalogue entry. The complete history
/// is the point: what was tried, by whom, when, and what it produced — so the
/// same unsuccessful repair is never silently repeated.
/// </summary>
public sealed record OmegaRemediationAction(
    string ActionId,
    string CatalogueId,
    string Action,
    string Actor,
    string Outcome,             // "succeeded" | "failed" | "in_progress" | "rolled_back"
    string? Detail,
    DateTimeOffset RecordedAt);

/// <summary>Append-only remediation action log.</summary>
public interface IRemediationActionStore
{
    string PersistenceMode { get; }
    Task SaveAsync(OmegaRemediationAction action, CancellationToken cancellationToken = default);
    /// <summary>All actions for an entry, oldest first.</summary>
    Task<IReadOnlyList<OmegaRemediationAction>> GetHistoryAsync(string catalogueId, CancellationToken cancellationToken = default);
    /// <summary>Latest action per catalogue entry.</summary>
    Task<IReadOnlyDictionary<string, OmegaRemediationAction>> GetLatestAsync(CancellationToken cancellationToken = default);
}

/// <summary>Process-lifetime remediation log for development and tests.</summary>
public sealed class InMemoryRemediationActionStore : IRemediationActionStore
{
    private readonly ConcurrentBag<OmegaRemediationAction> _actions = new();

    public string PersistenceMode => "memory-session";

    public Task SaveAsync(OmegaRemediationAction action, CancellationToken cancellationToken = default)
    {
        _actions.Add(action);
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<OmegaRemediationAction>> GetHistoryAsync(
        string catalogueId, CancellationToken cancellationToken = default) =>
        Task.FromResult<IReadOnlyList<OmegaRemediationAction>>(
            _actions.Where(a => a.CatalogueId == catalogueId).OrderBy(a => a.RecordedAt).ToList());

    public Task<IReadOnlyDictionary<string, OmegaRemediationAction>> GetLatestAsync(
        CancellationToken cancellationToken = default) =>
        Task.FromResult<IReadOnlyDictionary<string, OmegaRemediationAction>>(
            _actions.GroupBy(a => a.CatalogueId, StringComparer.Ordinal)
                .ToDictionary(g => g.Key, g => g.OrderBy(a => a.RecordedAt).Last(), StringComparer.Ordinal));
}
