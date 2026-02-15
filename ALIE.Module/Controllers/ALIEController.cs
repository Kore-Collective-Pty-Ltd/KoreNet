using ALIE.Module.Models;
using ALIE.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace ALIE.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
public sealed class ALIEController : ControllerBase
{
    private readonly IALIEService _alie;
    private readonly ILiquidityTelemetryService _telemetry;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly ILiquidityOptimizationService _optimization;
    private readonly IInterventionEngineService _intervention;
    private readonly ICrossAssetIntelligenceService _crossAsset;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly ILiquidityStrategyService _strategy;
    private readonly ISovereignAwarenessService _sovereign;
    private readonly ILiquidityReportingService _reporting;

    public ALIEController(
        IALIEService alie,
        ILiquidityTelemetryService telemetry,
        IPredictiveLiquidityService predictive,
        ILiquidityOptimizationService optimization,
        IInterventionEngineService intervention,
        ICrossAssetIntelligenceService crossAsset,
        IRailIntelligenceService railIntelligence,
        ILiquidityStrategyService strategy,
        ISovereignAwarenessService sovereign,
        ILiquidityReportingService reporting)
    {
        _alie = alie;
        _telemetry = telemetry;
        _predictive = predictive;
        _optimization = optimization;
        _intervention = intervention;
        _crossAsset = crossAsset;
        _railIntelligence = railIntelligence;
        _strategy = strategy;
        _sovereign = sovereign;
        _reporting = reporting;
    }

    [HttpGet("health")]
    public async Task<IActionResult> GetHealth() =>
        Ok(await _alie.GetHealthAsync());

    [HttpGet("system-index")]
    public async Task<IActionResult> GetSystemIndex() =>
        Ok(await _alie.GetSystemIndexAsync());

    [HttpGet("dashboard")]
    public async Task<IActionResult> GetDashboard() =>
        Ok(await _alie.GetDashboardAsync());

    [HttpPost("signals")]
    public async Task<IActionResult> IngestSignal([FromBody] LiquiditySignal signal)
    {
        await _telemetry.IngestSignalAsync(signal);
        return Ok(new { success = true, signalId = signal.SignalId });
    }

    [HttpPost("signals/batch")]
    public async Task<IActionResult> IngestBatch([FromBody] List<LiquiditySignal> signals)
    {
        await _telemetry.IngestBatchAsync(signals);
        return Ok(new { success = true, count = signals.Count });
    }

    [HttpGet("signals/{assetId}")]
    public async Task<IActionResult> GetSignals(string assetId, [FromQuery] string? type = null, [FromQuery] int limit = 100)
    {
        SignalType? signalType = null;
        if (!string.IsNullOrEmpty(type) && Enum.TryParse<SignalType>(type, true, out var parsed))
            signalType = parsed;

        var signals = await _telemetry.GetSignalsAsync(assetId, signalType, null, limit);
        return Ok(signals);
    }

    [HttpGet("scores/{assetId}")]
    public async Task<IActionResult> GetAssetScores(string assetId) =>
        Ok(await _predictive.CalculateScoresAsync(assetId));

    [HttpGet("forecasts/{assetId}")]
    public async Task<IActionResult> GetForecasts(string assetId) =>
        Ok(await _predictive.GetForecastsAsync(assetId));

    [HttpPost("forecasts/{assetId}")]
    public async Task<IActionResult> GenerateForecast(string assetId, [FromQuery] string type = "Shortage", [FromQuery] int horizonHours = 24)
    {
        if (!Enum.TryParse<ForecastType>(type, true, out var forecastType))
            return BadRequest(new { error = $"Unknown forecast type: {type}" });

        var forecast = await _predictive.GenerateForecastAsync(assetId, forecastType, TimeSpan.FromHours(horizonHours));
        return Ok(forecast);
    }

    [HttpPost("scenarios/{assetId}")]
    public async Task<IActionResult> RunScenario(string assetId, [FromBody] Dictionary<string, decimal> parameters) =>
        Ok(await _predictive.RunScenarioSimulationAsync(assetId, parameters));

