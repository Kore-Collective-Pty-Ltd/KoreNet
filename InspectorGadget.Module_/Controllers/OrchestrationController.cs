using Microsoft.AspNetCore.Mvc;
using InspectorGadget.Module.Services;
using InspectorGadget.Module.Models;
using InspectorGadget.Module.Security;

namespace InspectorGadget.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
public class OrchestrationController : ControllerBase
{
    private readonly IOrchestrationService _orchestrationService;
    private readonly ILogger<OrchestrationController> _logger;

    public OrchestrationController(
        IOrchestrationService orchestrationService,
        ILogger<OrchestrationController> logger)
    {
        _orchestrationService = orchestrationService;
        _logger = logger;
    }

    /// <summary>
    /// Get Orchestration Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status")]
    public async Task<IActionResult> GetOrchestrationStatus()
    {
        try
        {
            var result = await _orchestrationService.GetOrchestrationStatusAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get orchestration status");
            return StatusCode(500, new { error = "Orchestration status check failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Execute Orchestration.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute")]
    [RequireLickSecurity]
    public async Task<IActionResult> ExecuteOrchestration([FromBody] OrchestrationExecuteRequest request)
    {
        try
        {
            var result = await _orchestrationService.ExecuteOrchestrationAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Orchestration execution failed");
            return StatusCode(500, new { error = "Orchestration execution failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Validate Cross Integration.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("validate")]
    public async Task<IActionResult> ValidateCrossIntegration()
    {
        try
        {
            var result = await _orchestrationService.ValidateCrossIntegrationAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Cross-integration validation failed");
            return StatusCode(500, new { error = "Cross-integration validation failed", details = ex.Message });
        }
    }
}
