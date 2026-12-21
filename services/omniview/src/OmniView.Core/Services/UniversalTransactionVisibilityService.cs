using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Configuration options for the Universal Transaction Visibility Service.
/// </summary>
public sealed class UniversalVisibilityOptions
{
    public const string SectionName = "UniversalVisibility";

    /// <summary>
    /// Whether the service is enabled.
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>
    /// Whether to run backfill on startup.
    /// </summary>
    public bool BackfillOnStartup { get; set; } = false;

    /// <summary>
    /// Batch size for processing transactions.
    /// </summary>
    public int BatchSize { get; set; } = 1000;

    /// <summary>
    /// Delay between batches in milliseconds.
    /// </summary>
    public int DelayBetweenBatchesMs { get; set; } = 100;

    /// <summary>
    /// Maximum number of results to include in summary.
    /// </summary>
    public int MaxResultsInSummary { get; set; } = 100;
}

/// <summary>
/// Implementation of the Universal Transaction Visibility Service.
/// Ingests all KoreNet transactions into OmniView and triggers the full anchoring pipeline.
/// </summary>
public sealed class UniversalTransactionVisibilityService : IUniversalTransactionVisibilityService
{
    private readonly IKoreTransactionDataSource _dataSource;
    private readonly IVisibilityService _visibilityService;
    private readonly IKoreTransactionToVisibilityMapper _mapper;
    private readonly IUniversalVisibilityKrptPublisher _krptPublisher;
    private readonly UniversalVisibilityOptions _options;
    private readonly ILogger<UniversalTransactionVisibilityService>? _logger;

    public UniversalTransactionVisibilityService(
        IKoreTransactionDataSource dataSource,
        IVisibilityService visibilityService,
        IKoreTransactionToVisibilityMapper mapper,
        IUniversalVisibilityKrptPublisher krptPublisher,
        IOptions<UniversalVisibilityOptions> options,
        ILogger<UniversalTransactionVisibilityService>? logger = null)
    {
        _dataSource = dataSource;
        _visibilityService = visibilityService;
        _mapper = mapper;
        _krptPublisher = krptPublisher;
        _options = options.Value;
        _logger = logger;

        _logger?.LogInformation(
            "UniversalTransactionVisibilityService initialized. Enabled: {Enabled}, BatchSize: {BatchSize}",
            _options.Enabled, _options.BatchSize);
    }

    public async Task<IngestionSummary> IngestAllTransactionsAsync(CancellationToken ct = default)
    {
        var summary = new IngestionSummary
        {
            StartedAtUtc = DateTime.UtcNow
        };

        if (!_options.Enabled)
        {
            _logger?.LogWarning("Universal visibility service is disabled. Skipping ingestion.");
            summary.CompletedAtUtc = DateTime.UtcNow;
            return summary;
        }

        _logger?.LogInformation("Starting full transaction ingestion with batch size {BatchSize}", _options.BatchSize);

        try
        {
            var totalCount = await _dataSource.GetCountAsync(ct);
            _logger?.LogInformation("Total transactions to process: {TotalCount}", totalCount);

            await foreach (var batch in _dataSource.StreamAllAsync(_options.BatchSize, ct))
            {
                foreach (var transaction in batch)
                {
                    var result = await ProcessTransactionAsync(transaction, ct);
                    UpdateSummary(summary, result);

                    if (ct.IsCancellationRequested)
                    {
                        _logger?.LogWarning("Ingestion cancelled after processing {Count} transactions", summary.TotalProcessed);
                        break;
                    }
                }

                if (_options.DelayBetweenBatchesMs > 0)
                {
                    await Task.Delay(_options.DelayBetweenBatchesMs, ct);
                }

                _logger?.LogDebug(
                    "Processed batch. Total: {Total}, New: {New}, Updated: {Updated}, Errors: {Errors}",
                    summary.TotalProcessed, summary.NewRecords, summary.UpdatedRecords, summary.Errors);
            }
        }
        catch (OperationCanceledException)
        {
            _logger?.LogWarning("Ingestion was cancelled");
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error during full transaction ingestion");
        }

        summary.CompletedAtUtc = DateTime.UtcNow;

        _logger?.LogInformation(
            "Full ingestion completed. Total: {Total}, New: {New}, Updated: {Updated}, KRPT: {Krpt}, Ledger: {Ledger}, Chain: {Chain}, Errors: {Errors}, Duration: {Duration}ms",
            summary.TotalProcessed, summary.NewRecords, summary.UpdatedRecords,
            summary.KrptEventsRaised, summary.LedgerAnchors, summary.KoreChainAnchors,
            summary.Errors, summary.DurationMs);

        return summary;
    }

    public async Task<TransactionIngestionResult> IngestTransactionAsync(Guid transactionId, CancellationToken ct = default)
    {
        var result = new TransactionIngestionResult { TransactionId = transactionId };

        if (!_options.Enabled)
        {
            result.Error = "Universal visibility service is disabled";
            return result;
        }

        try
        {
            var transaction = await _dataSource.GetByIdAsync(transactionId, ct);
            if (transaction == null)
            {
                result.Error = $"Transaction {transactionId} not found";
                return result;
            }

            return await ProcessTransactionAsync(transaction, ct);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error ingesting transaction {TransactionId}", transactionId);
            result.Error = ex.Message;
            return result;
        }
    }

