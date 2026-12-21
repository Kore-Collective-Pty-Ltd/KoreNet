using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Services.LiveFire;

namespace Sentinel.Inbound.Module.Controllers;

/// <summary>
/// Phase B - Live-Fire Enforcement API Controller.
/// Manages the transition from Shadow Mode to Live-Fire enforcement.
/// 
/// Operating Philosophy (vNext+++):
/// - Banks do not define truth
/// - Posting is reconciliation not permission
/// - Silence is evidence
/// - Delay is liability
/// - Liquidity must move
/// </summary>
[ApiController]
[Route("api/sentinel/live-fire")]
[Authorize(Policy = "SentinelAdmin")]
public class LiveFireController : ControllerBase
{
    private readonly ILogger<LiveFireController> _logger;
    private readonly ILiveFireEnforcementService _liveFireService;

    public LiveFireController(
        ILogger<LiveFireController> logger,
        ILiveFireEnforcementService liveFireService)
    {
        _logger = logger;
        _liveFireService = liveFireService;
    }

    /// <summary>
    /// Get current Live-Fire enforcement status.
    /// </summary>
    [HttpGet("status")]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var status = await _liveFireService.GetStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>
    /// Enable Live-Fire enforcement mode.
    /// This should only be called after Shadow Mode exit criteria are met.
    /// </summary>
    [HttpPost("enable")]
    public async Task<IActionResult> EnableLiveFire(
        [FromBody] EnableLiveFireRequest request,
        CancellationToken ct)
    {
        _logger.LogWarning(
            "Live-Fire enable request received: AuthorizedBy={AuthorizedBy}",
            request.AuthorizedBy);

        var success = await _liveFireService.EnableLiveFireAsync(
            request.AuthorizedBy,
            request.ShadowModeExitSummary,
            ct);

        if (!success)
        {
            return BadRequest(new { error = "Live-Fire mode is already enabled" });
        }

        _logger.LogCritical(
            "LIVE-FIRE ENFORCEMENT ENABLED: AuthorizedBy={AuthorizedBy}",
            request.AuthorizedBy);

        return Ok(new
        {
            success = true,
            message = "Live-Fire enforcement mode enabled",
            mode = "LiveFire",
            activatedBy = request.AuthorizedBy,
            activatedAtUtc = _liveFireService.LiveFireActivatedAtUtc
        });
    }

    /// <summary>
    /// Disable Live-Fire enforcement mode (emergency only).
    /// Returns to Shadow Mode where escalations are logged but not enforced.
    /// </summary>
    [HttpPost("disable")]
    public async Task<IActionResult> DisableLiveFire(
        [FromBody] DisableLiveFireRequest request,
        CancellationToken ct)
    {
        _logger.LogWarning(
            "Live-Fire disable request received: AuthorizedBy={AuthorizedBy}, Reason={Reason}",
            request.AuthorizedBy, request.Reason);

        var success = await _liveFireService.DisableLiveFireAsync(
            request.AuthorizedBy,
            request.Reason,
            ct);

        if (!success)
        {
            return BadRequest(new { error = "Live-Fire mode is not enabled" });
        }

        _logger.LogCritical(
            "LIVE-FIRE ENFORCEMENT DISABLED: AuthorizedBy={AuthorizedBy}, Reason={Reason}",
            request.AuthorizedBy, request.Reason);

        return Ok(new
        {
            success = true,
            message = "Live-Fire enforcement mode disabled - returned to Shadow Mode",
            mode = "Shadow",
            disabledBy = request.AuthorizedBy,
            reason = request.Reason
        });
    }

    /// <summary>
    /// Check if an enforcement action should be executed.
    /// Returns the enforcement decision based on current mode.
    /// </summary>
    [HttpPost("should-enforce")]
    public async Task<IActionResult> ShouldEnforce(
        [FromBody] ShouldEnforceRequest request,
        CancellationToken ct)
    {
        var decision = await _liveFireService.ShouldEnforceAsync(
            request.IncidentId,
            request.EscalationLevel,
            ct);

        return Ok(decision);
    }

    /// <summary>
    /// Record an enforcement action (for audit trail).
    /// </summary>
    [HttpPost("record-action")]
    public async Task<IActionResult> RecordAction(
        [FromBody] RecordActionRequest request,
        CancellationToken ct)
    {
        await _liveFireService.RecordEnforcementActionAsync(
            request.IncidentId,
            request.EscalationLevel,
            request.ActionType,
            request.WasEnforced,
            request.Details,
            ct);

        return Ok(new
        {
            success = true,
            message = "Enforcement action recorded",
            incidentId = request.IncidentId,
            wasEnforced = request.WasEnforced,
            mode = _liveFireService.CurrentMode.ToString()
        });
    }
}

public class EnableLiveFireRequest
{
    public string AuthorizedBy { get; set; } = string.Empty;
    public string ShadowModeExitSummary { get; set; } = string.Empty;
}

public class DisableLiveFireRequest
{
    public string AuthorizedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
}

public class ShouldEnforceRequest
{
    public string IncidentId { get; set; } = string.Empty;
    public int EscalationLevel { get; set; }
}

public class RecordActionRequest
{
    public string IncidentId { get; set; } = string.Empty;
    public int EscalationLevel { get; set; }
    public string ActionType { get; set; } = string.Empty;
    public bool WasEnforced { get; set; }
    public string Details { get; set; } = string.Empty;
}
