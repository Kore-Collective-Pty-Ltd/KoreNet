using GBA.Module.Abstractions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace GBA.Module.Controllers;

/// <summary>
/// Global Banking Automaton read surface. Every action is an observation:
/// nothing here routes a payment, instructs a bank or settles.
/// </summary>
[ApiController]
[Authorize]
[Route("v1")]
public class GbaController : ControllerBase
{
    private readonly IGbaOrchestrator _gba;

    public GbaController(IGbaOrchestrator gba)
    {
        _gba = gba;
    }

    [HttpGet("gba/rail/status")]
    public async Task<ActionResult<GbaRailStatusReport>> RailStatus(CancellationToken ct)
        => Ok(await _gba.GetRailStatusAsync(ct));

    [HttpGet("gba/probe/{railId}")]
    public async Task<ActionResult<GbaRailProbe>> Probe(string railId, CancellationToken ct)
    {
        var probe = await _gba.ProbeRailAsync(railId, ct);
        return probe.Configured ? Ok(probe) : NotFound(probe);
    }

    [HttpGet("banking/corridor/health")]
    public async Task<ActionResult<GbaCorridorHealth>> CorridorHealth(CancellationToken ct)
        => Ok(await _gba.GetCorridorHealthAsync(ct));

    [HttpGet("banking/automaton/heartbeat")]
    [AllowAnonymous]
    public ActionResult<GbaHeartbeat> Heartbeat() => Ok(_gba.GetHeartbeat());
}
