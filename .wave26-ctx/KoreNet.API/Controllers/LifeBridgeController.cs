using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// L.I.F.E. Bridge (KoreChain-Ethereum sovereign corridor) health surface.
///
/// The ecosystem registry (Ecosystem/ecosystem-registry.json) advertises this
/// module at /api/v1/LifeBridge/health but no controller ever implemented it,
/// so every probe got 404. This controller reports the honest wiring state:
/// the bridge is configured when the corridor endpoints and integration mode
/// are present in configuration; it reports DEGRADED (still HTTP 200, status
/// field tells the truth) rather than fabricating a healthy module.
/// </summary>
[ApiController]
[Route("api/v1/LifeBridge")]
public sealed class LifeBridgeController : ControllerBase
{
    private readonly IConfiguration _configuration;

    public LifeBridgeController(IConfiguration configuration)
    {
        _configuration = configuration;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        var bridgeUrl = _configuration["LIFE_BRIDGE_URL"];
        var chainEndpoint = _configuration["KORECHAIN_ENDPOINT"]
            ?? _configuration["KoreChain:Endpoint"];
        var mode = _configuration["LIFE_BRIDGE_INTEGRATION_MODE"] ?? "unset";
        var bridgeEndpoint = _configuration["KOREBRIDGE_ENDPOINT"];
        var omniEndpoint = _configuration["OMNIBRIDGE_ENDPOINT"];

        var configured = !string.IsNullOrWhiteSpace(bridgeUrl)
            && !string.IsNullOrWhiteSpace(chainEndpoint)
            && !string.IsNullOrWhiteSpace(bridgeEndpoint);

        return Ok(new
        {
            status = configured ? "ok" : "degraded",
            module = "life_bridge",
            integrationMode = mode,
            configured,
            endpoints = new
            {
                lifeBridgeConfigured = !string.IsNullOrWhiteSpace(bridgeUrl),
                koreChainConfigured = !string.IsNullOrWhiteSpace(chainEndpoint),
                koreBridgeConfigured = !string.IsNullOrWhiteSpace(bridgeEndpoint),
                omniBridgeConfigured = !string.IsNullOrWhiteSpace(omniEndpoint),
            },
            timestamp = DateTime.UtcNow,
        });
    }
}
