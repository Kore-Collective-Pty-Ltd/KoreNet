using GSSC.Module.Models;
using GSSC.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace GSSC.Module.Controllers;

[ApiController]
[Route("api/gssc")]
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
        Ok(await _orchestrator.GetHealthAsync());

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
        Ok(await _orchestrator.GetDashboardAsync());

    /// <summary>
    /// Ingest Signal.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("signals")]
    public async Task<IActionResult> IngestSignal([FromBody] IngestSignalRequest request)
    {
        var signalId = await _ingestion.IngestSignalAsync(request);
        return Ok(new { success = true, signalId });
    }

    /// <summary>
    /// Ingest Batch.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("signals/batch")]
    public async Task<IActionResult> IngestBatch([FromBody] IngestSignalBatchRequest request)
    {
        var count = await _ingestion.IngestBatchAsync(request.Signals);
        return Ok(new { success = true, count });
    }

    /// <summary>
    /// Get Signals.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <param name="null">The null parameter.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("signals")]
    public async Task<IActionResult> GetSignals(
        [FromQuery] string? category = null,
        [FromQuery] string? source = null,
        [FromQuery] DateTime? since = null,
        [FromQuery] int limit = 100) =>
        Ok(await _ingestion.GetSignalsAsync(category, source, since, limit));

    /// <summary>
    /// Get Current SRI.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sri")]
    public async Task<IActionResult> GetCurrentSRI() =>
        Ok(await _sri.ComputeCurrentSRIAsync());

    /// <summary>
    /// Get Latest SRI.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sri/latest")]
    public async Task<IActionResult> GetLatestSRI() =>
        Ok(await _sri.GetLatestSRIAsync());

    /// <summary>
    /// Get SRI Timeline.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sri/timeline")]
    public async Task<IActionResult> GetSRITimeline(
        [FromQuery] DateTime? since = null,
        [FromQuery] int limit = 100) =>
        Ok(await _sri.GetSRITimelineAsync(since ?? DateTime.UtcNow.AddHours(-24), limit));

    /// <summary>
    /// Get Current Mode.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode")]
    public async Task<IActionResult> GetCurrentMode() =>
        Ok(await _mode.GetCurrentModeAsync());

    /// <summary>
    /// Transition Mode.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("mode/transition")]
    public async Task<IActionResult> TransitionMode([FromBody] ModeTransitionRequest request)
    {
        var currentSRI = await _sri.GetLatestSRIAsync();
        if (!Enum.TryParse<StabilityMode>(request.TargetMode, true, out var targetMode))
            return BadRequest(new { error = $"Invalid mode: {request.TargetMode}" });

        var result = await _mode.TransitionModeAsync(targetMode, request.Reason, request.AuthorizedBy, currentSRI?.OverallScore ?? 0);
        return Ok(result);
    }

    /// <summary>
    /// Get Mode History.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/history")]
    public async Task<IActionResult> GetModeHistory([FromQuery] int limit = 50) =>
        Ok(await _mode.GetModeHistoryAsync(limit));

    /// <summary>
    /// Run Stability Loop.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("loop/run")]
    public async Task<IActionResult> RunStabilityLoop()
    {
        await _orchestrator.RunStabilityLoopAsync();
        return Ok(new { success = true, message = "Stability loop completed" });
    }

    /// <summary>
    /// Get Pending Decisions.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("decisions")]
    public async Task<IActionResult> GetPendingDecisions() =>
        Ok(await _decision.GetPendingDecisionsAsync());

    /// <summary>
    /// Get Decision.
    /// </summary>
    /// <param name="decisionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("decisions/{decisionId}")]
    public async Task<IActionResult> GetDecision(string decisionId)
    {
        var decision = await _decision.GetDecisionAsync(decisionId);
        return decision is null ? NotFound() : Ok(decision);
    }

    /// <summary>
    /// Approve Decision.
    /// </summary>
    /// <param name="decisionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("decisions/{decisionId}/approve")]
    public async Task<IActionResult> ApproveDecision(string decisionId) =>
        Ok(await _decision.ApproveDecisionAsync(decisionId));

    /// <summary>
    /// Reject Decision.
    /// </summary>
    /// <param name="decisionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("decisions/{decisionId}/reject")]
    public async Task<IActionResult> RejectDecision(string decisionId, [FromQuery] string reason = "Manual rejection") =>
        Ok(await _decision.RejectDecisionAsync(decisionId, reason));

    /// <summary>
    /// Execute Decision.
    /// </summary>
    /// <param name="decisionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Get Policy Matrix.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("decisions/policy-matrix")]
    public async Task<IActionResult> GetPolicyMatrix() =>
        Ok(await _decision.GetInterventionPolicyMatrixAsync());

    /// <summary>
    /// Get Active Directives.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("directives")]
    public async Task<IActionResult> GetActiveDirectives() =>
        Ok(await _dispatcher.GetActiveDirectivesAsync());

    /// <summary>
    /// Get Directive.
    /// </summary>
    /// <param name="directiveId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("directives/{directiveId}")]
    public async Task<IActionResult> GetDirective(string directiveId)
    {
        var directive = await _dispatcher.GetDirectiveAsync(directiveId);
        return directive is null ? NotFound() : Ok(directive);
    }

    /// <summary>
    /// Rollback Directive.
    /// </summary>
    /// <param name="directiveId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Get Open Incidents.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("incidents")]
    public async Task<IActionResult> GetOpenIncidents() =>
        Ok(await _incidents.GetOpenIncidentsAsync());

    /// <summary>
    /// Get Incident.
    /// </summary>
    /// <param name="incidentId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("incidents/{incidentId}")]
    public async Task<IActionResult> GetIncident(string incidentId)
    {
        var incident = await _incidents.GetIncidentAsync(incidentId);
        return incident is null ? NotFound() : Ok(incident);
    }

    /// <summary>
    /// Resolve Incident.
    /// </summary>
    /// <param name="incidentId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("incidents/{incidentId}/resolve")]
    public async Task<IActionResult> ResolveIncident(string incidentId, [FromQuery] string notes = "") =>
        Ok(await _incidents.ResolveIncidentAsync(incidentId, notes));

    /// <summary>
    /// Get Evidence Packet.
    /// </summary>
    /// <param name="packetId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("evidence/{packetId}")]
    public async Task<IActionResult> GetEvidencePacket(string packetId)
    {
        var packet = await _evidence.GetPacketAsync(packetId);
        return packet is null ? NotFound() : Ok(packet);
    }

    /// <summary>
    /// Get Evidence Packets.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("evidence")]
    public async Task<IActionResult> GetEvidencePackets([FromQuery] string type = "", [FromQuery] int limit = 50) =>
        Ok(await _evidence.GetPacketsByTypeAsync(type, limit));

    /// <summary>
    /// Request Override.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("override")]
    public async Task<IActionResult> RequestOverride([FromBody] OverrideRequest request)
    {
        if (string.IsNullOrEmpty(request.ApproverOne) || string.IsNullOrEmpty(request.ApproverTwo))
            return BadRequest(new { error = "Multi-approval required: both approvers must be specified" });

        return Ok(await _orchestrator.RequestOverrideAsync(request));
    }

    /// <summary>
    /// Get Liquidity Heatmap.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard/liquidity-heatmap")]
    public async Task<IActionResult> GetLiquidityHeatmap() =>
        Ok(await _dashboard.GetLiquidityHeatmapAsync());

    /// <summary>
    /// Get Rail Congestion.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard/rail-congestion")]
    public async Task<IActionResult> GetRailCongestion() =>
        Ok(await _dashboard.GetRailCongestionAsync());

    /// <summary>
    /// Get Asset Drift.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard/asset-drift")]
    public async Task<IActionResult> GetAssetDrift() =>
        Ok(await _dashboard.GetAssetDriftAsync());

    /// <summary>
    /// Get Identity Anomalies.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard/identity-anomalies")]
    public async Task<IActionResult> GetIdentityAnomalies() =>
        Ok(await _dashboard.GetIdentityAnomaliesAsync());

    /// <summary>
    /// Get Onboarding Gates.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard/onboarding-gates")]
    public async Task<IActionResult> GetOnboardingGates() =>
        Ok(await _dashboard.GetOnboardingGatesAsync());

    /// <summary>
    /// Get Sovereign Violations.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard/sovereign-violations")]
    public async Task<IActionResult> GetSovereignViolations() =>
        Ok(await _dashboard.GetSovereignViolationsAsync());

    /// <summary>
    /// Generate Report.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("reports")]
    public async Task<IActionResult> GenerateReport([FromQuery] string type = "daily", [FromQuery] DateTime? start = null, [FromQuery] DateTime? end = null) =>
        Ok(await _reporting.GenerateReportAsync(type, start, end));

    /// <summary>
    /// Get Daily Report.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("reports/daily")]
    public async Task<IActionResult> GetDailyReport() =>
        Ok(await _reporting.GenerateDailyReportAsync());

    /// <summary>
    /// Get Weekly Report.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("reports/weekly")]
    public async Task<IActionResult> GetWeeklyReport() =>
        Ok(await _reporting.GenerateWeeklyReportAsync());

    /// <summary>
    /// Get Report History.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("reports/history")]
    public async Task<IActionResult> GetReportHistory([FromQuery] int limit = 20) =>
        Ok(await _reporting.GetReportHistoryAsync(limit));

    /// <summary>
    /// Subscribe.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("reports/subscribe")]
    public async Task<IActionResult> Subscribe([FromBody] ReportSubscriptionRequest request) =>
        Ok(new { subscriptionId = await _reporting.SubscribeAsync(request) });

    /// <summary>
    /// Unsubscribe.
    /// </summary>
    /// <param name="subscriptionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("reports/subscribe/{subscriptionId}")]
    public async Task<IActionResult> Unsubscribe(string subscriptionId)
    {
        await _reporting.UnsubscribeAsync(subscriptionId);
        return Ok(new { success = true });
    }

    /// <summary>
    /// Run Simulations.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("simulations/run")]
    public async Task<IActionResult> RunSimulations() =>
        Ok(await _simulation.RunAllMandatoryScenariosAsync());

    /// <summary>
    /// Run Scenario.
    /// </summary>
    /// <param name="scenario">The scenario parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("simulations/scenario")]
    public async Task<IActionResult> RunScenario([FromBody] SimulationScenario scenario) =>
        Ok(await _simulation.RunScenarioAsync(scenario));

    /// <summary>
    /// Get Mandatory Scenarios.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("simulations/scenarios")]
    public IActionResult GetMandatoryScenarios() =>
        Ok(_simulation.GetMandatoryScenarios());
}
