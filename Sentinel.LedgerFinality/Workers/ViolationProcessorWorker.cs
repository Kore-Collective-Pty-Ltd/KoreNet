using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Services;

namespace Sentinel.LedgerFinality.Workers;

/// <summary>
/// Background worker that processes pending violations and triggers auto-execution.
/// Runs on a configurable interval (default: 30 seconds).
/// No approval required - Sentinel executes automatically.
/// </summary>
public class ViolationProcessorWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<ViolationProcessorWorker> _logger;
    private readonly TimeSpan _processingInterval;

    public ViolationProcessorWorker(
        IServiceProvider serviceProvider,
        ILogger<ViolationProcessorWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
        _processingInterval = TimeSpan.FromSeconds(30); // Process every 30 seconds
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Violation Processor Worker started. Processing interval: {Interval}s", _processingInterval.TotalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ProcessViolationsAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during violation processing cycle");
            }

            await Task.Delay(_processingInterval, stoppingToken);
        }

        _logger.LogInformation("Violation Processor Worker stopped");
    }

    private async Task ProcessViolationsAsync(CancellationToken stoppingToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var autoExecutionService = scope.ServiceProvider.GetRequiredService<ISentinelAutoExecutionService>();

        _logger.LogDebug("Starting violation processing cycle");

        // Process all pending violations - NO APPROVAL REQUIRED
        await autoExecutionService.ProcessAllPendingViolationsAsync();

        _logger.LogDebug("Completed violation processing cycle");
    }
}
