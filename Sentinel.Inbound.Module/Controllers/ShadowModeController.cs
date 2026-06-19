using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Services.LiveFire;
using Sentinel.Inbound.Module.Services.ShadowMode;

namespace Sentinel.Inbound.Module.Controllers;

/// <summary>
/// API controller for Sentinel Shadow Mode (Phase A - Dry Run to Live-Fire transition).
/// Manages shadow mode activation, deactivation, and exit criteria monitoring.
/// </summary>
[ApiController]
[Route("api/sentinel/shadow-mode")]
[Authorize(Policy = "SentinelAdmin")]
public class ShadowModeController : ControllerBase
{
    private readonly ILogger<ShadowModeController> _logger;
    private readonly IShadowModeService _shadowModeService;
    private readonly IExitCriteriaDetector _exitCriteriaDetector;
    private readonly ILiveFireEnforcementService _liveFireService;

    public ShadowModeController(
        ILogger<ShadowModeController> logger,
        IShadowModeService shadowModeService,
        IExitCriteriaDetector exitCriteriaDetector,
        ILiveFireEnforcementService liveFireService)
    {
        _logger = logger;
        _shadowModeService = shadowModeService;
        _exitCriteriaDetector = exitCriteriaDetector;
        _liveFireService = liveFireService;
    }

