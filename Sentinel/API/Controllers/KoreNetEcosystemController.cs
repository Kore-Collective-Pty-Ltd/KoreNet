using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Integration;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/v1/korenet")]
public class KoreNetEcosystemController : ControllerBase
{
    private readonly IKoreNetEcosystemService _koreNetEcosystem;
    private readonly ILogger<KoreNetEcosystemController> _logger;

    public KoreNetEcosystemController(
        IKoreNetEcosystemService koreNetEcosystem,
        ILogger<KoreNetEcosystemController> logger)
    {
        _koreNetEcosystem = koreNetEcosystem;
        _logger = logger;
    }

    [HttpPost("quest/process")]
    public async Task<IActionResult> ProcessQuest([FromBody] QuestTransactionRequest request)
    {
        try
        {
            var result = await _koreNetEcosystem.ProcessQuestTransactionAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Quest transaction");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("bridge/cross-chain")]
    public async Task<IActionResult> ExecuteCrossChain([FromBody] CrossChainTransferRequest request)
    {
        try
        {
            var result = await _koreNetEcosystem.ExecuteCrossChainTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing cross-chain transfer");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("mass-ai/fraud-detection")]
    public async Task<IActionResult> PerformFraudDetection([FromBody] TransactionData transaction)
    {
        try
        {
            var result = await _koreNetEcosystem.PerformMASSFraudDetectionAsync(transaction);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error performing MASS AI fraud detection");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("vault/create")]
    public async Task<IActionResult> CreateVault([FromBody] VaultCreationRequest request)
    {
        try
        {
            var result = await _koreNetEcosystem.CreateKoreVaultAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating KoreVault");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("treasury/execute")]
    public async Task<IActionResult> ExecuteTreasury([FromBody] TreasuryOperationRequest request)
    {
        try
        {
            var result = await _koreNetEcosystem.ExecuteTreasuryOperationAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing treasury operation");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpPost("koreid/verify")]
    public async Task<IActionResult> VerifyKoreID([FromBody] KoreIDVerifyRequest request)
    {
        try
        {
            var result = await _koreNetEcosystem.VerifyKoreIDAsync(request.KoreId);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error verifying KoreID");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    [HttpGet("health")]
    public IActionResult Health()
    {
        return Ok(new { 
            status = "healthy", 
            service = "korenet-ecosystem",
            features = new[] { "Quest", "KoreBridge", "MASS-AI", "Vault", "Treasury", "KoreID" },
            timestamp = DateTime.UtcNow 
        });
    }
}

public class KoreIDVerifyRequest
{
    public string KoreId { get; set; } = string.Empty;
}
