using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreChain.Orchestration.Module.Services;

namespace KoreChain.Orchestration.Module.Controllers;

[ApiController]
[Route("api/v1/korechain/orchestration")]
[Authorize]
public class KoreChainOrchestrationController : ControllerBase
{
    private readonly IKoreChainOrchestrationService _service;
    private readonly ILogger<KoreChainOrchestrationController> _logger;

    public KoreChainOrchestrationController(IKoreChainOrchestrationService service, ILogger<KoreChainOrchestrationController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("transactions/submit")]
    public async Task<IActionResult> SubmitTransactionAsync([FromBody] ChainTransactionRequest request)
    {
        var result = await _service.SubmitTransactionAsync(request);
        return Ok(result);
    }

    [HttpGet("transactions/{txHash}/validate")]
    public async Task<IActionResult> ValidateTransactionAsync([FromRoute] string txHash, string? chain = null)
    {
        var result = await _service.ValidateTransactionAsync(txHash, chain);
        return Ok(result);
    }

    [HttpPost("anchor")]
    public async Task<IActionResult> AnchorOnChainAsync(string? entityId = null, string? entityType = null, string? chain = null, string? proofHash = null)
    {
        var result = await _service.AnchorOnChainAsync(entityId, entityType, chain, proofHash);
        return Ok(result);
    }

    [HttpPost("contracts/deploy")]
    public async Task<IActionResult> DeploySmartContractAsync([FromBody] SmartContractDeployRequest request)
    {
        var result = await _service.DeploySmartContractAsync(request);
        return Ok(result);
    }

    [HttpPost("contracts/execute")]
    public async Task<IActionResult> ExecuteSmartContractAsync(string? contractAddress = null, string? method = null, [FromBody] Dictionary<string, object>? parameters = null, string? chain = null, string? lickSignature = null)
    {
        var result = await _service.ExecuteSmartContractAsync(contractAddress ?? string.Empty, method ?? string.Empty, parameters ?? new Dictionary<string, object>(), chain ?? string.Empty, lickSignature ?? string.Empty);
        return Ok(result);
    }

    [HttpGet("chains/{chain}/status")]
    public async Task<IActionResult> GetChainStatusAsync([FromRoute] string chain)
    {
        var result = await _service.GetChainStatusAsync(chain);
        return Ok(result);
    }

    [HttpGet("chains/status")]
    public async Task<IActionResult> GetAllChainsStatusAsync()
    {
        var result = await _service.GetAllChainsStatusAsync();
        return Ok(result);
    }

    [HttpPost("bridge/transfer")]
    public async Task<IActionResult> InitiateCrossChainTransferAsync([FromBody] CrossChainTransferRequest request)
    {
        var result = await _service.InitiateCrossChainTransferAsync(request);
        return Ok(result);
    }

    [HttpGet("validators")]
    public async Task<IActionResult> GetValidatorsAsync(string? chain = null)
    {
        var result = await _service.GetValidatorsAsync(chain);
        return Ok(result);
    }

    [HttpPost("validators/register")]
    public async Task<IActionResult> RegisterValidatorAsync(string? chain = null, string? validatorAddress = null, string? validatorType = null)
    {
        var result = await _service.RegisterValidatorAsync(chain, validatorAddress, validatorType);
        return Ok(result);
    }

    [HttpGet("metrics")]
    public async Task<IActionResult> GetBlockchainMetricsAsync()
    {
        var result = await _service.GetBlockchainMetricsAsync();
        return Ok(result);
    }

    [HttpPost("chains/{chain}/sync")]
    public async Task<IActionResult> SyncChainStateAsync([FromRoute] string chain)
    {
        var result = await _service.SyncChainStateAsync(chain);
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        var payload = new
        {
            status = healthy ? "healthy" : "unhealthy",
            version = "7.7.7",
            evidence_basis = "Live HTTP probe of the configured KoreChain API endpoint"
        };
        return healthy ? Ok(payload) : StatusCode(503, payload);
    }
}
