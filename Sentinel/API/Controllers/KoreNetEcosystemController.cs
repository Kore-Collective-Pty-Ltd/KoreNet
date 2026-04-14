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

    /// <summary>
    /// Process Quest.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Execute Cross Chain.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Perform Fraud Detection.
    /// </summary>
    /// <param name="transaction">The transaction parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Create Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Execute Treasury.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Verify Kore ID.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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
