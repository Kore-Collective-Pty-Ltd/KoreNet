using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Host.Workers;

/// <summary>
/// Background worker that monitors Genesis execution status and emits telemetry.
/// </summary>
public sealed class GenesisMonitorWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<GenesisMonitorWorker> _logger;
    private static readonly TimeSpan Interval = TimeSpan.FromMinutes(5);

    public GenesisMonitorWorker(
        IServiceProvider serviceProvider,
        ILogger<GenesisMonitorWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("GenesisMonitorWorker started");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                using var scope = _serviceProvider.CreateScope();
                var runRepo = scope.ServiceProvider.GetRequiredService<IGenesisRunRepository>();

                var latestRun = await runRepo.GetLatestAsync(stoppingToken);
                if (latestRun is not null)
                {
                    _logger.LogInformation(
                        "Genesis Monitor: Latest run {RunId}, Status={Status}, Completed={Completed}/{Total}",
                        latestRun.Id, latestRun.Status, latestRun.CompletedSections, latestRun.TotalSections);
                }
                else
                {
                    _logger.LogDebug("Genesis Monitor: No Genesis runs found");
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogWarning(ex, "GenesisMonitorWorker encountered an error during monitoring cycle");
            }

            await Task.Delay(Interval, stoppingToken);
        }

        _logger.LogInformation("GenesisMonitorWorker stopped");
    }
}
