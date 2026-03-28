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

        public CrossChainController(ILogger<CrossChainController> logger)
        {
            _logger = logger;
        }

    private readonly ICrossChainOrchestrationService _orchestrationService;
    private readonly IBlockchainAnchoringService _anchoringService;

    public CrossChainController(
        ICrossChainOrchestrationService orchestrationService,
        IBlockchainAnchoringService anchoringService)
    {
        _orchestrationService = orchestrationService;
        _anchoringService = anchoringService;
    }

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
            ["korechain"] = "https://explorer.korechain.io"
        };

        if (!explorerUrls.TryGetValue(chain.ToLower(), out var url))
        {
            return NotFound(new { error = $"Explorer not found for chain: {chain}" });
        }

        return Ok(new ExplorerInfo(
            Chain: chain,
            ExplorerUrl: url,
            ApiUrl: $"{url}/api",
            SupportsKoreNetAnchoring: true));
    }

    [HttpGet("health")]
    public ActionResult<HealthResponse> GetHealth()
    {
        return Ok(new HealthResponse(
            Status: "Healthy",
            Service: "CrossChainBridge",
            Version: "77777.7.7",
            Features: new[]
            {
                "CrossChainAnchoring",
                "MilitaryGradeValidation",
                "MLDataFeed",
                "EscrowIntegration",
                "KoreRouter",
                "Oracle",
                "KoreNow",
                "UniversalLICK",
                "BidirectionalVisibility"
            }));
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
    bool SupportsKoreNetAnchoring);

public record HealthResponse(
    string Status,
    string Service,
    string Version,
    string[] Features);
