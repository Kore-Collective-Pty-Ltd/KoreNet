using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Blockchain;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/v1/blockchain")]
public class BlockchainController : ControllerBase
{
    private readonly IBlockchainIntegrationService _blockchain;
    private readonly ILogger<BlockchainController> _logger;

    public BlockchainController(
        IBlockchainIntegrationService blockchain,
        ILogger<BlockchainController> logger)
    {
        _blockchain = blockchain;
        _logger = logger;
    }

    /// <summary>
    /// Transfer Bitcoin.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("bitcoin/transfer")]
    public async Task<IActionResult> TransferBitcoin([FromBody] BitcoinTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteBitcoinTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring Bitcoin");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer Ethereum.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("ethereum/transfer")]
    public async Task<IActionResult> TransferEthereum([FromBody] EthereumTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteEthereumTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring Ethereum");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer BNB.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("bnb/transfer")]
    public async Task<IActionResult> TransferBNB([FromBody] BNBTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteBNBTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring BNB");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer Solana.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("solana/transfer")]
    public async Task<IActionResult> TransferSolana([FromBody] SolanaTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteSolanaTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring Solana");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer XRP.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("xrp/transfer")]
    public async Task<IActionResult> TransferXRP([FromBody] XRPTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteXRPTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring XRP");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer Cardano.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cardano/transfer")]
    public async Task<IActionResult> TransferCardano([FromBody] CardanoTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteCardanoTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring Cardano");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer Polkadot.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("polkadot/transfer")]
    public async Task<IActionResult> TransferPolkadot([FromBody] PolkadotTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecutePolkadotTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring Polkadot");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer Polygon.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("polygon/transfer")]
    public async Task<IActionResult> TransferPolygon([FromBody] PolygonTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecutePolygonTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring Polygon");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer USDT.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("stablecoin/usdt")]
    public async Task<IActionResult> TransferUSDT([FromBody] StablecoinTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteUSDTTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring USDT");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer USDC.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("stablecoin/usdc")]
    public async Task<IActionResult> TransferUSDC([FromBody] StablecoinTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteUSDCTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring USDC");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer DAI.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("stablecoin/dai")]
    public async Task<IActionResult> TransferDAI([FromBody] StablecoinTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteDAITransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring DAI");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Transfer CBDC.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cbdc/transfer")]
    public async Task<IActionResult> TransferCBDC([FromBody] CBDCTransferRequest request)
    {
        try
        {
            var result = await _blockchain.ExecuteCBDCTransferAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transferring CBDC");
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
            service = "blockchain",
            supported = new[] { "BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOT", "MATIC", "USDT", "USDC", "DAI", "CBDC" },
            timestamp = DateTime.UtcNow 
        });
    }
}
