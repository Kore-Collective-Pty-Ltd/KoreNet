using Microsoft.AspNetCore.Mvc;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Route("[controller]")]
public class HealthController : ControllerBase
{
    [HttpGet]
    public IActionResult Get()
    {
        return Ok(new
        {
            status = "healthy",
            service = "CardManagementPortal",
            tier = "world-expert",
            security = "military-grade",
            integration = "omniversal",
            timestamp = DateTime.UtcNow
        });
    }
}
