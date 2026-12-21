using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using BridgeDeployment.Module.Services;

namespace BridgeDeployment.Module.Controllers;

[ApiController]
[Route("api/v1/bridges")]
[Authorize]
public class BridgeDeploymentController : ControllerBase
{
    private readonly IBridgeDeploymentService _service;
    private readonly ILogger<BridgeDeploymentController> _logger;

    public BridgeDeploymentController(IBridgeDeploymentService service, ILogger<BridgeDeploymentController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("deploy")]
    public async Task<IActionResult> DeployBridgeAsync([FromBody] BridgeDeployRequest request)
    {
        var result = await _service.DeployBridgeAsync(request);
        return Ok(result);
    }

    [HttpPost("{bridgeId}/activate")]
    public async Task<IActionResult> ActivateBridgeAsync([FromRoute] string bridgeId, string? lickSignature = null)
    {
        var result = await _service.ActivateBridgeAsync(bridgeId, lickSignature);
        return Ok(result);
    }

    [HttpPost("{bridgeId}/deactivate")]
    public async Task<IActionResult> DeactivateBridgeAsync([FromRoute] string bridgeId, string? reason = null, string? lickSignature = null)
    {
        var result = await _service.DeactivateBridgeAsync(bridgeId, reason, lickSignature);
        return Ok(result);
    }

    [HttpPost("transfer")]
    public async Task<IActionResult> TransferViaBridgeAsync([FromBody] BridgeTransferRequest request)
    {
        var result = await _service.TransferViaBridgeAsync(request);
        return Ok(result);
    }

    [HttpGet("{bridgeId}")]
    public async Task<IActionResult> GetBridgeAsync([FromRoute] string bridgeId)
    {
        var result = await _service.GetBridgeAsync(bridgeId);
        return Ok(result);
    }

    [HttpGet("")]
    public async Task<IActionResult> GetAllBridgesAsync()
    {
        var result = await _service.GetAllBridgesAsync();
        return Ok(result);
    }

    [HttpPost("deploy-all")]
    public async Task<IActionResult> DeployAllBridgesAsync(string? lickSignature = null)
    {
        var result = await _service.DeployAllBridgesAsync(lickSignature);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy
            ? Ok(new { status = "healthy", version = "7.7.7", evidence_basis = "process liveness only; no KoreChain or bridge-contract dependency is probed" })
            : StatusCode(503);
    }
}