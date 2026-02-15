using GSSC.Module.Models;
using GSSC.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace GSSC.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
public sealed class GSSCController : ControllerBase
{
    private readonly IGSSCOrchestratorService _orchestrator;
    private readonly ISignalIngestionService _ingestion;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;
    private readonly IDecisionEngineService _decision;
    private readonly IDirectiveDispatcherService _dispatcher;
    private readonly IIncidentService _incidents;
    private readonly IEvidencePacketService _evidence;
    private readonly IReportingService _reporting;
    private readonly ISimulationService _simulation;
    private readonly IDashboardService _dashboard;

    public GSSCController(
        IGSSCOrchestratorService orchestrator,
        ISignalIngestionService ingestion,
        ISRIComputationService sri,
        IModeTransitionService mode,
        IDecisionEngineService decision,
        IDirectiveDispatcherService dispatcher,
        IIncidentService incidents,
        IEvidencePacketService evidence,
        IReportingService reporting,
        ISimulationService simulation,
        IDashboardService dashboard)
    {
        _orchestrator = orchestrator;
        _ingestion = ingestion;
        _sri = sri;
        _mode = mode;
        _decision = decision;
        _dispatcher = dispatcher;
        _incidents = incidents;
        _evidence = evidence;
        _reporting = reporting;
        _simulation = simulation;
        _dashboard = dashboard;
    }

    [HttpGet("health")]
    public async Task<IActionResult> GetHealth() =>
        Ok(await _orchestrator.GetHealthAsync());

    [HttpGet("dashboard")]
    public async Task<IActionResult> GetDashboard() =>
        Ok(await _orchestrator.GetDashboardAsync());

    [HttpPost("signals")]
    public async Task<IActionResult> IngestSignal([FromBody] IngestSignalRequest request)
    {
        var signalId = await _ingestion.IngestSignalAsync(request);
        return Ok(new { success = true, signalId });
    }

    [HttpPost("signals/batch")]
    public async Task<IActionResult> IngestBatch([FromBody] IngestSignalBatchRequest request)
    {
        var count = await _ingestion.IngestBatchAsync(request.Signals);
        return Ok(new { success = true, count });
    }

    [HttpGet("signals")]
    public async Task<IActionResult> GetSignals(
        [FromQuery] string? category = null,
        [FromQuery] string? source = null,
        [FromQuery] DateTime? since = null,
        [FromQuery] int limit = 100) =>
        Ok(await _ingestion.GetSignalsAsync(category, source, since, limit));

    [HttpGet("sri")]
    public async Task<IActionResult> GetCurrentSRI() =>
        Ok(await _sri.ComputeCurrentSRIAsync());

    [HttpGet("sri/latest")]
    public async Task<IActionResult> GetLatestSRI() =>
        Ok(await _sri.GetLatestSRIAsync());

    [HttpGet("sri/timeline")]
    public async Task<IActionResult> GetSRITimeline(
        [FromQuery] DateTime? since = null,
        [FromQuery] int limit = 100) =>
        Ok(await _sri.GetSRITimelineAsync(since ?? DateTime.UtcNow.AddHours(-24), limit));

    [HttpGet("mode")]
    public async Task<IActionResult> GetCurrentMode() =>
        Ok(await _mode.GetCurrentModeAsync());

    [HttpPost("mode/transition")]
    public async Task<IActionResult> TransitionMode([FromBody] ModeTransitionRequest request)
    {
        var currentSRI = await _sri.GetLatestSRIAsync();
        if (!Enum.TryParse<StabilityMode>(request.TargetMode, true, out var targetMode))
            return BadRequest(new { error = $"Invalid mode: {request.TargetMode}" });

        var result = await _mode.TransitionModeAsync(targetMode, request.Reason, request.AuthorizedBy, currentSRI?.OverallScore ?? 0);
        return Ok(result);
    }

    [HttpGet("mode/history")]
    public async Task<IActionResult> GetModeHistory([FromQuery] int limit = 50) =>
        Ok(await _mode.GetModeHistoryAsync(limit));

    [HttpPost("loop/run")]
    public async Task<IActionResult> RunStabilityLoop()
    {
        await _orchestrator.RunStabilityLoopAsync();
        return Ok(new { success = true, message = "Stability loop completed" });
    }

    [HttpGet("decisions")]
    public async Task<IActionResult> GetPendingDecisions() =>
        Ok(await _decision.GetPendingDecisionsAsync());

    [HttpGet("decisions/{decisionId}")]
    public async Task<IActionResult> GetDecision(string decisionId)
    {
        var decision = await _decision.GetDecisionAsync(decisionId);
        return decision is null ? NotFound() : Ok(decision);
    }

    [HttpPost("decisions/{decisionId}/approve")]
    public async Task<IActionResult> ApproveDecision(string decisionId) =>
        Ok(await _decision.ApproveDecisionAsync(decisionId));

    [HttpPost("decisions/{decisionId}/reject")]
    public async Task<IActionResult> RejectDecision(string decisionId, [FromQuery] string reason = "Manual rejection") =>
        Ok(await _decision.RejectDecisionAsync(decisionId, reason));

