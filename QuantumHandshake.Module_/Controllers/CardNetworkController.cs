using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using QuantumHandshake.Module.Services;
using System;
using System.Threading.Tasks;

namespace QuantumHandshake.Module.Controllers
{
    [ApiController]
    [Route("api/v1/card-networks")]
    public class CardNetworkController : ControllerBase
    {
        private readonly ILogger<CardNetworkController> _logger;
        private readonly ICardNetworkApiService _cardNetworkService;

        public CardNetworkController(
            ILogger<CardNetworkController> logger,
            ICardNetworkApiService cardNetworkService)
        {
            _logger = logger;
            _cardNetworkService = cardNetworkService;
        }

        /// <summary>
        /// Check Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        public async Task<IActionResult> CheckHealth()
        {
            try
            {
                _logger.LogInformation("Checking card network API health");

                var results = await _cardNetworkService.ValidateAllNetworksAsync();

                var response = new
                {
                    timestamp = DateTime.UtcNow,
                    networks = results,
                    allHealthy = !results.ContainsValue(false)
                };

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking card network health");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Validate Visa.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("visa/validate")]
        public async Task<IActionResult> ValidateVisa()
        {
            try
            {
                var result = await _cardNetworkService.ValidateVisaConnectionAsync();
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Visa connection");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Validate Master Card.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("mastercard/validate")]
        public async Task<IActionResult> ValidateMasterCard()
        {
            try
            {
                var result = await _cardNetworkService.ValidateMasterCardConnectionAsync();
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating MasterCard connection");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Validate Amex.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("amex/validate")]
        public async Task<IActionResult> ValidateAmex()
        {
            try
            {
                var result = await _cardNetworkService.ValidateAmexConnectionAsync();
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Amex connection");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }
    }
}
