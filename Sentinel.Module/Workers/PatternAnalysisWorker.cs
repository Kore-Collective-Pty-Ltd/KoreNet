using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Services;

namespace Sentinel.Module.Workers;

/// <summary>
/// Background worker that updates pattern statistics periodically.
/// INTERNAL ONLY - Transcendental readiness component.
/// </summary>
public class PatternAnalysisWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<PatternAnalysisWorker> _logger;
    private readonly TimeSpan _analysisInterval = TimeSpan.FromMinutes(5);

    public PatternAnalysisWorker(
        IServiceProvider serviceProvider,
        ILogger<PatternAnalysisWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Pattern Analysis Worker starting (INTERNAL ONLY)");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await UpdatePatternStatisticsAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during pattern analysis cycle");
            }

            await Task.Delay(_analysisInterval, stoppingToken);
        }

        _logger.LogInformation("Pattern Analysis Worker stopping");
    }

    private async Task UpdatePatternStatisticsAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var transcendentalService = scope.ServiceProvider.GetRequiredService<ITranscendentalService>();

        _logger.LogDebug("Starting pattern statistics update cycle");

        await transcendentalService.UpdatePatternStatisticsAsync(cancellationToken);

        // Check for flagged patterns
        var flaggedPatterns = await transcendentalService.GetFlaggedPatternsAsync(cancellationToken);
        if (flaggedPatterns.Count > 0)
        {
            _logger.LogWarning(
                "Found {Count} flagged patterns requiring attention (INTERNAL)",
                flaggedPatterns.Count);
        }

        _logger.LogDebug("Completed pattern statistics update cycle");
    }
}
