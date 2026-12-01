namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// Durable store for submitted end-state evidence. Implementations declare
/// their <see cref="PersistenceMode"/> so a report consumer can always tell
/// session memory from a durable record — evidence persistence is part of the
/// evidence itself.
/// </summary>
public interface IEndStateEvidenceStore
{
    /// <summary>e.g. "mssql:omega_endstate" or "memory-session".</summary>
    string PersistenceMode { get; }

    /// <summary>All evidence on record, keyed by catalogue id. Latest submission per entry.</summary>
    Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> LoadAsync(CancellationToken cancellationToken = default);

    /// <summary>Upserts the evidence for <paramref name="evidence"/>.CatalogueId.</summary>
    Task SaveAsync(OmegaEndStateEvidence evidence, CancellationToken cancellationToken = default);
}

/// <summary>
/// Process-lifetime store for development and tests. Honest about its mode —
/// nothing written here survives a restart and <see cref="PersistenceMode"/>
/// says so.
/// </summary>
public sealed class InMemoryEndStateEvidenceStore : IEndStateEvidenceStore
{
    private readonly System.Collections.Concurrent.ConcurrentDictionary<string, OmegaEndStateEvidence> _items =
        new(StringComparer.Ordinal);

    public string PersistenceMode => "memory-session";

    public Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> LoadAsync(
        CancellationToken cancellationToken = default) =>
        Task.FromResult<IReadOnlyDictionary<string, OmegaEndStateEvidence>>(
            _items.ToDictionary(kv => kv.Key, kv => kv.Value, StringComparer.Ordinal));

    public Task SaveAsync(OmegaEndStateEvidence evidence, CancellationToken cancellationToken = default)
    {
        _items[evidence.CatalogueId] = evidence;
        return Task.CompletedTask;
    }
}
