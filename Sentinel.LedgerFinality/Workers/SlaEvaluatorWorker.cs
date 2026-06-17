using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Services;

namespace Sentinel.LedgerFinality.Workers;

/// <summary>
/// Background worker that evaluates SLA deadlines and processes breached entries.
/// Runs on a configurable interval (default: 60 seconds).
/// This worker cannot be paused by humans - it executes automatically.
/// </summary>
public class SlaEvaluatorWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<SlaEvaluatorWorker> _logger;
    private readonly TimeSpan _evaluationInterval;

    public SlaEvaluatorWorker(
        IServiceProvider serviceProvider,
        ILogger<SlaEvaluatorWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
        _evaluationInterval = TimeSpan.FromSeconds(60); // Check every 60 seconds
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("SLA Evaluator Worker started. Evaluation interval: {Interval}s", _evaluationInterval.TotalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await EvaluateSlaDeadlinesAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during SLA evaluation cycle");
            }

            await Task.Delay(_evaluationInterval, stoppingToken);
        }

        _logger.LogInformation("SLA Evaluator Worker stopped");
    }

    private async Task EvaluateSlaDeadlinesAsync(CancellationToken stoppingToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var hardSlaClockService = scope.ServiceProvider.GetRequiredService<IHardSlaClockService>();
        var postingAttestationService = scope.ServiceProvider.GetRequiredService<IPostingAttestationService>();
        var spendabilityAssertionService = scope.ServiceProvider.GetRequiredService<ISpendabilityAssertionService>();

        _logger.LogDebug("Starting SLA evaluation cycle");

        // Process breached Hard SLA Clock entries
        await hardSlaClockService.ProcessBreachedEntriesAsync();

        // Process overdue posting attestations
        await postingAttestationService.ProcessOverdueAttestationsAsync();

        // Process pending spendability tests that have timed out
        await spendabilityAssertionService.ProcessPendingTestsAsync();

        _logger.LogDebug("Completed SLA evaluation cycle");
    }
}
