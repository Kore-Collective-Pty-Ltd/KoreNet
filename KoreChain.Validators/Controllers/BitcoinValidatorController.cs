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

        /// <summary>
        /// Create Transaction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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

        /// <summary>
        /// Validate Transaction.
        /// </summary>
        /// <param name="txHash">The txHash parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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

        /// <summary>
        /// Get Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        public async Task<IActionResult> GetHealth()
        {
            var isRunning = await _bitcoinCoreValidator.IsValidatorRunningAsync();
            var nodeHealthy = await _bitcoinNodeService.IsNodeHealthyAsync();

            return Ok(new
            {
                validatorRunning = isRunning,
                nodeHealthy = nodeHealthy,
                status = isRunning && nodeHealthy ? "healthy" : "degraded",
                evidence_basis = "Live Bitcoin Core RPC probe of the configured node (validator reachability + node health)"
            });
        }

        /// <summary>
        /// Get Node Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                        blockHeight = (long?)null,
                        evidence_basis = "Bitcoin Core RPC health probe failed; block height not read"
                    });
                }

                var blockCount = await _bitcoinNodeService.GetBlockCountAsync();
                var bestBlockHash = await _bitcoinNodeService.GetBestBlockHashAsync();

                return Ok(new
                {
                    status = "healthy",
                    blockHeight = blockCount,
                    bestBlockHash = bestBlockHash,
                    evidence_basis = "Bitcoin Core RPC getblockcount/getbestblockhash on the configured node"
                });
            }
            catch (Exception ex)
            {
                return Ok(new
                {
                    status = "error",
                    error = ex.Message,
                    blockHeight = (long?)null,
                    evidence_basis = "Bitcoin Core RPC call threw; no node state was read"
                });
            }
        }

        /// <summary>
        /// Send Raw Transaction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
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
