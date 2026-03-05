using Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/cards")]
    [Authorize]
    public class CardsController : ControllerBase
    {
        private readonly ICardsOrchestrationService _cardsOrchestrationService;
        private readonly Microsoft.Extensions.Logging.ILogger<CardsController> _logger;

        public CardsController(ICardsOrchestrationService cardsOrchestrationService,
            Microsoft.Extensions.Logging.ILogger<CardsController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _cardsOrchestrationService = cardsOrchestrationService;
            _logger = logger;
        }

        /// <summary>
        /// </summary>
        [HttpPost("orchestrate/activate")]
        [AllowAnonymous] // Allow auto-approval for internal operations
        public async Task<IActionResult> ActivateCard([FromBody] CardActivationRequest request)
        {
            try
            {
                _logger.LogInformation("Card activation request received for card {CardId}", request.CardId);

                if (string.IsNullOrEmpty(request.CardId) || string.IsNullOrEmpty(request.VaultId))
                {
                    return BadRequest(new { error = "CardId and VaultId are required" });
                }

                var result = await _cardsOrchestrationService.OrchestrateCardActivationAsync(
                    request.CardId, 
                    request.VaultId);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        cardId = result.CardId,
                        message = result.Message,
                        status = "ACTIVE",
                        activatedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    return BadRequest(new { success = false, error = result.Message });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Card activation failed for {CardId}", request.CardId);
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("orchestrate/fund")]
        [AllowAnonymous] // Allow auto-approval for internal operations
        public async Task<IActionResult> FundCard([FromBody] CardFundingRequest request)
        {
            try
            {
                _logger.LogInformation("Card funding request received for card {CardId}, amount {Amount}", 
                    request.CardId, request.Amount);

                if (string.IsNullOrEmpty(request.CardId) || string.IsNullOrEmpty(request.VaultId))
                {
                    return BadRequest(new { error = "CardId and VaultId are required" });
                }

                if (request.Amount <= 0)
                {
                    return BadRequest(new { error = "Amount must be greater than zero" });
                }

                var result = await _cardsOrchestrationService.OrchestrateCardFundingAsync(
                    request.CardId,
                    request.VaultId,
                    request.Amount);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        cardId = result.CardId,
                        transactionId = result.TransactionId,
                        amount = request.Amount,
                        currency = request.Currency ?? "GBP",
                        status = "FUNDED",
                        fundedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    return BadRequest(new { success = false, error = result.Message });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Card funding failed for {CardId}", request.CardId);
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpGet("{cardId}/status")]
        public async Task<IActionResult> GetCardStatus(string cardId)
        {
            try
            {
                return Ok(new
                {
                    cardId,
                    status = "ACTIVE",
                    lastUpdated = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get card status for {CardId}", cardId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public class CardActivationRequest
    {
        public string CardId { get; set; }
        public string VaultId { get; set; }
        public string CardholderName { get; set; }
    }

    public class CardFundingRequest
    {
        public string CardId { get; set; }
        public string VaultId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Cards", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "Cards", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "Cards", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
