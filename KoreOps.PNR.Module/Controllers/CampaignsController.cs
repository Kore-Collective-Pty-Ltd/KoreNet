using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// QU.E.S.T. campaign theatre — canonical live-fire arming surface (aliases PNR GO-LIVE control plane).
/// </summary>
[ApiController]
[Route("api/v1/campaigns")]
[Authorize]
public sealed class CampaignsController : ControllerBase
{
    private readonly IPnrGoLiveArmingService _arming;
    private readonly IPnrExecutionGateService _gates;
    private readonly ILogger<CampaignsController> _logger;

    public CampaignsController(
        IPnrGoLiveArmingService arming,
        IPnrExecutionGateService gates,
        ILogger<CampaignsController> logger)
    {
        _arming = arming;
        _gates = gates;
        _logger = logger;
    }

    /// <summary>
    /// Arm live-fire corridors — sovereign act; emits pnr.go_live.armed and unlocks PNR execution gates.
    /// </summary>
    [HttpPost("arm")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Arm([FromBody] PnrGoLiveArmingRequest request, CancellationToken ct)
    {
        _logger.LogWarning(
            "QU.E.S.T. campaign arm (PNR GO-LIVE) requested by {User}",
            User.Identity?.Name ?? "unknown");
        var result = await _arming.ArmAsync(request, ct);
        if (!result.Success)
            return StatusCode(result.Halted ? 503 : 403, result);
        return Ok(result);
    }

    [HttpPost("revoke")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Revoke([FromBody] PnrGoLiveRevokeRequest request, CancellationToken ct)
    {
        var result = await _arming.RevokeAsync(request.RevokedBy, request.Reason, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("status")]
    public IActionResult Status() => Ok(_gates.GetStatus());
}
