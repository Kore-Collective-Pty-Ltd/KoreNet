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
