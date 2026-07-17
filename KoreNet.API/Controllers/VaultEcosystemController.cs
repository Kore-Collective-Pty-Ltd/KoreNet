using KoreNet.API.Filters;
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
    [SkipProductionOperationalGuard]
    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => LiveHealthResponses.HealthyStub("VaultEcosystem");

    [SkipProductionOperationalGuard]
    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness() => LiveHealthResponses.HealthyStub("VaultEcosystem");
}
