using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace OmniView.Core.Services;

/// <summary>
/// Background service that performs universal visibility backfill on startup.
/// Configurable via UniversalVisibility:BackfillOnStartup setting.
/// </summary>
public sealed class UniversalVisibilityBackfillService : BackgroundService
{
    private readonly IUniversalTransactionVisibilityService _visibilityService;
    private readonly UniversalVisibilityOptions _options;
    private readonly ILogger<UniversalVisibilityBackfillService>? _logger;

    public UniversalVisibilityBackfillService(
        IUniversalTransactionVisibilityService visibilityService,
        IOptions<UniversalVisibilityOptions> options,
        ILogger<UniversalVisibilityBackfillService>? logger = null)
    {
        _visibilityService = visibilityService;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_options.Enabled)
        {
            _logger?.LogInformation("UniversalVisibilityBackfillService is disabled via configuration");
            return;
        }

        if (!_options.BackfillOnStartup)
        {
            _logger?.LogInformation("UniversalVisibilityBackfillService backfill on startup is disabled");
            return;
        }

        _logger?.LogInformation(
            "UniversalVisibilityBackfillService starting backfill. BatchSize: {BatchSize}, DelayBetweenBatchesMs: {Delay}",
            _options.BatchSize, _options.DelayBetweenBatchesMs);

        try
        {
            // Wait a short delay to allow other services to initialize
            await Task.Delay(TimeSpan.FromSeconds(5), stoppingToken);

            var summary = await _visibilityService.IngestAllTransactionsAsync(stoppingToken);

            _logger?.LogInformation(
                "UniversalVisibilityBackfillService completed. Processed: {Total}, New: {New}, Updated: {Updated}, KRPT Events: {Krpt}, Errors: {Errors}",
                summary.TotalProcessed, summary.NewRecords, summary.UpdatedRecords, summary.KrptEventsRaised, summary.Errors);
        }
        catch (OperationCanceledException)
        {
            _logger?.LogInformation("UniversalVisibilityBackfillService was cancelled");
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "UniversalVisibilityBackfillService encountered an error during backfill");
        }
    }
}
