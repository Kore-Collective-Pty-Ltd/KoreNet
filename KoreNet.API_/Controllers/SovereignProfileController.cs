using Common.Fabric.Configuration;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/sovereign")]
public sealed class SovereignProfileController : ControllerBase
{
    [HttpGet("profile")]
    [AllowAnonymous]
    public IActionResult GetProfile() => Ok(SovereignTierProfile.ToApiPayload());

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new
    {
        success = true,
        service = "SovereignProfile",
        status = "healthy",
        tier = SovereignTierProfile.TierId,
        timestamp = DateTime.UtcNow
    });
}
