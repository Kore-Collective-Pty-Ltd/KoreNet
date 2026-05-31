using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SmartContractDeployment.Module.Services;

namespace SmartContractDeployment.Module.Controllers;

[ApiController]
[Route("api/v1/smart-contracts")]
[Authorize]
public class SmartContractDeploymentController : ControllerBase
{
    private readonly ISmartContractDeploymentService _service;
    private readonly ILogger<SmartContractDeploymentController> _logger;

    public SmartContractDeploymentController(ISmartContractDeploymentService service, ILogger<SmartContractDeploymentController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("deploy")]
    public async Task<IActionResult> DeployContractAsync([FromBody] SCDeployRequest request)
    {
        var result = await _service.DeployContractAsync(request);
        return Ok(result);
    }

    [HttpPost("deploy-all-chains")]
    public async Task<IActionResult> DeployContractAcrossAllChainsAsync([FromBody] SCBatchDeployRequest request)
    {
        var result = await _service.DeployContractAcrossAllChainsAsync(request);
        return Ok(result);
    }

    [HttpPost("{contractAddress}/verify")]
    public async Task<IActionResult> VerifyContractAsync([FromRoute] string contractAddress, string? chain = null)
    {
        var result = await _service.VerifyContractAsync(contractAddress, chain);
        return Ok(result);
    }

    [HttpGet("{contractAddress}")]
    public async Task<IActionResult> GetContractAsync([FromRoute] string contractAddress, string? chain = null)
    {
        var result = await _service.GetContractAsync(contractAddress, chain);
        return Ok(result);
    }

    [HttpGet("")]
    public async Task<IActionResult> GetAllContractsAsync(string? chain = null, string? contractType = null)
    {
        var result = await _service.GetAllContractsAsync(chain, contractType);
        return Ok(result);
    }

    [HttpPost("deploy-all")]
    public async Task<IActionResult> DeployAllSmartContractsAsync(string? lickSignature = null)
    {
        var result = await _service.DeployAllSmartContractsAsync(lickSignature);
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