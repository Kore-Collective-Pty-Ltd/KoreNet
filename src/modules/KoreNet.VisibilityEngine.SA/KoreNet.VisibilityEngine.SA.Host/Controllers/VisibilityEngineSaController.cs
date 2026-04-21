using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.VisibilityEngine.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class VisibilityEngineSaController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "visibility-engine-sa", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "visibility-engine-sa", description = "VisibilityEngineSa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
