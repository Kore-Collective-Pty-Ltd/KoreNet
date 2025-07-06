using Microsoft.AspNetCore.Mvc;
using KoreChain.Validators.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class ValidatorController : ControllerBase
    {
        private readonly IValidatorCoordinatorService _validatorCoordinator;

        public ValidatorController(IValidatorCoordinatorService validatorCoordinator)
        {
            _validatorCoordinator = validatorCoordinator;
        }

        [HttpGet("health")]
        public async Task<IActionResult> GetValidatorHealth()
        {
            var isHealthy = await _validatorCoordinator.AreValidatorsHealthyAsync();
            
            if (isHealthy)
            {
                return Ok(new { status = "healthy", validators = new { ethereum = "running", tron = "running" } });
            }
            else
            {
                return StatusCode(503, new { status = "unhealthy", message = "One or more validators are not responding" });
            }
        }

        [HttpPost("test-transaction")]
        public async Task<IActionResult> TestTransaction([FromBody] TestTransactionRequest request)
        {
            var result = await _validatorCoordinator.ExecuteBlockchainTransactionAsync(
                request.Network, request.ToAddress, request.Amount, request.Currency);
            
            if (result.Success)
            {
                return Ok(new { success = true, transactionHash = result.TransactionHash });
            }
            else
            {
                return BadRequest(new { success = false, error = result.Error });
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