    [HttpPost("optimize/routing")]
    public async Task<IActionResult> OptimizeRouting([FromBody] OptimizeRoutingRequest request)
    {
        if (!Enum.TryParse<OptimizationTarget>(request.Target, true, out var target))
            target = OptimizationTarget.Balanced;

        var result = await _optimization.OptimizeRoutingAsync(request.AssetId, request.Amount, target);
        return Ok(result);
    }

    [HttpPost("optimize/settlement/{transferId}")]
    public async Task<IActionResult> OptimizeSettlement(string transferId) =>
        Ok(await _optimization.OptimizeSettlementAsync(transferId));

    [HttpPost("optimize/allocation")]
    public async Task<IActionResult> OptimizeAllocation([FromBody] List<string> assetIds) =>
        Ok(await _optimization.OptimizeLiquidityAllocationAsync(assetIds));

    [HttpPost("interventions/propose")]
    public async Task<IActionResult> ProposeIntervention([FromBody] ProposeInterventionRequest request)
    {
        if (!Enum.TryParse<DecisionType>(request.Type, true, out var decisionType))
            return BadRequest(new { error = $"Unknown decision type: {request.Type}" });

        var decision = await _intervention.ProposeInterventionAsync(request.AssetId, decisionType, request.Rationale);
        return Ok(decision);
    }

