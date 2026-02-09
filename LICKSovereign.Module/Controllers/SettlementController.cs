using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class SettlementController : ControllerBase
    {
        private readonly ILogger<SettlementController> _logger;
        private readonly ISovereignOnboardingService _onboardingService;

        public SettlementController(
            ILogger<SettlementController> logger,
            ISovereignOnboardingService onboardingService)
        {
            _logger = logger;
            _onboardingService = onboardingService;
        }

        [HttpPost("test")]
        public async Task<ActionResult<SettlementTestResponse>> ProcessSettlementTest(
            [FromBody] SettlementTestRequest request)
        {
            _logger.LogInformation("Settlement test request: {Amount} {Currency}", request.Amount, request.Currency);

            try
            {
                var response = await _onboardingService.ProcessSettlementTestAsync(request);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing settlement test");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }
    }
}
