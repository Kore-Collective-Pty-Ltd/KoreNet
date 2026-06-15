using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Services;

namespace Sentinel.Module.Workers;

/// <summary>
/// Background worker that processes pending escalation tasks.
/// Generates incident packs and handles escalation workflows.
/// </summary>
public class EscalationProcessorWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<EscalationProcessorWorker> _logger;
    private readonly TimeSpan _processingInterval = TimeSpan.FromSeconds(30);

    public EscalationProcessorWorker(
        IServiceProvider serviceProvider,
        ILogger<EscalationProcessorWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Escalation Processor Worker starting");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ProcessEscalationTasksAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during escalation processing cycle");
            }

            await Task.Delay(_processingInterval, stoppingToken);
        }

        _logger.LogInformation("Escalation Processor Worker stopping");
    }

    private async Task ProcessEscalationTasksAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var escalationEngine = scope.ServiceProvider.GetRequiredService<IEscalationEngine>();

        _logger.LogDebug("Starting escalation task processing cycle");

        var results = await escalationEngine.ProcessPendingTasksAsync(cancellationToken);

        if (results.Count > 0)
        {
            var successful = results.Count(r => r.Success);
            var failed = results.Count(r => !r.Success);

            _logger.LogInformation(
                "Processed {Total} escalation tasks: {Successful} successful, {Failed} failed",
                results.Count, successful, failed);
        }

        _logger.LogDebug("Completed escalation task processing cycle");
    }
}
