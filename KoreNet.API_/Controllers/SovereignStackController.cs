using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services.Integration;

namespace KoreNet.API.Controllers;

/// <summary>
/// Omega Ultra / sovereign stack cross-integration monitor and validation gate.
/// </summary>
[ApiController]
[Route("api/v1/sovereign-stack")]
public class SovereignStackController : ControllerBase
{
    private readonly IKoreBridgeCrossChainClient _koreBridge;
    private readonly IConfiguration _configuration;

    public SovereignStackController(IKoreBridgeCrossChainClient koreBridge, IConfiguration configuration)
    {
        _koreBridge = koreBridge;
        _configuration = configuration;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> Status(CancellationToken ct)
    {
        var stack = await _koreBridge.GetSovereignStackStatusAsync(ct);
        var bridgeHealthy = await _koreBridge.HealthAsync(ct);
        return Ok(new
        {
            mode = _configuration["SovereignStack:Mode"] ?? "omega-ultra-prime-infinity",
            koreBridgeReachable = bridgeHealthy,
            koreBridgeStack = stack.HasValue
                ? System.Text.Json.JsonSerializer.Deserialize<object>(stack.Value.GetRawText())
                : null,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpGet("validate")]
    [Authorize]
    public async Task<IActionResult> Validate(CancellationToken ct)
    {
        var risk = await _koreBridge.CheckOmega777RiskGateAsync(1_000_000m, 25, ct);
        var nav = await _koreBridge.GetOmega777NavAsync(ct);
        var bridgeOk = await _koreBridge.HealthAsync(ct);

        var permitted = bridgeOk;
        if (risk.HasValue)
        {
            if (risk.Value.TryGetProperty("permitted", out var p) && !p.GetBoolean()) permitted = false;
            if (risk.Value.TryGetProperty("halted", out var h) && h.GetBoolean()) permitted = false;
        }
        if (nav.HasValue && nav.Value.TryGetProperty("stale", out var stale) && stale.GetBoolean()) permitted = false;

        return Ok(new
        {
            permitted,
            koreBridgeHealthy = bridgeOk,
            risk = risk.HasValue ? System.Text.Json.JsonSerializer.Deserialize<object>(risk.Value.GetRawText()) : null,
            nav = nav.HasValue ? System.Text.Json.JsonSerializer.Deserialize<object>(nav.Value.GetRawText()) : null,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }
}
