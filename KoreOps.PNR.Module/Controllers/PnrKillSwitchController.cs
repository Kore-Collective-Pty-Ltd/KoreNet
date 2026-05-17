using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// PNR global kill-switch — halts execution corridors; intake continues (Day-0/Day-1 runbook).
/// </summary>
[ApiController]
[Route("api/v1/pnr/kill")]
[Authorize]
public class PnrKillSwitchController : ControllerBase
{
    private readonly IPnrKillSwitchService _killSwitch;
    private readonly IPnrExecutionGateService _gates;
    private readonly ILogger<PnrKillSwitchController> _logger;

    public PnrKillSwitchController(
        IPnrKillSwitchService killSwitch,
        IPnrExecutionGateService gates,
        ILogger<PnrKillSwitchController> logger)
    {
        _killSwitch = killSwitch;
        _gates = gates;
        _logger = logger;
    }

    [HttpPost("arm")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Arm([FromBody] PnrKillSwitchArmRequest request, CancellationToken ct)
    {
        _logger.LogCritical("PNR kill-switch arm requested by {User}", User.Identity?.Name ?? "unknown");
        var result = await _killSwitch.ArmAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("revoke")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Revoke([FromBody] PnrKillSwitchRevokeRequest request, CancellationToken ct)
    {
        var result = await _killSwitch.RevokeAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("status")]
    public IActionResult Status()
    {
        var status = _gates.GetStatus();
        return Ok(new
        {
            killSwitchArmed = status.KillSwitchArmed,
            killSwitchArmedAtUtc = status.KillSwitchArmedAtUtc,
            goLiveState = status.State,
            goLiveArmedAtUtc = status.ArmedAtUtc
        });
    }
}
