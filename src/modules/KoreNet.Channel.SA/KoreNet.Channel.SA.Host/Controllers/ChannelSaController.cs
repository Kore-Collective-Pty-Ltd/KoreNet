using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Channel.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ChannelSaController : ControllerBase
{
    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new { module = "channel-sa", status = "operational", version = "7.7.7" });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new { module = "channel-sa", description = "ChannelSa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });
}
