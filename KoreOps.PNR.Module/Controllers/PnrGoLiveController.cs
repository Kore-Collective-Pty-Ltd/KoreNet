using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Security;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// KoreOps Unified PNR \x9d sovereign GO-LIVE arming (CEO non-delegable).
/// </summary>
[ApiController]
[Route("api/v1/pnr/go-live")]
[PnrSentinelAuth]
public class PnrGoLiveController : ControllerBase
{
    private readonly IPnrGoLiveArmingService _arming;
    private readonly IPnrExecutionGateService _gates;
    private readonly ILogger<PnrGoLiveController> _logger;

    public PnrGoLiveController(
        IPnrGoLiveArmingService arming,
        IPnrExecutionGateService gates,
        ILogger<PnrGoLiveController> logger)
    {
        _arming = arming;
        _gates = gates;
        _logger = logger;
    }

    /// <summary>
    /// Execute sovereign GO-LIVE arming \x9d emits pnr.go_live.armed and unlocks execution corridors.
    /// </summary>
    [HttpPost("arm")]
    public async Task<IActionResult> Arm([FromBody] PnrGoLiveArmingRequest request, CancellationToken ct)
    {
        _logger.LogWarning("PNR GO-LIVE arm requested by {User}", User.Identity?.Name ?? "unknown");
        var result = await _arming.ArmAsync(request, ct);
        return PnrGoLiveHttpResults.FromArmingResult(result);
    }

    [HttpPost("revoke")]
    public async Task<IActionResult> Revoke([FromBody] PnrGoLiveRevokeRequest request, CancellationToken ct)
    {
        var result = await _arming.RevokeAsync(request.RevokedBy, request.Reason, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Re-publish the current PNR latch state to the CRM anchor. Idempotent —
    /// does not arm, revoke or change the kill-switch.
    /// </summary>
    [HttpPost("reanchor")]
    public async Task<IActionResult> Reanchor(CancellationToken ct)
    {
        var result = await _arming.ReanchorCrmAsync(ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("status")]
    public async Task<IActionResult> Status(CancellationToken ct) => Ok(await _gates.GetStatusAsync(ct));

    [HttpPost("gates/evaluate")]
    public IActionResult EvaluateGate([FromBody] PnrGateEvaluateRequest request)
    {
        if (!Enum.TryParse<PnrDomain>(request.Domain, true, out var domain))
            return BadRequest(new { error = "Invalid domain" });
        return Ok(_gates.Evaluate(domain, request.HasExplicitApproval, request.HasVerification));
    }
}
