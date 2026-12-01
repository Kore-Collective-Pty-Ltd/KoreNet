namespace KoreNet.API.Services.Wise;

/// <summary>
/// Drains durably-stored Wise webhook receipts off the request thread. A receipt
/// whose processing throws is released for retry and marked FAILED after
/// <see cref="MaxAttempts"/> attempts.
/// </summary>
public sealed class WiseWebhookProcessingWorker : BackgroundService
{
    public const int MaxAttempts = 10;
    private static readonly TimeSpan StaleClaim = TimeSpan.FromMinutes(5);

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<WiseWebhookProcessingWorker> _logger;
    private readonly TimeSpan _interval;

    public WiseWebhookProcessingWorker(IServiceScopeFactory scopeFactory, ILogger<WiseWebhookProcessingWorker> logger, IConfiguration configuration)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
        _interval = TimeSpan.FromSeconds(Math.Max(1, configuration.GetValue("Wise:WebhookWorker:IntervalSeconds", 5)));
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await DrainOnceAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Wise webhook receipt drain failed; receipts stay stored for the next pass");
            }

            await Task.Delay(_interval, stoppingToken).ContinueWith(_ => { }, CancellationToken.None);
        }
    }

    public async Task<int> DrainOnceAsync(CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var store = scope.ServiceProvider.GetRequiredService<IWiseWebhookReceiptStore>();
        var service = scope.ServiceProvider.GetRequiredService<KoreNet.API.Services.IWiseWebhookService>();

        var batch = await store.ClaimPendingAsync(20, StaleClaim, ct);
        foreach (var receipt in batch)
        {
            try
            {
                await service.ProcessReceiptAsync(receipt, ct);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "Wise webhook receipt {ReceiptId} processing failed; released for retry", receipt.Id);
                await store.ReleaseAsync(receipt.Id, $"PROCESSING_ERROR:{ex.GetType().Name}", MaxAttempts, ct);
            }
        }
        return batch.Count;
    }
}
