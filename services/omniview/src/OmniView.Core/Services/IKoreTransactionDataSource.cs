using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Interface for accessing KoreNet transaction data from various sources.
/// Implementations can pull from Fabric.Data, external APIs, or other data stores.
/// </summary>
public interface IKoreTransactionDataSource
{
    /// <summary>
    /// Gets a transaction by its ID.
    /// </summary>
    /// <param name="transactionId">The transaction ID.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The transaction if found, null otherwise.</returns>
    Task<KoreTransaction?> GetByIdAsync(Guid transactionId, CancellationToken ct = default);

    /// <summary>
    /// Gets transactions by their IDs.
    /// </summary>
    /// <param name="transactionIds">The transaction IDs.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The transactions found.</returns>
    Task<IReadOnlyList<KoreTransaction>> GetByIdsAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default);

    /// <summary>
    /// Gets a page of transactions ordered by creation date descending.
    /// </summary>
    /// <param name="skip">Number of records to skip.</param>
    /// <param name="take">Number of records to take.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>A page of transactions.</returns>
    Task<IReadOnlyList<KoreTransaction>> GetPageAsync(int skip, int take, CancellationToken ct = default);

    /// <summary>
    /// Gets the total count of transactions.
    /// </summary>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Total transaction count.</returns>
    Task<int> GetCountAsync(CancellationToken ct = default);

    /// <summary>
    /// Streams all transactions in batches for efficient processing.
    /// </summary>
    /// <param name="batchSize">Size of each batch.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>An async enumerable of transaction batches.</returns>
    IAsyncEnumerable<IReadOnlyList<KoreTransaction>> StreamAllAsync(int batchSize, CancellationToken ct = default);
}
