using Genesys.Module.Models;
using Genesys.Module.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace Genesys.Module.Controllers;

/// <summary>
/// KoreOps Genuine Genesys \x9d omnichannel routing and ecosystem orchestration.
/// </summary>
[ApiController]
[Route("api/v1/genesys")]
public sealed class GenesysController : ControllerBase
{
    private readonly IGenesysChannelRouter _router;
    private readonly IGenesysOrchestrationService _orchestration;
    private readonly ILogger<GenesysController> _logger;

    public GenesysController(
        IGenesysChannelRouter router,
        IGenesysOrchestrationService orchestration,
        ILogger<GenesysController> logger)
    {
        _router = router;
        _orchestration = orchestration;
        _logger = logger;
    }

    [HttpGet("health")]
    public IActionResult Health() => Ok(_orchestration.GetHealth());

    [HttpPost("route")]
    public async Task<IActionResult> Route([FromBody] GenesysRouteRequest request, CancellationToken ct)
    {
        var result = await _router.RouteAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("orchestrate")]
    public async Task<IActionResult> Orchestrate([FromBody] GenesysOrchestrationRequest request, CancellationToken ct)
    {
        _logger.LogInformation("genesys.orchestrate workflowId={WorkflowId}", request.WorkflowId);
        var result = await _orchestration.OrchestrateAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }
}
