using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Result of a transaction visibility ingestion operation.
/// </summary>
public sealed class TransactionIngestionResult
{
    /// <summary>
    /// Transaction ID that was processed.
    /// </summary>
    public Guid TransactionId { get; set; }

    /// <summary>
    /// Visibility record ID created or updated.
    /// </summary>
    public Guid VisibilityRecordId { get; set; }

    /// <summary>
    /// Whether this was a new record or an update.
    /// </summary>
    public bool IsNew { get; set; }

    /// <summary>
    /// Whether KRPT event was published successfully.
    /// </summary>
    public bool KrptPublished { get; set; }

    /// <summary>
    /// KoreLedger anchor reference ID if anchored.
    /// </summary>
    public string? LedgerAnchorRef { get; set; }

    /// <summary>
    /// Whether KoreChain anchor was successful.
    /// </summary>
    public bool KoreChainAnchored { get; set; }

    /// <summary>
    /// Error message if any step failed.
    /// </summary>
    public string? Error { get; set; }
}

/// <summary>
/// Summary of a batch ingestion operation.
/// </summary>
public sealed class IngestionSummary
{
    /// <summary>
    /// Total number of transactions processed.
    /// </summary>
    public int TotalProcessed { get; set; }

    /// <summary>
    /// Number of new visibility records created.
    /// </summary>
    public int NewRecords { get; set; }

    /// <summary>
    /// Number of existing records updated.
    /// </summary>
    public int UpdatedRecords { get; set; }

    /// <summary>
    /// Number of KRPT events raised.
    /// </summary>
    public int KrptEventsRaised { get; set; }

    /// <summary>
    /// Number of successful ledger anchors.
    /// </summary>
    public int LedgerAnchors { get; set; }

    /// <summary>
    /// Number of successful KoreChain anchors.
    /// </summary>
    public int KoreChainAnchors { get; set; }

    /// <summary>
    /// Number of errors encountered.
    /// </summary>
    public int Errors { get; set; }

    /// <summary>
    /// Start time of the ingestion.
    /// </summary>
    public DateTime StartedAtUtc { get; set; }

    /// <summary>
    /// End time of the ingestion.
    /// </summary>
    public DateTime CompletedAtUtc { get; set; }

    /// <summary>
    /// Duration of the ingestion in milliseconds.
    /// </summary>
    public long DurationMs => (long)(CompletedAtUtc - StartedAtUtc).TotalMilliseconds;

    /// <summary>
    /// Individual results for each transaction (limited to first 100 for large batches).
    /// </summary>
    public List<TransactionIngestionResult> Results { get; set; } = new();
}

/// <summary>
/// Interface for the Universal Transaction Visibility Service.
/// Responsible for ingesting all KoreNet transactions into OmniView
/// and triggering the full anchoring pipeline (KRPT, KoreLedger, KoreChain).
/// </summary>
public interface IUniversalTransactionVisibilityService
{
    /// <summary>
    /// Ingests ALL KoreNet transactions into OmniView with no filters.
    /// Uses pagination to avoid memory issues with large datasets.
    /// </summary>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Summary of the ingestion operation.</returns>
    Task<IngestionSummary> IngestAllTransactionsAsync(CancellationToken ct = default);

    /// <summary>
    /// Ingests a single transaction by ID.
    /// </summary>
    /// <param name="transactionId">The transaction ID to ingest.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Result of the ingestion operation.</returns>
    Task<TransactionIngestionResult> IngestTransactionAsync(Guid transactionId, CancellationToken ct = default);

    /// <summary>
    /// Ingests multiple transactions by their IDs.
    /// </summary>
    /// <param name="transactionIds">The transaction IDs to ingest.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Summary of the ingestion operation.</returns>
    Task<IngestionSummary> IngestTransactionsAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default);

    /// <summary>
    /// Gets a KoreTransaction by ID from the underlying data source.
    /// </summary>
    /// <param name="transactionId">The transaction ID.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The transaction if found, null otherwise.</returns>
    Task<KoreTransaction?> GetTransactionAsync(Guid transactionId, CancellationToken ct = default);

    /// <summary>
    /// Gets all KoreTransactions with pagination.
    /// </summary>
    /// <param name="skip">Number of records to skip.</param>
    /// <param name="take">Number of records to take.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>A page of transactions.</returns>
    Task<IReadOnlyList<KoreTransaction>> GetTransactionsAsync(int skip, int take, CancellationToken ct = default);

    /// <summary>
    /// Gets the total count of transactions in the system.
    /// </summary>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Total transaction count.</returns>
    Task<int> GetTransactionCountAsync(CancellationToken ct = default);
}
