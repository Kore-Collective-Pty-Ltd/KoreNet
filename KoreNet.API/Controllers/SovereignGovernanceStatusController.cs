using KoreNet.API.Services;
using KoreNet.API.Services.Fleet;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Exposes live sovereign governance posture: Sentinel, GBCC, KORS, Genesis, and fleet monitor.
/// No static catalog — all state from registered governance providers and fleet probes.
/// </summary>
[ApiController]
[Route("api/v1/governance/sovereign")]
public sealed class SovereignGovernanceStatusController : ControllerBase
{
    private readonly IGovernanceStatusProvider _governance;
    private readonly IFleetSovereignStackOrchestrationService _fleet;
    private readonly ILiveDependencyHealthService _liveHealth;
    private readonly ILogger<SovereignGovernanceStatusController> _logger;

    public SovereignGovernanceStatusController(
        IGovernanceStatusProvider governance,
        IFleetSovereignStackOrchestrationService fleet,
        ILiveDependencyHealthService liveHealth,
        ILogger<SovereignGovernanceStatusController> logger)
    {
        _governance = governance;
        _fleet = fleet;
        _liveHealth = liveHealth;
        _logger = logger;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> GetStatus(CancellationToken ct = default)
    {
        var errors = new List<string>();

        var sentinel = await SafeProbeAsync(
            () => _governance.GetSentinelStateAsync(ct),
            "sentinel",
            errors);

        var gbcc = await SafeProbeAsync(
            () => _governance.GetGbccStateAsync(ct),
            "gbcc",
            errors);

        var kors = await SafeProbeAsync(
            () => _governance.GetKorsStateAsync(ct),
            "kors",
            errors);

        GlobalAutonomyState? global = null;
        try
        {
            global = await _governance.GetGlobalAutonomyStateAsync(ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Global autonomy probe failed");
            errors.Add($"global:{ex.Message}");
        }

        var genesis = await SafeProbeAsync(
            () => _governance.GetGenesisSealedStateAsync(ct),
            "genesis",
            errors);

        LiveHealthProbeResult fleetProbe;
        try
        {
            fleetProbe = await _liveHealth.ProbeReadinessAsync("FleetSovereignStack", ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Fleet sovereign readiness probe failed");
            errors.Add($"fleet:{ex.Message}");
            fleetProbe = new LiveHealthProbeResult
            {
                Healthy = false,
                Ready = false,
                Payload = new { success = false, error = ex.Message }
            };
        }

        var healthy = errors.Count == 0
            && sentinel?.IsArmed == true
            && gbcc?.IsArmed == true
            && kors?.IsArmed == true
            && fleetProbe.Ready;

        var body = new
        {
            success = healthy,
            errors = errors.Count > 0 ? errors : null,
            globalAutonomy = global,
            sentinel,
            gbcc,
            kors,
            genesis,
            fleet = fleetProbe.Payload,
            timestamp = DateTime.UtcNow
        };

        return healthy
            ? Ok(body)
            : StatusCode(StatusCodes.Status503ServiceUnavailable, body);
    }

    [HttpGet("monitor")]
    [AllowAnonymous]
    public async Task<IActionResult> Monitor(CancellationToken ct = default)
    {
        try
        {
            var report = await _fleet.MonitorAsync(new FleetSovereignStackRequest
            {
                CorrelationId = HttpContext.TraceIdentifier,
                IncludeControlPlanes = true,
                FailClosed = true
            }, ct);

            return report.FailClosed
                ? StatusCode(StatusCodes.Status503ServiceUnavailable, report)
                : Ok(report);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Sovereign fleet monitor failed");
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                failGate = "SOVEREIGN_FLEET_MONITOR_UNAVAILABLE",
                error = ex.Message,
                timestamp = DateTime.UtcNow
            });
        }
    }

    private async Task<T?> SafeProbeAsync<T>(
        Func<Task<T>> probe,
        string name,
        List<string> errors)
    {
        try
        {
            return await probe();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Sovereign governance probe failed for {Probe}", name);
            errors.Add($"{name}:{ex.Message}");
            return default;
        }
    }
}
