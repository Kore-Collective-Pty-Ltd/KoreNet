using Common.Fabric.ULL;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Workers;

public sealed class PerpetualAccountSyncWorker : BackgroundService
{
    private readonly IServiceProvider _services;
    private readonly ILogger<PerpetualAccountSyncWorker> _logger;
    private readonly TimeSpan _interval;

    public PerpetualAccountSyncWorker(
        IServiceProvider services,
        ILogger<PerpetualAccountSyncWorker> logger,
        IConfiguration configuration)
    {
        _services = services;
        _logger = logger;
        var seconds = configuration.GetValue<int>("ULL:AccountSync:IntervalSeconds", 30);
        _interval = TimeSpan.FromSeconds(seconds);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation(
            "PerpetualAccountSyncWorker starting — interval {IntervalSeconds}s",
            _interval.TotalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                using var scope = _services.CreateScope();
                var ull = scope.ServiceProvider.GetRequiredService<IUniversalLiquidityLedgerService>();
                var result = await ull.SyncAllAccountsAsync(stoppingToken);
                _logger.LogInformation(
                    "PerpetualAccountSyncWorker: sync completed — {Result}",
                    result);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PerpetualAccountSyncWorker: sync iteration failed");
            }

            await Task.Delay(_interval, stoppingToken);
        }

        _logger.LogInformation("PerpetualAccountSyncWorker stopped");
    }
}
