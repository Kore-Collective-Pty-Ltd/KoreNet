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
                var status = await _validatorCoordinator.GetValidatorHealthStatusAsync();
                
                if (status.OverallHealthy)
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
                var isHealthy = await _validatorCoordinator.AreValidatorsHealthyAsync();
                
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

                var result = await _validatorCoordinator.ExecuteBlockchainTransactionAsync(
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
    }

    public class TestTransactionRequest
    {
        public string Network { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }
}
