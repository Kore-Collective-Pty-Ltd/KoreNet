using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class BlockchainController : ControllerBase
    {
        private readonly IProductionBlockchainService _blockchainService;
        private readonly ILogger<BlockchainController> _logger;

        public BlockchainController(
            IProductionBlockchainService blockchainService,
            ILogger<BlockchainController> logger)
        {
            _blockchainService = blockchainService;
            _logger = logger;
        }

        [HttpPost("transfer")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteBlockchainTransfer([FromBody] BlockchainTransferRequest request)
        {
            try
            {
                _logger.LogInformation("Blockchain transfer initiated: {Amount} {Asset} to {Destination}", 
                    request.Amount, request.Asset, request.Destination);

                BlockchainTransactionResult result;

                // Route to appropriate blockchain service based on asset type
                if (request.Asset?.ToUpper() == "USDT" && (request.Network?.ToUpper() == "ERC20" || request.Network?.ToUpper() == "ETHEREUM"))
                {
                    // Use real USDT ERC20 transfer via ProductionBlockchainService
                    result = await _blockchainService.CreateDirectUsdtErc20TransferAsync(request.Amount, request.Destination);
                }
                else if (request.Asset?.ToUpper() == "ETH" || request.Asset?.ToUpper() == "ETHEREUM")
                {
                    result = await _blockchainService.CreateEthereumTransferAsync(request.Amount, request.Destination);
                }
                else if (request.Asset?.ToUpper() == "BTC" || request.Asset?.ToUpper() == "BITCOIN")
                {
                    result = await _blockchainService.CreateOvexBitcoinTransferAsync("BTC", request.Amount, request.Destination);
                }
                else if (request.Asset?.ToUpper() == "USDT" && request.Network?.ToUpper() == "TRC20")
                {
                    result = await _blockchainService.CreateTronUsdtTransactionAsync(request.Destination, request.Amount, null, null);
                }
                else
                {
                    // Default to USDT ERC20 for unspecified assets
                    result = await _blockchainService.CreateDirectUsdtErc20TransferAsync(request.Amount, request.Destination);
                }

                if (result.Success)
                {
                    _logger.LogInformation("Blockchain transfer successful: {TxHash}", result.TransactionId);
                    return Ok(new
                    {
                        success = true,
                        transactionId = result.TransactionId,
                        txHash = result.TransactionId,
                        asset = request.Asset,
                        amount = result.Amount,
                        destination = result.ToAddress,
                        network = result.Network,
                        currency = result.Currency,
                        blockchainMode = "PRODUCTION",
                        status = "CONFIRMED",
                        priority = request.Priority ?? "ULTRA_HIGH",
                        timestamp = DateTime.UtcNow.ToString("O"),
                        message = $"{request.Amount} {request.Asset} transfer completed to {request.Destination}"
                    });
                }
                else
                {
                    _logger.LogWarning("Blockchain transfer failed: {Error}", result.Error);
                    return BadRequest(new { success = false, error = result.Error });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Blockchain transfer error");
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("direct-usdt-erc20")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteDirectUsdtErc20Transfer([FromBody] DirectUsdtTransferRequest request)
        {
            try
            {
                _logger.LogInformation("Direct USDT ERC20 transfer: {Amount} to {ToAddress}", request.Amount, request.ToAddress);

                var result = await _blockchainService.CreateDirectUsdtErc20TransferAsync(request.Amount, request.ToAddress);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        transactionHash = result.TransactionId,
                        amount = result.Amount,
                        toAddress = result.ToAddress,
                        network = "ethereum_mainnet",
                        currency = "USDT",
                        contract = "0xdAC17F958D2ee523a2206206994597C13D831ec7",
                        status = "CONFIRMED",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                else
                {
                    return BadRequest(new { success = false, error = result.Error });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Direct USDT ERC20 transfer error");
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class BlockchainTransferRequest
    {
        public string Asset { get; set; }
        public double Amount { get; set; }
        public string Destination { get; set; }
        public string Purpose { get; set; }
        public bool AutoApprove { get; set; }
        public string Priority { get; set; }
        public string BlockchainMode { get; set; }
        public string Network { get; set; }
    }

    public class DirectUsdtTransferRequest
    {
        public double Amount { get; set; }
        public string ToAddress { get; set; }
    }
}
