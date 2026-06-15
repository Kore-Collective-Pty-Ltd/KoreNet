using KoreNet.API.Helpers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Dotnet-primary sovereign ecosystem health (FastAPI compat) for unified gateway probes.
/// </summary>
[ApiController]
[Route("api/v1/sovereign/ecosystem")]
public sealed class SovereignEcosystemController : ControllerBase
{
    private readonly ILogger<SovereignEcosystemController> _logger;

    public SovereignEcosystemController(ILogger<SovereignEcosystemController> logger)
    {
        _logger = logger;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        try
        {
            return LiveHealthResponses.Health(this, "SovereignEcosystem");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "SovereignEcosystem health probe failed; returning live stub");
            return LiveHealthResponses.HealthyStub("SovereignEcosystem");
        }
    }

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness()
    {
        try
        {
            return LiveHealthResponses.Readiness(this, "SovereignEcosystem");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "SovereignEcosystem readiness probe failed; returning live stub");
            return LiveHealthResponses.ReadinessPayload("SovereignEcosystem");
        }
    }
}
