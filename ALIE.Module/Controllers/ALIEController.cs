using ALIE.Module.Models;
using Fabric.Data.Data.Models;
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

    /// <summary>
    /// Get Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public async Task<IActionResult> GetHealth() =>
        Ok(await _alie.GetHealthAsync());

    /// <summary>
    /// Get System Index.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("system-index")]
    public async Task<IActionResult> GetSystemIndex() =>
        Ok(await _alie.GetSystemIndexAsync());

    /// <summary>
    /// Get Dashboard.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard")]
    public async Task<IActionResult> GetDashboard() =>
        Ok(await _alie.GetDashboardAsync());

    /// <summary>
    /// Ingest Signal.
    /// </summary>
    /// <param name="signal">The signal parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("signals")]
    public async Task<IActionResult> IngestSignal([FromBody] LiquiditySignal signal)
    {
        await _telemetry.IngestSignalAsync(signal);
        return Ok(new { success = true, signalId = signal.SignalId });
    }

    /// <summary>
    /// Ingest Batch.
    /// </summary>
    /// <param name="signals">The signals parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("signals/batch")]
    public async Task<IActionResult> IngestBatch([FromBody] List<LiquiditySignal> signals)
    {
        await _telemetry.IngestBatchAsync(signals);
        return Ok(new { success = true, count = signals.Count });
    }

    /// <summary>
    /// Get Signals.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("signals/{assetId}")]
    public async Task<IActionResult> GetSignals(string assetId, [FromQuery] string? type = null, [FromQuery] int limit = 100)
    {
        SignalType? signalType = null;
        if (!string.IsNullOrEmpty(type) && Enum.TryParse<SignalType>(type, true, out var parsed))
            signalType = parsed;

        var signals = await _telemetry.GetSignalsAsync(assetId, signalType, null, limit);
        return Ok(signals);
    }

    /// <summary>
    /// Get Asset Scores.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("scores/{assetId}")]
    public async Task<IActionResult> GetAssetScores(string assetId) =>
        Ok(await _predictive.CalculateScoresAsync(assetId));

    /// <summary>
    /// Get Forecasts.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("forecasts/{assetId}")]
    public async Task<IActionResult> GetForecasts(string assetId) =>
        Ok(await _predictive.GetForecastsAsync(assetId));

    /// <summary>
    /// Generate Forecast.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("forecasts/{assetId}")]
    public async Task<IActionResult> GenerateForecast(string assetId, [FromQuery] string type = "Shortage", [FromQuery] int horizonHours = 24)
    {
        if (!Enum.TryParse<ForecastType>(type, true, out var forecastType))
            return BadRequest(new { error = $"Unknown forecast type: {type}" });

        var forecast = await _predictive.GenerateForecastAsync(assetId, forecastType, TimeSpan.FromHours(horizonHours));
        return Ok(forecast);
    }

    /// <summary>
    /// Run Scenario.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <param name="parameters">The parameters parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("scenarios/{assetId}")]
    public async Task<IActionResult> RunScenario(string assetId, [FromBody] Dictionary<string, decimal> parameters) =>
        Ok(await _predictive.RunScenarioSimulationAsync(assetId, parameters));

    /// <summary>
    /// Optimize Routing.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("optimize/routing")]
    public async Task<IActionResult> OptimizeRouting([FromBody] OptimizeRoutingRequest request)
    {
        if (!Enum.TryParse<OptimizationTarget>(request.Target, true, out var target))
            target = OptimizationTarget.Balanced;

        var result = await _optimization.OptimizeRoutingAsync(request.AssetId, request.Amount, target);
        return Ok(result);
    }

    /// <summary>
    /// Optimize Settlement.
    /// </summary>
    /// <param name="transferId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("optimize/settlement/{transferId}")]
    public async Task<IActionResult> OptimizeSettlement(string transferId) =>
        Ok(await _optimization.OptimizeSettlementAsync(transferId));

    /// <summary>
    /// Optimize Allocation.
    /// </summary>
    /// <param name="assetIds">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("optimize/allocation")]
    public async Task<IActionResult> OptimizeAllocation([FromBody] List<string> assetIds) =>
        Ok(await _optimization.OptimizeLiquidityAllocationAsync(assetIds));

    /// <summary>
    /// Propose Intervention.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("interventions/propose")]
    public async Task<IActionResult> ProposeIntervention([FromBody] ProposeInterventionRequest request)
    {
        if (!Enum.TryParse<DecisionType>(request.Type, true, out var decisionType))
            return BadRequest(new { error = $"Unknown decision type: {request.Type}" });

        var decision = await _intervention.ProposeInterventionAsync(request.AssetId, decisionType, request.Rationale);
        return Ok(decision);
    }

    /// <summary>
    /// Execute Intervention.
    /// </summary>
    /// <param name="decisionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Rollback Action.
    /// </summary>
    /// <param name="actionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Get Pending Decisions.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("interventions/pending")]
    public async Task<IActionResult> GetPendingDecisions() =>
        Ok(await _intervention.GetPendingDecisionsAsync());

    /// <summary>
    /// Get Active Actions.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("interventions/active")]
    public async Task<IActionResult> GetActiveActions() =>
        Ok(await _intervention.GetActiveActionsAsync());

    /// <summary>
    /// Get Action History.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("interventions/history/{assetId}")]
    public async Task<IActionResult> GetActionHistory(string assetId, [FromQuery] int limit = 50) =>
        Ok(await _intervention.GetActionHistoryAsync(assetId, limit));

    /// <summary>
    /// Get Relationships.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("cross-asset/{assetId}/relationships")]
    public async Task<IActionResult> GetRelationships(string assetId) =>
        Ok(await _crossAsset.AnalyzeRelationshipsAsync(assetId));

    /// <summary>
    /// Get Correlation.
    /// </summary>
    /// <param name="assetIdA">The unique identifier.</param>
    /// <param name="assetIdB">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("cross-asset/{assetIdA}/correlation/{assetIdB}")]
    public async Task<IActionResult> GetCorrelation(string assetIdA, string assetIdB) =>
        Ok(new { correlation = await _crossAsset.CalculateCorrelationAsync(assetIdA, assetIdB) });

    /// <summary>
    /// Get Contagion Risk.
    /// </summary>
    /// <param name="assetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("cross-asset/{assetId}/contagion-risk")]
    public async Task<IActionResult> GetContagionRisk(string assetId) =>
        Ok(new { contagionRisk = await _crossAsset.CalculateContagionRiskAsync(assetId) });

    /// <summary>
    /// Get Substitution Paths.
    /// </summary>
    /// <param name="sourceId">The unique identifier.</param>
    /// <param name="targetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("cross-asset/{sourceId}/substitution/{targetId}")]
    public async Task<IActionResult> GetSubstitutionPaths(string sourceId, string targetId) =>
        Ok(await _crossAsset.FindSubstitutionPathsAsync(sourceId, targetId));

    /// <summary>
    /// Get All Rail Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("rails")]
    public async Task<IActionResult> GetAllRailMetrics() =>
        Ok(await _railIntelligence.GetAllRailMetricsAsync());

    /// <summary>
    /// Get Rail Metrics.
    /// </summary>
    /// <param name="railId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("rails/{railId}")]
    public async Task<IActionResult> GetRailMetrics(string railId) =>
        Ok(await _railIntelligence.EvaluateRailAsync(railId));

    /// <summary>
    /// Select Optimal Rail.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("rails/select")]
    public async Task<IActionResult> SelectOptimalRail([FromBody] SelectRailRequest request) =>
        Ok(new { selectedRailId = await _railIntelligence.SelectOptimalRailAsync(request.SourceEntity, request.TargetEntity, request.Amount, request.Currency) });

    /// <summary>
    /// Create Strategy.
    /// </summary>
    /// <param name="strategy">The strategy parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("strategies")]
    public async Task<IActionResult> CreateStrategy([FromBody] LiquidityStrategy strategy) =>
        Ok(await _strategy.CreateStrategyAsync(strategy));

    /// <summary>
    /// Activate Strategy.
    /// </summary>
    /// <param name="strategyId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Deactivate Strategy.
    /// </summary>
    /// <param name="strategyId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("strategies/{strategyId}/deactivate")]
    public async Task<IActionResult> DeactivateStrategy(string strategyId) =>
        Ok(await _strategy.DeactivateStrategyAsync(strategyId));

    /// <summary>
    /// Test Strategy.
    /// </summary>
    /// <param name="strategyId">The unique identifier.</param>
    /// <param name="scenarioParams">The scenarioParams parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("strategies/{strategyId}/test")]
    public async Task<IActionResult> TestStrategy(string strategyId, [FromBody] Dictionary<string, decimal> scenarioParams) =>
        Ok(await _strategy.TestStrategyAsync(strategyId, scenarioParams));

    /// <summary>
    /// Get Active Strategies.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("strategies/active")]
    public async Task<IActionResult> GetActiveStrategies() =>
        Ok(await _strategy.GetActiveStrategiesAsync());

    /// <summary>
    /// Get Sovereign Context.
    /// </summary>
    /// <param name="jurisdiction">The jurisdiction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sovereign/{jurisdiction}")]
    public async Task<IActionResult> GetSovereignContext(string jurisdiction) =>
        Ok(await _sovereign.GetContextAsync(jurisdiction));

    /// <summary>
    /// Validate Routing Compliance.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sovereign/validate-routing")]
    public async Task<IActionResult> ValidateRoutingCompliance([FromBody] ValidateRoutingRequest request) =>
        Ok(new { isCompliant = await _sovereign.ValidateRoutingComplianceAsync(request.SourceJurisdiction, request.TargetJurisdiction, request.AssetId, request.Amount) });

    /// <summary>
    /// Generate Report.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("reports")]
    public async Task<IActionResult> GenerateReport([FromBody] GenerateReportApiRequest request)
    {
        if (!Enum.TryParse<ReportType>(request.Type, true, out var reportType))
            return BadRequest(new { error = $"Unknown report type: {request.Type}" });

        var report = await _reporting.GenerateReportAsync(reportType, request.PeriodStart, request.PeriodEnd);
        return Ok(report);
    }

    /// <summary>
    /// Get Report History.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("reports/history")]
    public async Task<IActionResult> GetReportHistory([FromQuery] string? type = null, [FromQuery] int limit = 20)
    {
        ReportType? reportType = null;
        if (!string.IsNullOrEmpty(type) && Enum.TryParse<ReportType>(type, true, out var parsed))
            reportType = parsed;

        return Ok(await _reporting.GetReportHistoryAsync(reportType, limit));
    }

    /// <summary>
    /// Subscribe.
    /// </summary>
    /// <param name="subscription">The subscription parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("subscriptions")]
    public async Task<IActionResult> Subscribe([FromBody] ReportSubscription subscription) =>
        Ok(await _reporting.SubscribeAsync(subscription));

    /// <summary>
    /// Unsubscribe.
    /// </summary>
    /// <param name="subscriptionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("subscriptions/{subscriptionId}")]
    public async Task<IActionResult> Unsubscribe(string subscriptionId)
    {
        await _reporting.UnsubscribeAsync(subscriptionId);
        return Ok(new { success = true });
    }

    /// <summary>
    /// Run Analysis.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("analysis/run")]
    public async Task<IActionResult> RunAnalysis()
    {
        await _alie.RunContinuousAnalysisAsync();
        return Ok(new { success = true, message = "Analysis cycle completed" });
    }

    /// <summary>
    /// Run Intervention Cycle.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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
