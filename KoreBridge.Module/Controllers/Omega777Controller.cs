using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreBridge.Module.Services;

namespace KoreBridge.Module.Controllers;

/// <summary>
/// Omega777 Integration Controller — Exposes KoreBridge ↔ Omega777 cross-integration
/// endpoints for sovereign monetary operations through the bridge.
/// </summary>
[ApiController]
[Route("api/v1/omega777")]
public class Omega777Controller : ControllerBase
{
    private readonly IOmega777BridgeIntegration _omega777;
    private readonly ILogger<Omega777Controller> _logger;

    public Omega777Controller(
        IOmega777BridgeIntegration omega777,
        ILogger<Omega777Controller> logger)
    {
        _omega777 = omega777;
        _logger = logger;
    }

    /// <summary>Execute a KUSDv2 transfer through the bridge with Omega777 smart routing.</summary>
    [HttpPost("transfer")]
    public async Task<IActionResult> ExecuteTransfer([FromBody] Omega777TransferRequest request, CancellationToken ct)
    {
        var result = await _omega777.ExecuteOmega777TransferAsync(request, ct);
        if (!result.Success)
            return BadRequest(result);
        return Ok(result);
    }

    /// <summary>Get current NAV from Omega777 for bridge pricing.</summary>
    [HttpGet("nav")]
    public async Task<IActionResult> GetNav(CancellationToken ct)
    {
        var nav = await _omega777.GetCurrentNavAsync(ct);
        return Ok(nav);
    }

    /// <summary>Compute smart route for a bridge transfer.</summary>
    [HttpPost("route")]
    public async Task<IActionResult> ComputeRoute(
        [FromQuery] string asset,
        [FromQuery] decimal amount,
        [FromQuery] string side = "sell",
        CancellationToken ct = default)
    {
        var route = await _omega777.RouteViaOmega777Async(asset, amount, side, ct);
        return Ok(route);
    }

    /// <summary>Check if Omega777 risk controller permits bridge operations.</summary>
    [HttpGet("risk-gate")]
    public async Task<IActionResult> CheckRiskGate(
        [FromQuery] decimal orderSize = 1000000,
        [FromQuery] decimal slippageBps = 10,
        CancellationToken ct = default)
    {
        var result = await _omega777.CheckRiskGateAsync(orderSize, slippageBps, ct);
        return Ok(result);
    }

    /// <summary>Trigger bridge liquidity rebalance using Omega777 arbitrage signals.</summary>
    [HttpPost("rebalance/{bridgeId}")]
    public async Task<IActionResult> RebalanceBridge(string bridgeId, CancellationToken ct)
    {
        var result = await _omega777.RebalanceBridgeLiquidityAsync(bridgeId, ct);
        return Ok(result);
    }

    /// <summary>Get full Omega777 system status for bridge monitoring.</summary>
    [HttpGet("status")]
    public async Task<IActionResult> GetSystemStatus(CancellationToken ct)
    {
        var status = await _omega777.GetSystemStatusAsync(ct);
        return Ok(status);
    }
}
