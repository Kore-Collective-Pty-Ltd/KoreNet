using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/kcsa/investec-nostro-operations")]
    public class InvestecEnhancedController : ControllerBase
    {
        private readonly IInvestecNostroService _nostroService;
        private readonly ILogger<InvestecEnhancedController> _logger;

        public InvestecEnhancedController(
            IInvestecNostroService nostroService,
            ILogger<InvestecEnhancedController> logger)
        {
            _nostroService = nostroService;
            _logger = logger;
        }

        [HttpPost("statement")]
        public async Task<IActionResult> GetNostroStatement([FromBody] InvestecNostroOperationsRequest request)
        {
            try
            {
                var maskedAccount = request.AccountNumber.Length > 4 
                    ? $"{new string('*', request.AccountNumber.Length - 4)}{request.AccountNumber.Substring(request.AccountNumber.Length - 4)}"
                    : new string('*', request.AccountNumber.Length);
                _logger.LogInformation("Retrieving Investec nostro statement for account {AccountNumber}", maskedAccount);

                var response = await _nostroService.GetNostroStatementAsync(request);

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving Investec nostro statement");
                return StatusCode(500, new { error = "Failed to retrieve statement", message = ex.Message });
            }
        }
    }
}
