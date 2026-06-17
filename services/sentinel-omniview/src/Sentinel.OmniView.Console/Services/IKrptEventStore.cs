using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

/// <summary>
/// Interface for KRPT event storage.
/// Provides abstraction for storing and retrieving KRPT events,
/// allowing for future database implementations.
/// </summary>
public interface IKrptEventStore
{
    /// <summary>
    /// Adds a new KRPT event to the store.
    /// </summary>
    /// <param name="evt">The KRPT event to store.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The stored event with any server-assigned fields populated.</returns>
    Task<KrptEvent> AddAsync(KrptEvent evt, CancellationToken ct = default);

    /// <summary>
    /// Retrieves the most recent KRPT events.
    /// </summary>
    /// <param name="take">Maximum number of events to return (default 100).</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>List of recent events, ordered by RaisedAtUtc descending.</returns>
    Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take = 100, CancellationToken ct = default);

    /// <summary>
    /// Gets the total count of stored events.
    /// </summary>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Total number of events in the store.</returns>
    Task<int> GetCountAsync(CancellationToken ct = default);
}
