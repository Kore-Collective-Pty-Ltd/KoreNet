using KoreNet.API.Helpers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Dotnet-primary bank connector surface (FastAPI compat) for document retrieval health probes.
/// </summary>
[ApiController]
[Route("api/bankconnector")]
public sealed class BankConnectorController : ControllerBase
{
    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => LiveHealthResponses.HealthyStub("BankConnector");

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness() => LiveHealthResponses.HealthyStub("BankConnector");
}
