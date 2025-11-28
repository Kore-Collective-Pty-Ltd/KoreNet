using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace OmegaPortal.Module.Controllers;

[ApiController]
[Route("[controller]")]
[AllowAnonymous]
public class HealthController : ControllerBase
{
    private readonly ILogger<HealthController> _logger;

    public HealthController(ILogger<HealthController> logger)
    {
        _logger = logger;
    }

    [HttpGet]
    [HttpGet("/health")]
    public IActionResult GetHealth()
    {
        return Ok(new
        {
            status = "healthy",
            service = "OmegaPortal.Module",
            version = "7.7.77.7.7",
            timestamp = DateTime.UtcNow,
            capabilities = new[]
            {
                "omega-escrow-orchestration",
                "quest-two-phase-commit",
                "military-grade-security",
                "omniversal-integration",
                "world-expert-validation",
                "korenation-governance",
                "lick-authentication",
                "ull-broadcasting"
            }
        });
    }

    [HttpGet("/health/ready")]
    public IActionResult GetReadiness()
    {
        return Ok(new
        {
            status = "ready",
            service = "OmegaPortal.Module",
            version = "7.7.77.7.7",
            timestamp = DateTime.UtcNow
        });
    }

    [HttpGet("/health/live")]
    public IActionResult GetLiveness()
    {
        return Ok(new
        {
            status = "alive",
            service = "OmegaPortal.Module",
            version = "7.7.77.7.7",
            timestamp = DateTime.UtcNow
        });
    }
}
