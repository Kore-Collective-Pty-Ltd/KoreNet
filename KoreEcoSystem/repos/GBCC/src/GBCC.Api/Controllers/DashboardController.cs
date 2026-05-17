using GBCC.Core;
using Microsoft.AspNetCore.Mvc;

namespace GBCC.Api.Controllers;

[ApiController]
[Route("api/v1/gbcc")]
public class DashboardController : ControllerBase
{
    private readonly GBCCService _gbcc;
    private readonly ILogger<DashboardController> _logger;

    public DashboardController(GBCCService gbcc, ILogger<DashboardController> logger)
    {
        _gbcc = gbcc;
        _logger = logger;
    }

    /// <summary>Get GBCC operational dashboard.</summary>
    [HttpGet("dashboard")]
    public IActionResult GetDashboard()
    {
        var dashboard = _gbcc.GetDashboard();
        return Ok(dashboard);
    }

    /// <summary>Get GBCC service health status.</summary>
    [HttpGet("status")]
    public IActionResult GetStatus()
    {
        return Ok(new
        {
            service = "GBCC",
            version = "1.0.0",
            status = "Operational",
            timestamp = DateTimeOffset.UtcNow,
            modules = new[] { "Compliance", "Approval", "Escalation", "Runbook", "AML", "Sanctions", "KYC" }
        });
    }
}
