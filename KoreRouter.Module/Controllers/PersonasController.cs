using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreRouter.Module.Controllers;

[ApiController]
[Route("api")]
public class PersonasController : ControllerBase
{
    private readonly ILogger<PersonasController> _logger;

    public PersonasController(ILogger<PersonasController> logger)
    {
        _logger = logger;
    }

    [HttpGet("personas")]
    public IActionResult GetPersonas()
    {
        try
        {
            _logger.LogInformation("Personas requested");

            var personas = new
            {
                active = 47,
                personas = new[]
                {
                    new { id = "sentinel-alpha", type = "security", status = "active", confidence = 0.96 },
                    new { id = "treasury-omega", type = "financial", status = "active", confidence = 0.94 },
                    new { id = "ops-guardian", type = "operations", status = "active", confidence = 0.92 },
                    new { id = "compliance-sentinel", type = "regulatory", status = "active", confidence = 0.98 }
                },
                metadata = new
                {
                    version = "7.7.16",
                    orchestrationLevel = "Military",
                    category = "omniversal",
                    timestamp = DateTime.UtcNow
                }
            };

            return Ok(personas);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting personas");
            return StatusCode(500, new { error = "Failed to get personas", message = ex.Message });
        }
    }
}
