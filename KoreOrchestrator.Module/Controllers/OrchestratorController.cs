using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreOrchestrator.Module.Controllers;

[ApiController]
[Route("api/orchestrator")]
[Authorize]
public class OrchestratorController : ControllerBase
{
    private readonly ILogger<OrchestratorController> _logger;
    private readonly IKoreOrchestratorService _orchestrator;

    public OrchestratorController(
        ILogger<OrchestratorController> logger,
        IKoreOrchestratorService orchestrator)
    {
        _logger = logger;
        _orchestrator = orchestrator;
    }

    [HttpPost("execute")]
    public async Task<ActionResult<OrchestrationResponse>> ExecuteOrchestration(
        [FromBody] OrchestrationRequest request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Received orchestration request {RequestId}", request.RequestId);

        try
        {
            var response = await _orchestrator.ExecuteOrchestrationAsync(request, cancellationToken);
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Orchestration failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("capabilities")]
    public async Task<ActionResult<List<OrchestratorCapability>>> GetCapabilities(
        [FromQuery] AccessLevel level = AccessLevel.Basic)
    {
        var capabilities = await _orchestrator.GetCapabilitiesAsync(level);
        return Ok(capabilities);
    }

    [HttpPost("validate")]
    public async Task<ActionResult<ValidationResult>> ValidateRequest([FromBody] OrchestrationRequest request)
    {
        var result = await _orchestrator.ValidateRequestAsync(request);
        return Ok(result);
    }

    [HttpGet("metrics/{serviceName}")]
    public async Task<ActionResult<MonitoringMetrics>> GetMetrics(string serviceName)
    {
        var metrics = await _orchestrator.GetMetricsAsync(serviceName);
        return Ok(metrics);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new { status = "healthy", timestamp = DateTime.UtcNow });
    }
}
