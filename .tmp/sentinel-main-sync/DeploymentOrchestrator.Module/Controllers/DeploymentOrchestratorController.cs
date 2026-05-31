using DeploymentOrchestrator.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace DeploymentOrchestrator.Module.Controllers;

[ApiController]
[Route("api/v1/deployment-orchestrator")]
[Authorize]
public sealed class DeploymentOrchestratorController : ControllerBase
{
    private readonly IDeploymentOrchestratorService _service;

    public DeploymentOrchestratorController(IDeploymentOrchestratorService service)
    {
        _service = service;
    }

    [HttpPost("deploy-all")]
    public async Task<IActionResult> DeployAllAsync([FromBody] DeploymentOrchestrationRequest request, CancellationToken ct)
    {
        var result = await _service.ExecuteAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync(CancellationToken ct)
    {
        var result = await _service.GetHealthAsync(ct);
        return result.Healthy ? Ok(result) : StatusCode(StatusCodes.Status503ServiceUnavailable, result);
    }

    [HttpGet("preset-plan")]
    public async Task<IActionResult> GetPresetPlanAsync(CancellationToken ct)
    {
        var result = await _service.GeneratePresetPlanAsync(ct);
        return Ok(result);
    }

    [HttpGet("asset-registry")]
    [AllowAnonymous]
    public async Task<IActionResult> GetAssetRegistryAsync(CancellationToken ct)
    {
        var result = await _service.GetAssetRegistryAsync(ct);
        return Ok(result);
    }

    [HttpPut("asset-registry")]
    public async Task<IActionResult> SaveAssetRegistryAsync([FromBody] AssetRegistrySnapshot snapshot, CancellationToken ct)
    {
        var result = await _service.SaveAssetRegistryAsync(snapshot, ct);
        return Ok(result);
    }

    [HttpPost("asset-registry/deployment-request")]
    public async Task<IActionResult> BuildAssetDeploymentPlanAsync([FromBody] AssetDeploymentSelectionRequest request, CancellationToken ct)
    {
        var result = await _service.BuildAssetDeploymentPlanAsync(request, ct);
        return Ok(result);
    }
}