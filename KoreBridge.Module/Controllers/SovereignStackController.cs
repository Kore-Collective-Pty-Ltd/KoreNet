using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreBridge.Module.Services;

namespace KoreBridge.Module.Controllers;

/// <summary>
/// Sovereign stack orchestration monitor \x97 validators, bridges, oracles, routers, Omega777, KoreChain.
/// </summary>
[ApiController]
[Route("api/v1/sovereign-stack")]
public class SovereignStackController : ControllerBase
{
    private readonly ISovereignStackMonitorService _monitor;
    private readonly IOmega777BridgeIntegration _omega777;

    public SovereignStackController(
        ISovereignStackMonitorService monitor,
        IOmega777BridgeIntegration omega777)
    {
        _monitor = monitor;
        _omega777 = omega777;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var stack = await _monitor.GetStackStatusAsync(ct);
        var omega = await _omega777.GetSystemStatusAsync(ct);
        return Ok(new
        {
            stack.Mode,
            stack.OverallHealth,
            stack.Timestamp,
            omega777 = omega,
            components = stack.Components
        });
    }

    [HttpGet("validate")]
    [Authorize]
    public async Task<IActionResult> ValidateStack(CancellationToken ct)
    {
        var risk = await _omega777.CheckRiskGateAsync(1_000_000m, 25, ct);
        var nav = await _omega777.GetCurrentNavAsync(ct);
        var stack = await _monitor.GetStackStatusAsync(ct);
        var permitted = risk.Permitted && !nav.IsStale;
        return Ok(new
        {
            permitted,
            riskLevel = risk.RiskLevel,
            navStale = nav.IsStale,
            nav = nav.Nav,
            stackHealth = stack.OverallHealth,
            checksPerformed = risk.ChecksPerformed,
            blockReason = risk.BlockReason,
            evidenceBasis = risk.EvidenceBasis
        });
    }

    [HttpPost("orchestrate")]
    [Authorize]
    public async Task<IActionResult> Orchestrate([FromBody] Omega777TransferRequest request, CancellationToken ct)
    {
        var result = await _omega777.ExecuteOmega777TransferAsync(request, ct);
        if (!result.Success)
        {
            return BadRequest(result);
        }
        return Ok(result);
    }
}
