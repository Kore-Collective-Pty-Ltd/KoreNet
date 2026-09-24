using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/prologis")]
public sealed class PrologisTenantController : ControllerBase
{
    [HttpGet("integration")]
    [AllowAnonymous]
    public IActionResult Integration() => Ok(new
    {
        success = true,
        tenantId = "prologis",
        tenant = "Prologis CA LLC",
        authorizedPrincipal = "shaun-johannes",
        counterparty = new
        {
            institution = "Bank of America",
            bic = "BOFAUS3N",
            channel = "HOST_TO_HOST",
            endpointMetadataStatus = "PENDING_BANK_ISSUED_METADATA",
        },
        routes = new
        {
            canonical = "/api/v1/prologis",
            operations = "/api/prologis-bofa",
            health = "/api/v1/prologis/health",
            readiness = "/api/v1/prologis/readiness",
        },
        timestampUtc = DateTime.UtcNow,
    });

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new
    {
        success = true,
        tenantId = "prologis",
        service = "PrologisTenant",
        status = "live",
        timestampUtc = DateTime.UtcNow,
    });

    [HttpGet("readiness")]
    [AllowAnonymous]
    public IActionResult Readiness() => StatusCode(StatusCodes.Status503ServiceUnavailable, new
    {
        success = false,
        tenantId = "prologis",
        service = "PrologisTenant",
        ready = false,
        dependency = "BankOfAmericaH2H",
        status = "PENDING_BANK_ISSUED_METADATA",
        timestampUtc = DateTime.UtcNow,
    });
}