    public async Task<IngestionSummary> IngestTransactionsAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default)
    {
        var summary = new IngestionSummary
        {
            StartedAtUtc = DateTime.UtcNow
        };

        if (!_options.Enabled)
        {
            _logger?.LogWarning("Universal visibility service is disabled. Skipping ingestion.");
            summary.CompletedAtUtc = DateTime.UtcNow;
            return summary;
        }

        var ids = transactionIds.ToList();
        _logger?.LogInformation("Starting batch ingestion of {Count} transactions", ids.Count);

        try
        {
            var transactions = await _dataSource.GetByIdsAsync(ids, ct);

            foreach (var transaction in transactions)
            {
                var result = await ProcessTransactionAsync(transaction, ct);
                UpdateSummary(summary, result);

                if (ct.IsCancellationRequested)
                {
                    break;
                }
            }

            // Log any IDs that weren't found
            var foundIds = transactions.Select(t => t.Id).ToHashSet();
            var missingIds = ids.Where(id => !foundIds.Contains(id)).ToList();
            if (missingIds.Count > 0)
            {
                _logger?.LogWarning("Could not find {Count} transactions: {Ids}",
                    missingIds.Count, string.Join(", ", missingIds.Take(10)));
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error during batch transaction ingestion");
        }

        summary.CompletedAtUtc = DateTime.UtcNow;

        _logger?.LogInformation(
            "Batch ingestion completed. Total: {Total}, New: {New}, Updated: {Updated}, Errors: {Errors}, Duration: {Duration}ms",
            summary.TotalProcessed, summary.NewRecords, summary.UpdatedRecords, summary.Errors, summary.DurationMs);

        return summary;
    }

    public async Task<KoreTransaction?> GetTransactionAsync(Guid transactionId, CancellationToken ct = default)
    {
        return await _dataSource.GetByIdAsync(transactionId, ct);
    }

    public async Task<IReadOnlyList<KoreTransaction>> GetTransactionsAsync(int skip, int take, CancellationToken ct = default)
    {
        return await _dataSource.GetPageAsync(skip, take, ct);
    }

    public async Task<int> GetTransactionCountAsync(CancellationToken ct = default)
    {
        return await _dataSource.GetCountAsync(ct);
    }

    private async Task<TransactionIngestionResult> ProcessTransactionAsync(KoreTransaction transaction, CancellationToken ct)
    {
        var result = new TransactionIngestionResult
        {
            TransactionId = transaction.Id
        };

        try
        {
            // 1. Map to VisibilityRecord
            var visibilityRecord = _mapper.Map(transaction);
            result.VisibilityRecordId = visibilityRecord.Id;

            // 2. Check if record exists (for determining new vs update)
            var existingRecords = await _visibilityService.GetRecentAsync(1000, ct);
            var existing = existingRecords.FirstOrDefault(r => r.Id == visibilityRecord.Id);
            result.IsNew = existing == null;

            // 3. Upsert into OmniView
            await _visibilityService.AddOrUpdateAsync(visibilityRecord, ct);

            // 4. Publish KRPT event and anchor to ledger/chain
            var krptResult = await _krptPublisher.PublishTransactionVisibilityAsync(transaction, visibilityRecord, ct);
            result.KrptPublished = krptResult.Published;
            result.LedgerAnchorRef = krptResult.LedgerRefId;
            result.KoreChainAnchored = krptResult.ChainAnchored;

            _logger?.LogDebug(
                "Processed transaction {TransactionId}. New: {IsNew}, KRPT: {Krpt}, Ledger: {Ledger}, Chain: {Chain}",
                transaction.Id, result.IsNew, result.KrptPublished, result.LedgerAnchorRef != null, result.KoreChainAnchored);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error processing transaction {TransactionId}", transaction.Id);
            result.Error = ex.Message;
        }

        return result;
    }

    private void UpdateSummary(IngestionSummary summary, TransactionIngestionResult result)
    {
        summary.TotalProcessed++;

        if (string.IsNullOrEmpty(result.Error))
        {
            if (result.IsNew)
            {
                summary.NewRecords++;
            }
            else
            {
                summary.UpdatedRecords++;
            }

            if (result.KrptPublished)
            {
                summary.KrptEventsRaised++;
            }

            if (!string.IsNullOrEmpty(result.LedgerAnchorRef))
            {
                summary.LedgerAnchors++;
            }

            if (result.KoreChainAnchored)
            {
                summary.KoreChainAnchors++;
            }
        }
        else
        {
            summary.Errors++;
        }

        // Add to results (limited)
        if (summary.Results.Count < _options.MaxResultsInSummary)
        {
            summary.Results.Add(result);
        }
    }
}
