using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreBridge.Module.Services;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;

namespace KoreBridge.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
public class CrossChainController : ControllerBase
{
    private readonly ILogger<CrossChainController> _logger;
    private readonly ICrossChainOrchestrationService _orchestrationService;
    private readonly IBlockchainAnchoringService _anchoringService;

    public CrossChainController(
        ILogger<CrossChainController> logger,
        ICrossChainOrchestrationService orchestrationService,
        IBlockchainAnchoringService anchoringService)
    {
        _logger = logger;
        _orchestrationService = orchestrationService;
        _anchoringService = anchoringService;
    }

    /// <summary>
    /// Execute Cross Chain Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer")]
    public async Task<ActionResult<OrchestrationResult>> ExecuteCrossChainTransfer(
        [FromBody] CrossChainTransferRequest request,
        CancellationToken ct = default)
    {
        var result = await _orchestrationService.ExecuteFullCrossChainFlowAsync(request, ct);
        
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Anchor Transaction.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("anchor")]
    public async Task<ActionResult<AnchoringResult>> AnchorTransaction(
        [FromBody] AnchorTransactionRequest request,
        CancellationToken ct = default)
    {
        var result = await _anchoringService.AnchorTransactionAsync(
            request.KoreId,
            request.TransactionHash,
            request.SourceChain,
            request.DestinationChain,
            request.Amount,
            request.Currency,
            request.Metadata,
            ct);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Broadcast To Explorers.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("broadcast")]
    public async Task<ActionResult<BroadcastResult>> BroadcastToExplorers(
        [FromBody] BroadcastRequest request,
        CancellationToken ct = default)
    {
        var result = await _anchoringService.BroadcastToExplorersAsync(
            request.KoreId,
            request.TransactionHash,
            request.TargetChains,
            ct);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Validate Transaction.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate")]
    public async Task<ActionResult<ValidationResult>> ValidateTransaction(
        [FromBody] ValidateTransactionRequest request,
        CancellationToken ct = default)
    {
        var result = await _orchestrationService.ValidateWithMilitaryGradeAsync(
            request.TransactionHash,
            request.Chain,
            ct);

        if (!result.IsValid)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Monitor Cross Chain Transaction.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="default">The default parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("monitor")]
    public async Task<ActionResult<MonitoringResult>> MonitorCrossChainTransaction(
        [FromBody] MonitorRequest request,
        CancellationToken ct = default)
    {
        var result = await _orchestrationService.MonitorCrossChainTransactionAsync(
            request.KoreId,
            request.Chains,
            ct);

        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    /// <summary>
    /// Get Explorer Info.
    /// </summary>
    /// <param name="chain">The chain parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("explorers/{chain}")]
    public ActionResult<ExplorerInfo> GetExplorerInfo(string chain)
    {
        var explorerUrls = new Dictionary<string, string>
        {
            ["ethereum"] = "https://etherscan.io",
            ["tron"] = "https://tronscan.org",
            ["polygon"] = "https://polygonscan.com",
            ["bsc"] = "https://bscscan.com",
            ["avalanche"] = "https://snowtrace.io",
            ["arbitrum"] = "https://arbiscan.io",
            ["optimism"] = "https://optimistic.etherscan.io",
            ["base"] = "https://basescan.org",
            ["korechain"] = "https://explorer.korenet.cloud"
        };

        if (!explorerUrls.TryGetValue(chain.ToLower(), out var url))
        {
            return NotFound(new { error = $"Explorer not found for chain: {chain}" });
        }

        return Ok(new ExplorerInfo(
            Chain: chain,
            ExplorerUrl: url,
            ApiUrl: $"{url}/api",
            // Previously `SupportsKoreNetAnchoring: true` for every chain in the
            // table, asserted without consulting the anchoring service.
            EvidenceBasis: "explorer URL from a static lookup table; " +
                           "anchoring support for this chain is not checked here"));
    }

    /// <summary>
    /// Get Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public ActionResult<HealthResponse> GetHealth()
    {
        return Ok(new HealthResponse(
            Status: "Reachable",
            Service: "CrossChainBridge",
            Version: "7.7.7",
            // Static build-time declaration. These were previously returned as
            // `Features`, which reads as a list of working capabilities; none is
            // probed by this endpoint.
            DeclaredFeatures: new[]
            {
                "DECLARED_CROSS_CHAIN_ANCHORING",
                "DECLARED_FIVE_LAYER_VALIDATION",
                "DECLARED_ML_DATA_FEED",
                "DECLARED_ESCROW_INTEGRATION",
                "DECLARED_KORE_ROUTER",
                "DECLARED_ORACLE",
                "DECLARED_KORE_NOW",
                "DECLARED_UNIVERSAL_LICK"
            },
            EvidenceBasis: "controller is reachable; no dependency probed. " +
                           "Use /api/v1/sovereign-stack/status for live dependency probes."));
    }
}

public record AnchorTransactionRequest(
    string KoreId,
    string TransactionHash,
    string SourceChain,
    string DestinationChain,
    double Amount,
    string Currency,
    Dictionary<string, string>? Metadata = null);

public record BroadcastRequest(
    string KoreId,
    string TransactionHash,
    List<string> TargetChains);

public record ValidateTransactionRequest(
    string TransactionHash,
    string Chain);

public record MonitorRequest(
    string KoreId,
    List<string> Chains);

public record ExplorerInfo(
    string Chain,
    string ExplorerUrl,
    string ApiUrl,
    string EvidenceBasis);

public record HealthResponse(
    string Status,
    string Service,
    string Version,
    string[] DeclaredFeatures,
    string EvidenceBasis);