    /// <summary>
    /// Get current Shadow Mode status.
    /// </summary>
    [HttpGet("status")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(ShadowModeStatusResponse), 200)]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var status = await _shadowModeService.GetStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>
    /// Activate Shadow Mode (Phase A - Dry Run).
    /// Duration: 24-72 hours.
    /// All triggers execute, all KRPT logic fires, all escalations logged but NOT enforced.
    /// </summary>
    [HttpPost("activate")]
    [ProducesResponseType(typeof(ShadowModeActivationResult), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> Activate(
        [FromBody] ActivateShadowModeRequest request,
        CancellationToken ct)
    {
        _logger.LogInformation(
            "Shadow Mode activation requested: DurationHours={DurationHours}, ActivatedBy={ActivatedBy}",
            request.DurationHours, request.ActivatedBy);

        if (request.DurationHours < 24 || request.DurationHours > 72)
        {
            return BadRequest(new ErrorResponse
            {
                Error = "Duration must be between 24 and 72 hours"
            });
        }

        var result = await _shadowModeService.ActivateAsync(
            request.DurationHours,
            request.ActivatedBy ?? User.Identity?.Name ?? "SYSTEM",
            ct);

        if (!result.Success)
        {
            return BadRequest(new ErrorResponse { Error = result.Error });
        }

        return Ok(result);
    }

    /// <summary>
    /// Deactivate Shadow Mode without transitioning to Live-Fire.
    /// </summary>
    [HttpPost("deactivate")]
    [ProducesResponseType(typeof(ShadowModeDeactivationResult), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> Deactivate(
        [FromBody] DeactivateShadowModeRequest request,
        CancellationToken ct)
    {
        _logger.LogInformation(
            "Shadow Mode deactivation requested: DeactivatedBy={DeactivatedBy}, Reason={Reason}",
            request.DeactivatedBy, request.Reason);

        var result = await _shadowModeService.DeactivateAsync(
            request.DeactivatedBy ?? User.Identity?.Name ?? "SYSTEM",
            request.Reason ?? "MANUAL_DEACTIVATION",
            ct);

        if (!result.Success)
        {
            return BadRequest(new ErrorResponse { Error = result.Error });
        }

        return Ok(result);
    }

    /// <summary>
    /// Transition from Shadow Mode to Live-Fire enforcement (Phase B).
    /// Requires all exit criteria to be met:
    /// - ACK-without-POST detected
    /// - Visibility mismatch logged
    /// - Spendability block without legal hold recorded
    /// 
    /// This enables actual enforcement actions after shadow mode validation.
    /// Operating Philosophy (vNext+++):
    /// - Banks do not define truth
    /// - Posting is reconciliation not permission
    /// - Silence is evidence
    /// - Delay is liability
    /// - Liquidity must move
    /// </summary>
    [HttpPost("transition-to-live-fire")]
    [ProducesResponseType(typeof(ShadowModeTransitionResult), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> TransitionToLiveFire(
        [FromBody] TransitionToLiveFireRequest request,
        CancellationToken ct)
    {
        _logger.LogCritical(
            "LIVE-FIRE TRANSITION REQUESTED: AuthorizedBy={AuthorizedBy}",
            request.AuthorizedBy);

        if (string.IsNullOrEmpty(request.AuthorizedBy))
        {
            return BadRequest(new ErrorResponse
            {
                Error = "AuthorizedBy is required for Live-Fire transition"
            });
        }

        var result = await _shadowModeService.TransitionToLiveFireAsync(
            request.AuthorizedBy,
            ct);

        if (!result.Success)
        {
            return BadRequest(new ErrorResponse
            {
                Error = result.Error,
                ExitCriteriaSummary = result.ExitCriteriaSummary
            });
        }

        var exitSummaryJson = result.ExitCriteriaSummary != null
            ? System.Text.Json.JsonSerializer.Serialize(result.ExitCriteriaSummary)
            : "Exit criteria met";

        var liveFireEnabled = await _liveFireService.EnableLiveFireAsync(
            request.AuthorizedBy,
            exitSummaryJson,
            ct);

        if (!liveFireEnabled)
        {
            _logger.LogWarning("Live-Fire service was already enabled");
        }

        _logger.LogCritical(
            "PHASE B LIVE-FIRE ENFORCEMENT ACTIVATED: AuthorizedBy={AuthorizedBy}, " +
            "AllExitCriteriaMet=true, EnforcementEnabled=true",
            request.AuthorizedBy);

        return Ok(new
        {
            result.Success,
            result.TransitionedAtUtc,
            result.ExitCriteriaSummary,
            result.LiveFireEnabled,
            EnforcementMode = "LIVE_FIRE",
            Message = "Phase B Live-Fire Enforcement is now active. All escalations will be enforced."
        });
    }

    /// <summary>
    /// Manually trigger exit criteria scan for all active incidents.
    /// </summary>
    [HttpPost("scan-incidents")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> ScanIncidents(CancellationToken ct)
    {
        _logger.LogInformation("Manual exit criteria scan requested");

        await _exitCriteriaDetector.ScanAllActiveIncidentsAsync(ct);

        var status = await _shadowModeService.GetStatusAsync(ct);
        return Ok(new
        {
            Message = "Exit criteria scan completed",
            Status = status
        });
    }

    /// <summary>
    /// Check exit criteria for a specific incident.
    /// </summary>
    [HttpPost("check-incident/{incidentId}")]
    [ProducesResponseType(typeof(ExitCriteriaDetectionResult), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> CheckIncident(long incidentId, CancellationToken ct)
    {
        var result = await _exitCriteriaDetector.DetectFromIncidentAsync(incidentId, ct);

        if (!result.Success)
        {
            return BadRequest(new ErrorResponse { Error = result.Error });
        }

        return Ok(result);
    }

    /// <summary>
    /// Generate evidence pack for an incident (silent in Shadow Mode).
    /// </summary>
    [HttpPost("evidence-pack/{incidentId}")]
    [ProducesResponseType(typeof(ShadowModeEvidencePackResult), 200)]
    [ProducesResponseType(typeof(ErrorResponse), 400)]
    public async Task<IActionResult> GenerateEvidencePack(string incidentId, CancellationToken ct)
    {
        var result = await _shadowModeService.GenerateEvidencePackAsync(incidentId, ct);

        if (!result.Success)
        {
            return BadRequest(new ErrorResponse { Error = result.Error });
        }

        return Ok(result);
    }
}

public class ActivateShadowModeRequest
{
    public int DurationHours { get; set; } = 48;
    public string? ActivatedBy { get; set; }
}

public class DeactivateShadowModeRequest
{
    public string? DeactivatedBy { get; set; }
    public string? Reason { get; set; }
}

public class TransitionToLiveFireRequest
{
    public string AuthorizedBy { get; set; } = string.Empty;
}

public class ErrorResponse
{
    public string? Error { get; set; }
    public ExitCriteriaSummary? ExitCriteriaSummary { get; set; }
}