    [HttpPost("decisions/{decisionId}/execute")]
    public async Task<IActionResult> ExecuteDecision(string decisionId)
    {
        try
        {
            var directives = await _dispatcher.ExecuteDecisionAsync(decisionId);
            return Ok(new { success = true, directives });
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
    }

    [HttpGet("decisions/policy-matrix")]
    public async Task<IActionResult> GetPolicyMatrix() =>
        Ok(await _decision.GetInterventionPolicyMatrixAsync());

    [HttpGet("directives")]
    public async Task<IActionResult> GetActiveDirectives() =>
        Ok(await _dispatcher.GetActiveDirectivesAsync());

    [HttpGet("directives/{directiveId}")]
    public async Task<IActionResult> GetDirective(string directiveId)
    {
        var directive = await _dispatcher.GetDirectiveAsync(directiveId);
        return directive is null ? NotFound() : Ok(directive);
    }

    [HttpPost("directives/{directiveId}/rollback")]
    public async Task<IActionResult> RollbackDirective(string directiveId, [FromQuery] string reason = "Manual rollback")
    {
        try
        {
            return Ok(await _dispatcher.RollbackDirectiveAsync(directiveId, reason));
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
    }

    [HttpGet("incidents")]
    public async Task<IActionResult> GetOpenIncidents() =>
        Ok(await _incidents.GetOpenIncidentsAsync());

    [HttpGet("incidents/{incidentId}")]
    public async Task<IActionResult> GetIncident(string incidentId)
    {
        var incident = await _incidents.GetIncidentAsync(incidentId);
        return incident is null ? NotFound() : Ok(incident);
    }

    [HttpPost("incidents/{incidentId}/resolve")]
    public async Task<IActionResult> ResolveIncident(string incidentId, [FromQuery] string notes = "") =>
        Ok(await _incidents.ResolveIncidentAsync(incidentId, notes));

    [HttpGet("evidence/{packetId}")]
    public async Task<IActionResult> GetEvidencePacket(string packetId)
    {
        var packet = await _evidence.GetPacketAsync(packetId);
        return packet is null ? NotFound() : Ok(packet);
    }

    [HttpGet("evidence")]
    public async Task<IActionResult> GetEvidencePackets([FromQuery] string type = "", [FromQuery] int limit = 50) =>
        Ok(await _evidence.GetPacketsByTypeAsync(type, limit));

    [HttpPost("override")]
    public async Task<IActionResult> RequestOverride([FromBody] OverrideRequest request)
    {
        if (string.IsNullOrEmpty(request.ApproverOne) || string.IsNullOrEmpty(request.ApproverTwo))
            return BadRequest(new { error = "Multi-approval required: both approvers must be specified" });

        return Ok(await _orchestrator.RequestOverrideAsync(request));
    }

    [HttpGet("dashboard/liquidity-heatmap")]
    public async Task<IActionResult> GetLiquidityHeatmap() =>
        Ok(await _dashboard.GetLiquidityHeatmapAsync());

    [HttpGet("dashboard/rail-congestion")]
    public async Task<IActionResult> GetRailCongestion() =>
        Ok(await _dashboard.GetRailCongestionAsync());

    [HttpGet("dashboard/asset-drift")]
    public async Task<IActionResult> GetAssetDrift() =>
        Ok(await _dashboard.GetAssetDriftAsync());

    [HttpGet("dashboard/identity-anomalies")]
    public async Task<IActionResult> GetIdentityAnomalies() =>
        Ok(await _dashboard.GetIdentityAnomaliesAsync());

    [HttpGet("dashboard/onboarding-gates")]
    public async Task<IActionResult> GetOnboardingGates() =>
        Ok(await _dashboard.GetOnboardingGatesAsync());

    [HttpGet("dashboard/sovereign-violations")]
    public async Task<IActionResult> GetSovereignViolations() =>
        Ok(await _dashboard.GetSovereignViolationsAsync());

    [HttpPost("reports")]
    public async Task<IActionResult> GenerateReport([FromQuery] string type = "daily", [FromQuery] DateTime? start = null, [FromQuery] DateTime? end = null) =>
        Ok(await _reporting.GenerateReportAsync(type, start, end));

    [HttpGet("reports/daily")]
    public async Task<IActionResult> GetDailyReport() =>
        Ok(await _reporting.GenerateDailyReportAsync());

    [HttpGet("reports/weekly")]
    public async Task<IActionResult> GetWeeklyReport() =>
        Ok(await _reporting.GenerateWeeklyReportAsync());

    [HttpGet("reports/history")]
    public async Task<IActionResult> GetReportHistory([FromQuery] int limit = 20) =>
        Ok(await _reporting.GetReportHistoryAsync(limit));

    [HttpPost("reports/subscribe")]
    public async Task<IActionResult> Subscribe([FromBody] ReportSubscriptionRequest request) =>
        Ok(new { subscriptionId = await _reporting.SubscribeAsync(request) });

    [HttpDelete("reports/subscribe/{subscriptionId}")]
    public async Task<IActionResult> Unsubscribe(string subscriptionId)
    {
        await _reporting.UnsubscribeAsync(subscriptionId);
        return Ok(new { success = true });
    }

    [HttpPost("simulations/run")]
    public async Task<IActionResult> RunSimulations() =>
        Ok(await _simulation.RunAllMandatoryScenariosAsync());

    [HttpPost("simulations/scenario")]
    public async Task<IActionResult> RunScenario([FromBody] SimulationScenario scenario) =>
        Ok(await _simulation.RunScenarioAsync(scenario));

    [HttpGet("simulations/scenarios")]
    public IActionResult GetMandatoryScenarios() =>
        Ok(_simulation.GetMandatoryScenarios());
}
