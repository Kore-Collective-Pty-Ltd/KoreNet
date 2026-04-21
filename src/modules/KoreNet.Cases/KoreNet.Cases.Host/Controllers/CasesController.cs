using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Cases.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class CasesController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "cases", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "cases", description = "Cases service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
