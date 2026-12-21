using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Supersonic.Module.Services;

namespace Supersonic.Module.Controllers;

[ApiController]
[Route("api/v1/supersonic")]
[Authorize]
public class SupersonicController : ControllerBase
{
    private readonly ISupersonicService _service;
    private readonly ILogger<SupersonicController> _logger;

    public SupersonicController(ISupersonicService service, ILogger<SupersonicController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("deploy")]
    public async Task<IActionResult> DeployToChainAsync([FromBody] SupersonicDeployRequest request)
    {
        var result = await _service.DeployToChainAsync(request);
        return Ok(result);
    }

    [HttpPost("deploy-all")]
    public async Task<IActionResult> DeployToAllChainsAsync([FromBody] SupersonicBatchRequest request)
    {
        var result = await _service.DeployToAllChainsAsync(request);
        return Ok(result);
    }

    [HttpGet("{deploymentId}/status")]
    public async Task<IActionResult> GetDeploymentStatusAsync([FromRoute] string deploymentId)
    {
        var result = await _service.GetDeploymentStatusAsync(deploymentId);
        return Ok(result);
    }

    [HttpGet("deployments")]
    public async Task<IActionResult> GetAllDeploymentsAsync()
    {
        var result = await _service.GetAllDeploymentsAsync();
        return Ok(result);
    }

    [HttpPost("{deploymentId}/rollback")]
    public async Task<IActionResult> RollbackDeploymentAsync([FromRoute] string deploymentId, string? reason = null, string? lickSignature = null)
    {
        var result = await _service.RollbackDeploymentAsync(deploymentId, reason, lickSignature);
        return Ok(result);
    }

    [HttpPost("upgrade")]
    public async Task<IActionResult> UpgradeContractAsync(string? contractAddress = null, string? chain = null, string? newBytecode = null, string? lickSignature = null)
    {
        var result = await _service.UpgradeContractAsync(contractAddress, chain, newBytecode, lickSignature);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy ? Ok(new { status = "healthy", version = "7.7.7" }) : StatusCode(503);
    }
}