using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Host.Workers;

/// <summary>
/// Background worker for continuous readiness monitoring.
/// Executes periodic readiness assessments at a configurable interval.
/// </summary>
public sealed class ReadinessMonitorWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<ReadinessMonitorWorker> _logger;
    private readonly TimeSpan _interval = TimeSpan.FromMinutes(30);

    public ReadinessMonitorWorker(
        IServiceScopeFactory scopeFactory,
        ILogger<ReadinessMonitorWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("ReadinessMonitorWorker started. Interval: {Interval}", _interval);

        // Wait for application startup
        await Task.Delay(TimeSpan.FromSeconds(30), stoppingToken);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                _logger.LogInformation("Starting scheduled readiness assessment");

                using var scope = _scopeFactory.CreateScope();
                var orchestrator = scope.ServiceProvider.GetRequiredService<IReadinessOrchestrator>();

                var tenantId = Guid.Parse("00000000-0000-0000-0000-000000000001"); // System tenant
                var label = $"Scheduled-{DateTime.UtcNow:yyyyMMddHHmmss}";

                var run = await orchestrator.ExecuteFullAssessmentAsync(tenantId, label, stoppingToken);

                _logger.LogInformation(
                    "Scheduled readiness assessment complete: Classification={Classification}, Score={Score}, Blockers={Blockers}",
                    run.OverallClassification, run.ReadinessScore, run.BlockerCount);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Scheduled readiness assessment failed");
            }

            await Task.Delay(_interval, stoppingToken);
        }

        _logger.LogInformation("ReadinessMonitorWorker stopped");
    }
}
