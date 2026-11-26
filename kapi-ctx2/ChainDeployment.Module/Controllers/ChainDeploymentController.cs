using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using ChainDeployment.Module.Services;

namespace ChainDeployment.Module.Controllers;

[ApiController]
[Route("api/v1/chains")]
[Authorize]
public class ChainDeploymentController : ControllerBase
{
    private readonly IChainDeploymentService _service;
    private readonly ILogger<ChainDeploymentController> _logger;

    public ChainDeploymentController(IChainDeploymentService service, ILogger<ChainDeploymentController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("deploy")]
    public async Task<IActionResult> DeployChainNodeAsync([FromBody] ChainNodeDeployRequest request)
    {
        var result = await _service.DeployChainNodeAsync(request);
        return Ok(result);
    }

    [HttpPost("deploy-all")]
    public async Task<IActionResult> DeployAllChainNodesAsync(string? lickSignature = null)
    {
        var result = await _service.DeployAllChainNodesAsync(lickSignature ?? string.Empty);
        return Ok(result);
    }

    [HttpPost("{chain}/configure")]
    public async Task<IActionResult> ConfigureChainAsync([FromRoute] string chain, [FromBody] Dictionary<string, object>? config = null, string? lickSignature = null)
    {
        var result = await _service.ConfigureChainAsync(chain, config ?? new Dictionary<string, object>(), lickSignature ?? string.Empty);
        return Ok(result);
    }

    [HttpGet("{chain}")]
    public async Task<IActionResult> GetChainNodeAsync([FromRoute] string chain)
    {
        var result = await _service.GetChainNodeAsync(chain);
        return Ok(result);
    }

    [HttpGet("")]
    public async Task<IActionResult> GetAllChainNodesAsync()
    {
        var result = await _service.GetAllChainNodesAsync();
        return Ok(result);
    }

    [HttpPost("{chain}/sync")]
    public async Task<IActionResult> SyncChainAsync([FromRoute] string chain, string? lickSignature = null)
    {
        var result = await _service.SyncChainAsync(chain, lickSignature ?? string.Empty);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy
            ? Ok(new { status = "healthy", version = "7.7.7", evidence_basis = "process liveness only; no KoreChain or chain-node dependency is probed" })
            : StatusCode(503);
    }
}
