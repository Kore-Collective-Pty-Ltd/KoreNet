using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Compliance.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ComplianceSaController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "compliance-sa", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "compliance-sa", description = "ComplianceSa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
