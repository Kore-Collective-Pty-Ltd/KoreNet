using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.GLControl.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class GLControlSaController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "glcontrol-sa", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "glcontrol-sa", description = "GLControlSa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
