using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Services;

namespace Sentinel.Module.Workers;

/// <summary>
/// Background worker that evaluates SLA breaches every 60 seconds.
/// Creates TIMEOUT_BREACH evidence and escalates when evidence is missing.
/// </summary>
public class SlaEvaluatorWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<SlaEvaluatorWorker> _logger;
    private readonly TimeSpan _evaluationInterval = TimeSpan.FromSeconds(60);

    public SlaEvaluatorWorker(
        IServiceProvider serviceProvider,
        ILogger<SlaEvaluatorWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("SLA Evaluator Worker starting");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await EvaluateSlaBreachesAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during SLA evaluation cycle");
            }

            await Task.Delay(_evaluationInterval, stoppingToken);
        }

        _logger.LogInformation("SLA Evaluator Worker stopping");
    }

    private async Task EvaluateSlaBreachesAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var slaEngine = scope.ServiceProvider.GetRequiredService<ISlaEngine>();
        var escalationEngine = scope.ServiceProvider.GetRequiredService<IEscalationEngine>();

        _logger.LogDebug("Starting SLA breach evaluation cycle");

        var breaches = await slaEngine.CheckForSlaBreachesAsync(cancellationToken);

        if (breaches.Count > 0)
        {
            _logger.LogWarning("Found {Count} SLA breaches", breaches.Count);

            foreach (var breach in breaches)
            {
                try
                {
                    // Escalate the transaction
                    var result = await escalationEngine.EscalateToNextTierAsync(
                        breach.TransactionId,
                        $"SLA breach: {breach.MissedEvidenceType} overdue by {breach.OverdueSeconds}s",
                        cancellationToken);

                    if (result.Success)
                    {
                        _logger.LogInformation(
                            "Escalated transaction {TransactionId} to tier {Tier} due to SLA breach",
                            breach.TransactionId, result.NewTier);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "Failed to escalate transaction {TransactionId} for SLA breach",
                        breach.TransactionId);
                }
            }
        }

        _logger.LogDebug("Completed SLA breach evaluation cycle");
    }
}
