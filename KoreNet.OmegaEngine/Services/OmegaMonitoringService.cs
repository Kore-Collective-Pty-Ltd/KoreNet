using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Services;

/// <summary>
/// Background service that continuously runs omega layer evaluations and triggers
/// system interventions when sovereign invariants are violated.
/// </summary>
public sealed class OmegaMonitoringService : BackgroundService
{
    private readonly IEnumerable<IOmegaLayer> _omegaLayers;
    private readonly ISystemIntervention _intervention;
    private readonly IGovernanceAuditPersistence _auditPersistence;
    private readonly ILogger<OmegaMonitoringService> _logger;
    private static readonly TimeSpan MonitoringInterval = TimeSpan.FromSeconds(30);

    public OmegaMonitoringService(
        IEnumerable<IOmegaLayer> omegaLayers,
        ISystemIntervention intervention,
        IGovernanceAuditPersistence auditPersistence,
        ILogger<OmegaMonitoringService> logger)
    {
        _omegaLayers = omegaLayers;
        _intervention = intervention;
        _auditPersistence = auditPersistence;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Omega monitoring service started");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RunMonitoringCycleAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Omega monitoring cycle failed — will retry after interval");
            }

            try
            {
                await Task.Delay(MonitoringInterval, stoppingToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
        }

        _logger.LogInformation("Omega monitoring service stopped");
    }

    private async Task RunMonitoringCycleAsync(CancellationToken ct)
    {
        // Build a system-level monitoring context
        var monitorContext = new TransactionContext
        {
            TransactionId = $"monitor-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}",
            CorrelationId = Guid.NewGuid().ToString("N"),
            OperationType = "SystemMonitoring",
            Currency = "USD",
            Amount = 0m,
            InitiatedAtUtc = DateTimeOffset.UtcNow,
            ActorServiceId = "KoreNet.OmegaMonitoring",
            Channel = "SystemMonitor",
            SourceSystem = "OmegaMonitoringService"
        };

        foreach (var layer in _omegaLayers.OrderBy(l => l.Order))
        {
            try
            {
                var evaluation = await layer.EvaluateAsync(monitorContext, ct);

                if (evaluation.Status == LayerEvaluationStatus.HardReject)
                {
                    _logger.LogCritical(
                        "Omega monitoring ALERT: {Layer} returned HardReject — {ReasonCode}: {Reason}",
                        layer.Name, evaluation.ReasonCode, evaluation.ReasonDescription);

                    // Trigger intervention based on severity
                    if (evaluation.Severity == GovernanceSeverity.Sovereign)
                    {
                        await _intervention.EscalateToSentinelAsync(
                            $"Sovereign violation in {layer.Name}: {evaluation.ReasonDescription}",
                            monitorContext.CorrelationId, ct);

                        await _intervention.SuspendTransactionPipelineAsync(
                            $"Sovereign violation detected by {layer.Name}",
                            monitorContext.CorrelationId, ct);
                    }
                    else
                    {
                        await _intervention.EscalateToSentinelAsync(
                            $"Critical violation in {layer.Name}: {evaluation.ReasonDescription}",
                            monitorContext.CorrelationId, ct);
                    }
                }
                else if (evaluation.Status == LayerEvaluationStatus.Fail)
                {
                    _logger.LogWarning(
                        "Omega monitoring WARNING: {Layer} returned Fail — {ReasonCode}: {Reason}",
                        layer.Name, evaluation.ReasonCode, evaluation.ReasonDescription);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Omega monitoring layer {Layer} threw exception", layer.Name);
            }
        }
    }
}
