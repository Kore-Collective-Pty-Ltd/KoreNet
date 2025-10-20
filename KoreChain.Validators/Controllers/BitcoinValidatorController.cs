using Microsoft.AspNetCore.Mvc;
using KoreChain.Validators.Services;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class BitcoinValidatorController : ControllerBase
    {
        private readonly IBitcoinCoreValidatorService _bitcoinCoreValidator;
        private readonly IBitcoinNodeService _bitcoinNodeService;

        public BitcoinValidatorController(
            IBitcoinCoreValidatorService bitcoinCoreValidator,
            IBitcoinNodeService bitcoinNodeService)
        {
            _bitcoinCoreValidator = bitcoinCoreValidator;
            _bitcoinNodeService = bitcoinNodeService;
        }

        [HttpPost("create-transaction")]
        public async Task<IActionResult> CreateTransaction([FromBody] CreateTransactionRequest request)
        {
            if (string.IsNullOrEmpty(request.ToAddress) || request.Amount <= 0)
            {
                return BadRequest(new { error = "Invalid request parameters" });
            }

            var result = await _bitcoinCoreValidator.CreateBitcoinCoreTransactionAsync(request.ToAddress, request.Amount);
            
            if (!result.Success)
            {
                return BadRequest(new { error = result.Error });
            }

            return Ok(result);
        }

        [HttpGet("validate-transaction/{txHash}")]
        public async Task<IActionResult> ValidateTransaction(string txHash)
        {
            if (string.IsNullOrEmpty(txHash))
            {
                return BadRequest(new { error = "Transaction hash is required" });
            }

            var result = await _bitcoinCoreValidator.ValidateTransactionAsync(txHash);
            
            if (!result.Success)
            {
                return BadRequest(new { error = result.Error });
            }

            return Ok(result);
        }

        [HttpGet("health")]
        public async Task<IActionResult> GetHealth()
        {
            var isRunning = await _bitcoinCoreValidator.IsValidatorRunningAsync();
            var nodeHealthy = await _bitcoinNodeService.IsNodeHealthyAsync();

            return Ok(new
            {
                validatorRunning = isRunning,
                nodeHealthy = nodeHealthy,
                status = isRunning && nodeHealthy ? "healthy" : "degraded"
            });
        }

        [HttpGet("node/status")]
        public async Task<IActionResult> GetNodeStatus()
        {
            try
            {
                var isHealthy = await _bitcoinNodeService.IsNodeHealthyAsync();
                
                if (!isHealthy)
                {
                    return Ok(new
                    {
                        status = "unhealthy",
                        blockHeight = 0
                    });
                }

                var blockCount = await _bitcoinNodeService.GetBlockCountAsync();
                var bestBlockHash = await _bitcoinNodeService.GetBestBlockHashAsync();

                return Ok(new
                {
                    status = "healthy",
                    blockHeight = blockCount,
                    bestBlockHash = bestBlockHash
                });
            }
            catch (Exception ex)
            {
                return Ok(new
                {
                    status = "error",
                    error = ex.Message,
                    blockHeight = 0
                });
            }
        }

        [HttpPost("send-raw-transaction")]
        public async Task<IActionResult> SendRawTransaction([FromBody] SendRawTransactionRequest request)
        {
            if (string.IsNullOrEmpty(request.RawTransaction))
            {
                return BadRequest(new { error = "Raw transaction is required" });
            }

            try
            {
                var txHash = await _bitcoinNodeService.SendRawTransactionAsync(request.RawTransaction);
                return Ok(new { txHash = txHash, success = true });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, success = false });
            }
        }
    }

    public class CreateTransactionRequest
    {
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
    }

    public class SendRawTransactionRequest
    {
        public string RawTransaction { get; set; } = string.Empty;
    }
}
