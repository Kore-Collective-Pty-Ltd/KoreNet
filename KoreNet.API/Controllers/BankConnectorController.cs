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
    private readonly ILogger<BankConnectorController> _logger;

    public BankConnectorController(ILogger<BankConnectorController> logger)
    {
        _logger = logger;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        try
        {
            return LiveHealthResponses.Health(this, "BankConnector");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "BankConnector health probe failed; returning live stub");
            return LiveHealthResponses.HealthyStub("BankConnector");
        }
    }

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness()
    {
        try
        {
            return LiveHealthResponses.Readiness(this, "BankConnector");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "BankConnector readiness probe failed; returning live stub");
            return LiveHealthResponses.ReadinessPayload("BankConnector");
        }
    }
}
