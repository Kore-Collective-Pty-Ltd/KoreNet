using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Treasury.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class TreasurySaController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "treasury-sa", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "treasury-sa", description = "TreasurySa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