    [HttpPost("interventions/{decisionId}/execute")]
    public async Task<IActionResult> ExecuteIntervention(string decisionId)
    {
        try
        {
            var action = await _intervention.ExecuteInterventionAsync(decisionId);
            return Ok(action);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
    }

    [HttpPost("interventions/{actionId}/rollback")]
    public async Task<IActionResult> RollbackAction(string actionId, [FromQuery] string reason = "Manual rollback")
    {
        try
        {
            var action = await _intervention.RollbackActionAsync(actionId, reason);
            return Ok(action);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
    }

    [HttpGet("interventions/pending")]
    public async Task<IActionResult> GetPendingDecisions() =>
        Ok(await _intervention.GetPendingDecisionsAsync());

    [HttpGet("interventions/active")]
    public async Task<IActionResult> GetActiveActions() =>
        Ok(await _intervention.GetActiveActionsAsync());

    [HttpGet("interventions/history/{assetId}")]
    public async Task<IActionResult> GetActionHistory(string assetId, [FromQuery] int limit = 50) =>
        Ok(await _intervention.GetActionHistoryAsync(assetId, limit));

    [HttpGet("cross-asset/{assetId}/relationships")]
    public async Task<IActionResult> GetRelationships(string assetId) =>
        Ok(await _crossAsset.AnalyzeRelationshipsAsync(assetId));

    [HttpGet("cross-asset/{assetIdA}/correlation/{assetIdB}")]
    public async Task<IActionResult> GetCorrelation(string assetIdA, string assetIdB) =>
        Ok(new { correlation = await _crossAsset.CalculateCorrelationAsync(assetIdA, assetIdB) });

    [HttpGet("cross-asset/{assetId}/contagion-risk")]
    public async Task<IActionResult> GetContagionRisk(string assetId) =>
        Ok(new { contagionRisk = await _crossAsset.CalculateContagionRiskAsync(assetId) });

    [HttpGet("cross-asset/{sourceId}/substitution/{targetId}")]
    public async Task<IActionResult> GetSubstitutionPaths(string sourceId, string targetId) =>
        Ok(await _crossAsset.FindSubstitutionPathsAsync(sourceId, targetId));

    [HttpGet("rails")]
    public async Task<IActionResult> GetAllRailMetrics() =>
        Ok(await _railIntelligence.GetAllRailMetricsAsync());

    [HttpGet("rails/{railId}")]
    public async Task<IActionResult> GetRailMetrics(string railId) =>
        Ok(await _railIntelligence.EvaluateRailAsync(railId));

    [HttpPost("rails/select")]
    public async Task<IActionResult> SelectOptimalRail([FromBody] SelectRailRequest request) =>
        Ok(new { selectedRailId = await _railIntelligence.SelectOptimalRailAsync(request.SourceEntity, request.TargetEntity, request.Amount, request.Currency) });

    [HttpPost("strategies")]
    public async Task<IActionResult> CreateStrategy([FromBody] LiquidityStrategy strategy) =>
        Ok(await _strategy.CreateStrategyAsync(strategy));

    [HttpPost("strategies/{strategyId}/activate")]
    public async Task<IActionResult> ActivateStrategy(string strategyId)
    {
        try
        {
            return Ok(await _strategy.ActivateStrategyAsync(strategyId));
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
    }

    [HttpPost("strategies/{strategyId}/deactivate")]
    public async Task<IActionResult> DeactivateStrategy(string strategyId) =>
        Ok(await _strategy.DeactivateStrategyAsync(strategyId));

    [HttpPost("strategies/{strategyId}/test")]
    public async Task<IActionResult> TestStrategy(string strategyId, [FromBody] Dictionary<string, decimal> scenarioParams) =>
        Ok(await _strategy.TestStrategyAsync(strategyId, scenarioParams));

    [HttpGet("strategies/active")]
    public async Task<IActionResult> GetActiveStrategies() =>
        Ok(await _strategy.GetActiveStrategiesAsync());

    [HttpGet("sovereign/{jurisdiction}")]
    public async Task<IActionResult> GetSovereignContext(string jurisdiction) =>
        Ok(await _sovereign.GetContextAsync(jurisdiction));

    [HttpPost("sovereign/validate-routing")]
    public async Task<IActionResult> ValidateRoutingCompliance([FromBody] ValidateRoutingRequest request) =>
        Ok(new { isCompliant = await _sovereign.ValidateRoutingComplianceAsync(request.SourceJurisdiction, request.TargetJurisdiction, request.AssetId, request.Amount) });

    [HttpPost("reports")]
    public async Task<IActionResult> GenerateReport([FromBody] GenerateReportApiRequest request)
    {
        if (!Enum.TryParse<ReportType>(request.Type, true, out var reportType))
            return BadRequest(new { error = $"Unknown report type: {request.Type}" });

        var report = await _reporting.GenerateReportAsync(reportType, request.PeriodStart, request.PeriodEnd);
        return Ok(report);
    }

    [HttpGet("reports/history")]
    public async Task<IActionResult> GetReportHistory([FromQuery] string? type = null, [FromQuery] int limit = 20)
    {
        ReportType? reportType = null;
        if (!string.IsNullOrEmpty(type) && Enum.TryParse<ReportType>(type, true, out var parsed))
            reportType = parsed;

        return Ok(await _reporting.GetReportHistoryAsync(reportType, limit));
    }

    [HttpPost("subscriptions")]
    public async Task<IActionResult> Subscribe([FromBody] ReportSubscription subscription) =>
        Ok(await _reporting.SubscribeAsync(subscription));

    [HttpDelete("subscriptions/{subscriptionId}")]
    public async Task<IActionResult> Unsubscribe(string subscriptionId)
    {
        await _reporting.UnsubscribeAsync(subscriptionId);
        return Ok(new { success = true });
    }

    [HttpPost("analysis/run")]
    public async Task<IActionResult> RunAnalysis()
    {
        await _alie.RunContinuousAnalysisAsync();
        return Ok(new { success = true, message = "Analysis cycle completed" });
    }

    [HttpPost("intervention-cycle/run")]
    public async Task<IActionResult> RunInterventionCycle()
    {
        await _alie.ProcessInterventionCycleAsync();
        return Ok(new { success = true, message = "Intervention cycle completed" });
    }
}

public sealed record OptimizeRoutingRequest(string AssetId, decimal Amount, string Target);
public sealed record ProposeInterventionRequest(string AssetId, string Type, string Rationale);
public sealed record SelectRailRequest(string SourceEntity, string TargetEntity, decimal Amount, string Currency);
public sealed record ValidateRoutingRequest(string SourceJurisdiction, string TargetJurisdiction, string AssetId, decimal Amount);
public sealed record GenerateReportApiRequest(string Type, DateTime? PeriodStart, DateTime? PeriodEnd);
