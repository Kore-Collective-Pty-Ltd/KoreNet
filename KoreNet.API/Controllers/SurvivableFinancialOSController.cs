// SurvivableFinancialOSController.cs
// Version 7.7.7 - Survivable Financial Operating System API
// KoreNet is the SINGLE SOURCE OF TRUTH for all financial data

using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.SurvivableFinancialOS.Interfaces;
using global::Common.Fabric.SurvivableFinancialOS.Models;
using global::Common.Fabric.Services;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/[controller]")]
public class SurvivableFinancialOSController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<SurvivableFinancialOSController> _logger;
    private readonly ISurvivableFinancialOSService _financialOSService;

    public SurvivableFinancialOSController(
        ILogger<SurvivableFinancialOSController> logger,
        ISurvivableFinancialOSService financialOSService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _financialOSService = financialOSService;
    }
    /// <summary>
    /// Performs a comprehensive assessment of all 11 phases of the Financial Operating System.
    /// KoreNet is the single source of truth for all financial data.
    /// </summary>
    [HttpGet("state")]
    public async Task<ActionResult<SurvivableFinancialOSState>> GetSystemState(CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Starting Financial Operating System state assessment");
            var state = await _financialOSService.AssessSystemStateAsync(ct);
            return Ok(state);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to assess Financial Operating System state");
            return StatusCode(500, new { error = "Failed to assess system state", message = ex.Message });
        }
    }
    /// <summary>
    /// Evaluates the final success criteria from the Master Prompt.
    /// The system is complete when it can lose major counterparties, infrastructure providers,
    /// regulatory goodwill, market liquidity, executive leadership and still preserve
    /// client assets, financial truth, legal truth, and systemic coherence.
    /// </summary>
    [HttpGet("survivability")]
    public async Task<ActionResult<SurvivabilityAssessment>> GetSurvivabilityAssessment(CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Starting survivability assessment");
            var assessment = await _financialOSService.EvaluateSurvivabilityAsync(ct);
            return Ok(assessment);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to evaluate survivability");
            return StatusCode(500, new { error = "Failed to evaluate survivability", message = ex.Message });
        }
    }
    /// <summary>
    /// Gets the current operational state of the system.
    /// </summary>
    [HttpGet("operational-state")]
    public async Task<ActionResult<SystemOperationalState>> GetOperationalState(CancellationToken ct)
    {
        try
        {
            var state = await _financialOSService.GetOperationalStateAsync(ct);
            return Ok(new { operationalState = state.ToString(), timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get operational state");
            return StatusCode(500, new { error = "Failed to get operational state", message = ex.Message });
        }
    }
    /// <summary>
    /// Gets the overall health score (0.0 to 1.0) across all phases.
    /// </summary>
    [HttpGet("health-score")]
    public async Task<ActionResult<decimal>> GetHealthScore(CancellationToken ct)
    {
        try
        {
            var score = await _financialOSService.GetOverallHealthScoreAsync(ct);
            return Ok(new { healthScore = score, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get health score");
            return StatusCode(500, new { error = "Failed to get health score", message = ex.Message });
        }
    }
    /// <summary>
    /// Gets health summaries for each of the 11 phases.
    /// </summary>
    [HttpGet("phase-health")]
    public async Task<ActionResult> GetPhaseHealthSummaries(CancellationToken ct)
    {
        try
        {
            var summaries = await _financialOSService.GetPhaseHealthSummariesAsync(ct);
            return Ok(new { phases = summaries, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get phase health summaries");
            return StatusCode(500, new { error = "Failed to get phase health summaries", message = ex.Message });
        }
    }
    /// <summary>
    /// Gets all active alerts across all phases.
    /// </summary>
    [HttpGet("alerts")]
    public async Task<ActionResult> GetActiveAlerts(CancellationToken ct)
    {
        try
        {
            var alerts = await _financialOSService.GetActiveAlertsAsync(ct);
            return Ok(new { alerts, count = alerts.Count, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get active alerts");
            return StatusCode(500, new { error = "Failed to get active alerts", message = ex.Message });
        }
    }
    /// <summary>
    /// Generates a comprehensive survivability report suitable for regulatory submission.
    /// </summary>
    [HttpGet("report")]
    public async Task<ActionResult<SurvivabilityReport>> GenerateReport(CancellationToken ct)
    {
        try
        {
            _logger.LogInformation("Generating survivability report");
            var report = await _financialOSService.GenerateSurvivabilityReportAsync(ct);
            return Ok(report);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate survivability report");
            return StatusCode(500, new { error = "Failed to generate report", message = ex.Message });
        }
    }
    /// <summary>
    /// Checks if the system can survive a specific stress scenario.
    /// Supported scenarios: COUNTERPARTY_LOSS, INFRASTRUCTURE_FAILURE, REGULATORY_INTERVENTION, MARKET_FREEZE, LEADERSHIP_LOSS
    /// </summary>
    [HttpGet("can-survive/{scenarioType}")]
    public async Task<ActionResult> CanSurviveScenario(string scenarioType, CancellationToken ct)
    {
        try
        {
            var canSurvive = await _financialOSService.CanSurviveScenarioAsync(scenarioType, ct);
            return Ok(new { scenario = scenarioType, canSurvive, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to evaluate scenario {Scenario}", scenarioType);
            return StatusCode(500, new { error = "Failed to evaluate scenario", message = ex.Message });
        }
    }
    /// <summary>
    /// Answers the core survivability question: "Can we survive the next N days if conditions worsen?"
    /// </summary>
    [HttpGet("can-survive-days/{days}")]
    public async Task<ActionResult> CanSurviveNextDays(int days, CancellationToken ct)
    {
        try
        {
            var (canSurvive, assessment) = await _financialOSService.CanSurviveNextDaysAsync(days, ct);
            return Ok(new { days, canSurvive, assessment, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to evaluate {Days}-day survival", days);
            return StatusCode(500, new { error = "Failed to evaluate survival", message = ex.Message });
        }
    }
    /// <summary>
    /// Initiates controlled degradation if system health falls below threshold.
    /// </summary>
    [HttpPost("controlled-degradation")]
    public async Task<ActionResult> InitiateControlledDegradation([FromBody] ControlledDegradationRequest request, CancellationToken ct)
    {
        try
        {
            _logger.LogWarning("Initiating controlled degradation: {Reason}", request.Reason);
            var success = await _financialOSService.InitiateControlledDegradationAsync(request.Reason, ct);
            return Ok(new { success, reason = request.Reason, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to initiate controlled degradation");
            return StatusCode(500, new { error = "Failed to initiate controlled degradation", message = ex.Message });
        }
    }

public class ControlledDegradationRequest
{
    public string Reason { get; set; 
    }

    }
    /// <summary>
    /// Cross Integration Sync.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
    [HttpPost("cross-integration/sync")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
    /// <summary>
    /// Orchestrator Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
    [HttpPost("orchestrator/execute")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
