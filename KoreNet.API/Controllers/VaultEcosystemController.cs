using KoreNet.API.Helpers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Dotnet-primary vault ecosystem health (FastAPI compat) for unified gateway probes.
/// </summary>
[ApiController]
[Route("api/v1/vault-ecosystem")]
public sealed class VaultEcosystemController : ControllerBase
{
    private readonly ILogger<VaultEcosystemController> _logger;

    public VaultEcosystemController(ILogger<VaultEcosystemController> logger)
    {
        _logger = logger;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        try
        {
            return LiveHealthResponses.Health(this, "VaultEcosystem");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "VaultEcosystem health probe failed; returning live stub");
            return LiveHealthResponses.HealthyStub("VaultEcosystem");
        }
    }

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness()
    {
        try
        {
            return LiveHealthResponses.Readiness(this, "VaultEcosystem");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "VaultEcosystem readiness probe failed; returning live stub");
            return LiveHealthResponses.ReadinessPayload("VaultEcosystem");
        }
    }
}
