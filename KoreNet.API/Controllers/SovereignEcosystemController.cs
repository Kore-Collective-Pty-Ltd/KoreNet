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
    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => LiveHealthResponses.HealthyStub("SovereignEcosystem");

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness() => LiveHealthResponses.HealthyStub("SovereignEcosystem");
}
