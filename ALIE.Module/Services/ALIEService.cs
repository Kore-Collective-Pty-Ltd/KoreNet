using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class ALIEService : IALIEService
{
    private readonly ILogger<ALIEService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILiquidityTelemetryService _telemetry;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly ILiquidityOptimizationService _optimization;
    private readonly IInterventionEngineService _intervention;
    private readonly ICrossAssetIntelligenceService _crossAsset;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly ILiquidityStrategyService _strategy;
    private readonly ISovereignAwarenessService _sovereign;
    private readonly ILiquidityReportingService _reporting;
    private readonly IDecisionSafetyService _safety;

    public ALIEService(
        ILogger<ALIEService> logger,
        IAuditTrail auditTrail,
        ILiquidityTelemetryService telemetry,
        IPredictiveLiquidityService predictive,
        ILiquidityOptimizationService optimization,
        IInterventionEngineService intervention,
        ICrossAssetIntelligenceService crossAsset,
        IRailIntelligenceService railIntelligence,
        ILiquidityStrategyService strategy,
        ISovereignAwarenessService sovereign,
        ILiquidityReportingService reporting,
        IDecisionSafetyService safety)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _telemetry = telemetry;
        _predictive = predictive;
        _optimization = optimization;
        _intervention = intervention;
        _crossAsset = crossAsset;
        _railIntelligence = railIntelligence;
        _strategy = strategy;
        _sovereign = sovereign;
        _reporting = reporting;
        _safety = safety;
    }

    public async Task<ALIEHealthStatus> GetHealthAsync(CancellationToken ct = default)
    {
        var activeStrategies = await _strategy.GetActiveStrategiesAsync(ct);
        var activeActions = await _intervention.GetActiveActionsAsync(ct);
        var rails = await _railIntelligence.GetAllRailMetricsAsync(ct);

        var status = new ALIEHealthStatus
        {
            IsHealthy = true,
            Version = "777777.7.7",
            Module = "ALIE",
            ActiveInterventions = activeActions.Count,
            ActiveStrategies = activeStrategies.Count,
            MonitoredRails = rails.Count
        };

        await _auditTrail.LogAsync("ALIE.HealthCheck", new
        {
            isHealthy = status.IsHealthy,
            version = status.Version,
            activeInterventions = status.ActiveInterventions,
            activeStrategies = status.ActiveStrategies,
            monitoredRails = status.MonitoredRails
        });

        return status;
    }

    public async Task<SystemLiquidityIndex> GetSystemIndexAsync(CancellationToken ct = default)
    {
        return await _predictive.CalculateSystemIndexAsync(ct);
    }

    public async Task<DashboardSnapshot> GetDashboardAsync(CancellationToken ct = default)
    {
        return await _reporting.GetDashboardSnapshotAsync(ct);
    }

    public async Task RunContinuousAnalysisAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("ALIE continuous analysis cycle started");

        var systemIndex = await _predictive.CalculateSystemIndexAsync(ct);

        await _railIntelligence.GetAllRailMetricsAsync(ct);

        if (systemIndex.SystemicRiskIndex > 0.5m)
        {
            _logger.LogWarning("Elevated systemic risk detected: {RiskIndex:P1}", systemIndex.SystemicRiskIndex);

            await _intervention.ProposeInterventionAsync(
                "SYSTEM",
                DecisionType.AlertOps,
                $"Systemic risk index elevated: {systemIndex.SystemicRiskIndex:P1}",
                ct);
        }

        if (systemIndex.CongestionIndex > 0.7m)
        {
            _logger.LogWarning("High congestion detected: {CongestionIndex:P1}", systemIndex.CongestionIndex);

            await _intervention.ProposeInterventionAsync(
                "SYSTEM",
                DecisionType.ThrottleFlows,
                $"Congestion index critical: {systemIndex.CongestionIndex:P1}",
                ct);
        }

        await _auditTrail.LogAsync("ALIE.ContinuousAnalysisCycle", new
        {
            globalLiquidityScore = systemIndex.GlobalLiquidityScore,
            systemicRiskIndex = systemIndex.SystemicRiskIndex,
            congestionIndex = systemIndex.CongestionIndex,
            stabilityIndex = systemIndex.StabilityIndex
        });

        _logger.LogInformation("ALIE continuous analysis cycle completed");
    }

    public async Task ProcessInterventionCycleAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("ALIE intervention cycle started");

        var pendingDecisions = await _intervention.GetPendingDecisionsAsync(ct);

        foreach (var decision in pendingDecisions)
        {
            ct.ThrowIfCancellationRequested();

            var safetyResult = await _safety.ValidateDecisionAsync(decision, ct);

            if (safetyResult.IsApproved)
            {
                try
                {
                    var action = await _intervention.ExecuteInterventionAsync(decision.DecisionId, ct);
                    _logger.LogInformation("Intervention executed: {ActionId} for decision {DecisionId}",
                        action.ActionId, decision.DecisionId);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to execute intervention for decision {DecisionId}", decision.DecisionId);
                }
            }
            else
            {
                _logger.LogWarning("Decision {DecisionId} rejected by safety system: {Violations}",
                    decision.DecisionId, string.Join("; ", safetyResult.Violations));
            }
        }

        await _auditTrail.LogAsync("ALIE.InterventionCycleCompleted", new
        {
            pendingDecisions = pendingDecisions.Count,
            processedAt = DateTime.UtcNow
        });

        _logger.LogInformation("ALIE intervention cycle completed. Processed {Count} decisions", pendingDecisions.Count);
    }
}
