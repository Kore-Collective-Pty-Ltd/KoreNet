using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Expert.BlockchainIntegration;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class MultiChainController : ControllerBase
{
    private readonly IMultiChainExpertService _multiChain;
    private readonly IBlockchainOracleService _oracle;

    public MultiChainController(IMultiChainExpertService multiChain, IBlockchainOracleService oracle)
    {
        _multiChain = multiChain;
        _oracle = oracle;
    }

    // ════════ Multi-Chain Expert ════════

    /// <summary>Execute a cross-chain bridge transfer.</summary>
    [HttpPost("bridge/execute")]
    public async Task<IActionResult> ExecuteCrossChainBridge([FromBody] BridgeRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.SourceChain))
            return BadRequest(new { error = "SourceChain is required" });
        if (string.IsNullOrEmpty(request.DestinationChain))
            return BadRequest(new { error = "DestinationChain is required" });
        if (string.IsNullOrEmpty(request.Asset))
            return BadRequest(new { error = "Asset is required" });
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be positive" });
        try
        {
            var result = await _multiChain.ExecuteCrossChainBridgeAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform atomic swap between two chains.</summary>
    [HttpPost("atomic-swap")]
    public async Task<IActionResult> PerformAtomicSwap([FromBody] AtomicSwapRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.ChainA))
            return BadRequest(new { error = "ChainA is required" });
        if (string.IsNullOrEmpty(request.ChainB))
            return BadRequest(new { error = "ChainB is required" });
        if (request.AmountA <= 0 || request.AmountB <= 0)
            return BadRequest(new { error = "AmountA and AmountB must be positive" });
        try
        {
            var result = await _multiChain.PerformAtomicSwapAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Anchor data to blockchain(s).</summary>
    [HttpPost("anchor")]
    public async Task<IActionResult> AnchorToBlockchain([FromBody] AnchoringRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.DataHash))
            return BadRequest(new { error = "DataHash is required" });
        if (request.TargetChains == null || request.TargetChains.Count == 0)
            return BadRequest(new { error = "At least one TargetChain is required" });
        try
        {
            var result = await _multiChain.AnchorToBlockchainAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Deploy a smart contract.</summary>
    [HttpPost("contract/deploy")]
    public async Task<IActionResult> DeploySmartContract([FromBody] SmartContractRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.ChainId))
            return BadRequest(new { error = "ChainId is required" });
        if (request.ByteCode == null || request.ByteCode.Length == 0)
            return BadRequest(new { error = "ByteCode is required" });
        try
        {
            var result = await _multiChain.DeploySmartContractAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Execute a multi-signature transaction.</summary>
    [HttpPost("multisig/execute")]
    public async Task<IActionResult> ExecuteMultiSig([FromBody] MultiSigRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "MultiSigRequest is required" });
        try
        {
            var result = await _multiChain.ExecuteMultiSigTransactionAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Blockchain Oracle ════════

    /// <summary>Fetch oracle data for a given request.</summary>
    [HttpPost("oracle/fetch")]
    public async Task<IActionResult> FetchOracleData([FromBody] OracleRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "OracleRequest is required" });
        try
        {
            var result = await _oracle.FetchOracleDataAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get real-time price feed for an asset pair.</summary>
    [HttpGet("oracle/price/{assetPair}")]
    public async Task<IActionResult> GetPriceFeed(string assetPair, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(assetPair))
            return BadRequest(new { error = "assetPair is required" });
        try
        {
            var result = await _oracle.GetRealTimePriceFeedAsync(assetPair, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Verify cross-chain transaction data.</summary>
    [HttpPost("oracle/verify")]
    public async Task<IActionResult> VerifyCrossChainData([FromBody] CrossChainVerifyRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.SourceChain))
            return BadRequest(new { error = "SourceChain is required" });
        if (string.IsNullOrEmpty(request.TransactionHash))
            return BadRequest(new { error = "TransactionHash is required" });
        try
        {
            var result = await _oracle.VerifyCrossChainDataAsync(request.SourceChain, request.TransactionHash, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class CrossChainVerifyRequest { public string SourceChain { get; set; } = string.Empty; public string TransactionHash { get; set; } = string.Empty; }
