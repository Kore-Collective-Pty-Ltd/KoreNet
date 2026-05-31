using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Clearing.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ClearingSaController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "clearing-sa", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "clearing-sa", description = "ClearingSa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
