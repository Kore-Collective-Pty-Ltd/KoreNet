using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

/// <summary>
/// Interface for KRPT event ingestion storage.
/// Designed to be easily swappable from in-memory to SQL/Cosmos.
/// </summary>
public interface IKrptIngestStore
{
    /// <summary>
    /// Adds a KRPT event to the store.
    /// </summary>
    Task AddAsync(KrptEvent evt, CancellationToken ct = default);

    /// <summary>
    /// Gets the most recent KRPT events, ordered by RaisedAtUtc descending.
    /// </summary>
    Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take, CancellationToken ct = default);
}
