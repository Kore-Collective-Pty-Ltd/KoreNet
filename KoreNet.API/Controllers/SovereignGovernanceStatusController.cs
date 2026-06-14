using KoreNet.API.Services;
using KoreNet.API.Services.Fleet;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Exposes live sovereign governance posture: Sentinel, GBCC, KORS, Genesis, and fleet monitor.
/// No static catalog � all state from registered governance providers and fleet probes.
/// </summary>
[ApiController]
[Route("api/v1/governance/sovereign")]
public sealed class SovereignGovernanceStatusController : ControllerBase
{
    private readonly IGovernanceStatusProvider _governance;
    private readonly IFleetSovereignStackOrchestrationService _fleet;
    private readonly ILiveDependencyHealthService _liveHealth;

    public SovereignGovernanceStatusController(
        IGovernanceStatusProvider governance,
        IFleetSovereignStackOrchestrationService fleet,
        ILiveDependencyHealthService liveHealth)
    {
        _governance = governance;
        _fleet = fleet;
        _liveHealth = liveHealth;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> GetStatus(CancellationToken ct = default)
    {
        var sentinel = await _governance.GetSentinelStateAsync(ct);
        var gbcc = await _governance.GetGbccStateAsync(ct);
        var kors = await _governance.GetKorsStateAsync(ct);
        var global = await _governance.GetGlobalAutonomyStateAsync(ct);
        var genesis = await _governance.GetGenesisSealedStateAsync(ct);
        var fleetProbe = await _liveHealth.ProbeReadinessAsync("FleetSovereignStack", ct);

        var healthy = sentinel.IsArmed && gbcc.IsArmed && kors.IsArmed && fleetProbe.Ready;

        return healthy
            ? Ok(new
            {
                success = true,
                globalAutonomy = global,
                sentinel,
                gbcc,
                kors,
                genesis,
                fleet = fleetProbe.Payload,
                timestamp = DateTime.UtcNow
            })
            : StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                globalAutonomy = global,
                sentinel,
                gbcc,
                kors,
                genesis,
                fleet = fleetProbe.Payload,
                timestamp = DateTime.UtcNow
            });
    }

    [HttpGet("monitor")]
    [AllowAnonymous]
    public Task<FleetSovereignStackMonitorReport> Monitor(CancellationToken ct = default) =>
        _fleet.MonitorAsync(new FleetSovereignStackRequest
        {
            CorrelationId = HttpContext.TraceIdentifier,
            IncludeControlPlanes = true,
            FailClosed = true
        }, ct);
}
