using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Host.Workers;

/// <summary>
/// Background worker that monitors verification run status and emits telemetry.
/// </summary>
public sealed class VerificationMonitorWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<VerificationMonitorWorker> _logger;
    private static readonly TimeSpan Interval = TimeSpan.FromMinutes(5);

    public VerificationMonitorWorker(
        IServiceProvider serviceProvider,
        ILogger<VerificationMonitorWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("VerificationMonitorWorker started");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                using var scope = _serviceProvider.CreateScope();
                var runRepo = scope.ServiceProvider.GetRequiredService<IVerificationRunRepository>();

                var latestRun = await runRepo.GetLatestAsync(stoppingToken);
                if (latestRun is not null)
                {
                    _logger.LogInformation(
                        "Verification Monitor: Latest run {RunId}, Status={Status}, FinalState={FinalState}, Passed={Passed}/{Total}",
                        latestRun.Id, latestRun.Status, latestRun.FinalState,
                        latestRun.PassedSections, latestRun.TotalSections);
                }
                else
                {
                    _logger.LogDebug("Verification Monitor: No verification runs found");
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogWarning(ex, "VerificationMonitorWorker encountered an error during monitoring cycle");
            }

            await Task.Delay(Interval, stoppingToken);
        }

        _logger.LogInformation("VerificationMonitorWorker stopped");
    }
}
