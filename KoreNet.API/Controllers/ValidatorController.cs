using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class ValidatorController : ControllerBase
    {
        private readonly KoreChain.Validators.Services.IValidatorCoordinatorService _validatorCoordinator;

        public ValidatorController(KoreChain.Validators.Services.IValidatorCoordinatorService validatorCoordinator)
        {
            _validatorCoordinator = validatorCoordinator;
        }

        [HttpGet("health")]
        public async Task<IActionResult> GetValidatorHealth()
        {
            try
            {
                var status = await _validatorCoordinator.GetValidatorHealthAsync();
                
                if (status.IsHealthy)
                {
                    return Ok(new 
                    { 
                        success = true,
                        message = "All validators are healthy",
                        validators = status,
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    return StatusCode(503, new 
                    { 
                        success = false,
                        message = "Some validators are unhealthy",
                        validators = status,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                return StatusCode(500, new 
                { 
                    success = false,
                    message = "Error checking validator health",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        [HttpGet("health/simple")]
        public async Task<IActionResult> GetSimpleValidatorHealth()
        {
            try
            {
                var healthStatus = await _validatorCoordinator.GetValidatorHealthAsync();
                var isHealthy = healthStatus.IsHealthy;
                
                return Ok(new 
                { 
                    success = true,
                    healthy = isHealthy,
                    message = isHealthy ? "All validators operational" : "Some validators offline",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new 
                { 
                    success = false,
                    healthy = false,
                    message = "Error checking validator health",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        [HttpPost("test-transaction")]
        public async Task<IActionResult> TestTransaction([FromBody] TestTransactionRequest request)
        {
            try
            {
                if (request == null || string.IsNullOrEmpty(request.Network) || 
                    string.IsNullOrEmpty(request.ToAddress) || string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new 
                    { 
                        success = false, 
                        message = "Invalid request parameters",
                        timestamp = DateTime.UtcNow
                    });
                }

                var result = await _validatorCoordinator.CreateTransactionAsync(
                    request.Network, request.ToAddress, request.Amount, request.Currency);
                
                if (result.Success)
                {
                    return Ok(new 
                    { 
                        success = true, 
                        transactionHash = result.TransactionHash,
                        blockNumber = result.BlockNumber,
                        gasUsed = result.GasUsed,
                        network = request.Network,
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    return BadRequest(new 
                    { 
                        success = false, 
                        error = result.Error,
                        network = request.Network,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                return StatusCode(500, new 
                { 
                    success = false,
                    message = "Error executing test transaction",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        [HttpPost("tron/transfer")]
        public async Task<IActionResult> ExecuteTronTransfer([FromBody] ValidatorTransferRequest request)
        {
            try
            {
                if (request == null || request.Amount <= 0 || string.IsNullOrEmpty(request.ToAddress))
                {
                    return BadRequest(new 
                    { 
                        success = false, 
                        message = "Invalid transfer parameters",
                        timestamp = DateTime.UtcNow
                    });
                }

                var result = await _validatorCoordinator.CreateTransactionAsync(
                    "Tron", request.ToAddress, request.Amount, request.Currency ?? "USDT");
                
                if (result.Success)
                {
                    return Ok(new 
                    { 
                        success = true, 
                        transactionHash = result.TransactionHash,
                        amount = request.Amount,
                        currency = request.Currency ?? "USDT",
                        toAddress = request.ToAddress,
                        blockchain = "Tron",
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    return BadRequest(new 
                    { 
                        success = false, 
                        error = result.Error,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                return StatusCode(500, new 
                { 
                    success = false,
                    message = "Error executing Tron transfer",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        [HttpPost("ethereum/transfer")]
        public async Task<IActionResult> ExecuteEthereumTransfer([FromBody] ValidatorTransferRequest request)
        {
            try
            {
                if (request == null || request.Amount <= 0 || string.IsNullOrEmpty(request.ToAddress))
                {
                    return BadRequest(new 
                    { 
                        success = false, 
                        message = "Invalid transfer parameters",
                        timestamp = DateTime.UtcNow
                    });
                }

                var result = await _validatorCoordinator.CreateTransactionAsync(
                    "Ethereum", request.ToAddress, request.Amount, request.Currency ?? "USDT");
                
                if (result.Success)
                {
                    return Ok(new 
                    { 
                        success = true, 
                        transactionHash = result.TransactionHash,
                        amount = request.Amount,
                        currency = request.Currency ?? "USDT",
                        ovexIntegration = request.TransferType == "vault_to_ovex" ? "enabled" : "standard",
                        blockchain = "Ethereum",
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    return BadRequest(new 
                    { 
                        success = false, 
                        error = result.Error,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                return StatusCode(500, new 
                { 
                    success = false,
                    message = "Error executing Ethereum transfer",
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }
    }

    public class TestTransactionRequest
    {
        public string Network { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class ValidatorTransferRequest
    {
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public string Blockchain { get; set; } = string.Empty;
        public string TransferType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }
}
