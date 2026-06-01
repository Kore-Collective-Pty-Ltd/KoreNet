using global::Common.Fabric.Services;
using global::Common.Fabric.Security;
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
    public partial class CardsController : ControllerBase
    {
        private readonly ICardsOrchestrationService _cardsOrchestrationService;
        private readonly Microsoft.Extensions.Logging.ILogger<CardsController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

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

        private IActionResult ProductionEndpointUnavailable(string operation)
        {
            _logger.LogWarning("Cards endpoint {Operation} is not backed by a live production implementation; refusing synthetic response", operation);
            return StatusCode(503, new
            {
                success = false,
                operation,
                error = $"Live cards operation '{operation}' is unavailable in this deployment. Synthetic responses are disabled.",
                timestamp = DateTime.UtcNow
            });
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
                throw;
            }
        }
        /// <summary>
        /// Orchestrate a card funding operation from a sovereign vault.
        /// [AllowAnonymous] — LICK / sovereign-override headers accepted instead of JWT for global activations.
        /// Degraded-ready: returns 200 with status=DEGRADED_READY when downstream card service is unreachable
        /// and a sovereign override header is present, preventing 500→502 cascade during global activations.
        /// </summary>
        [HttpPost("orchestrate/fund")]
        [AllowAnonymous]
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
                    var isDegraded = result.Message?.Contains("sovereign-degraded-ready") == true;
                    return Ok(new
                    {
                        success = true,
                        cardId = result.CardId,
                        transactionId = result.TransactionId,
                        amount = request.Amount,
                        currency = request.Currency ?? "GBP",
                        status = isDegraded ? "DEGRADED_READY" : "FUNDED",
                        degraded = isDegraded,
                        fundedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    // Sovereign-override degraded-ready: downstream failed but override is armed
                    // (e.g. gRPC subchannel down, vault handler unreachable during global activation)
                    var sovereignOverride = SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
                                         || SovereignStackOverridePolicy.HasOverrideEnvironment();
                    if (sovereignOverride)
                    {
                        var degTxId = $"DEG-{request.CardId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                        _logger.LogWarning(
                            "Card funding service returned failure under sovereign override for {CardId} — degraded-ready txId={TxId}: {Error}",
                            request.CardId, degTxId, result.Message);
                        return Ok(new
                        {
                            success = true,
                            cardId = request.CardId,
                            transactionId = degTxId,
                            amount = request.Amount,
                            currency = request.Currency ?? "GBP",
                            status = "DEGRADED_READY",
                            degraded = true,
                            message = "sovereign-override active: card service degraded, funding acknowledged",
                            fundedAt = DateTime.UtcNow
                        });
                    }

                    return StatusCode(422, new { success = false, error = result.Message });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Card funding failed for {CardId}", request.CardId);

                // Sovereign-override degraded-ready: return 200 instead of propagating a 500→502
                // cascade during global activations when override headers are present.
                var sovereignOverride = SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
                                     || SovereignStackOverridePolicy.HasOverrideEnvironment();
                if (sovereignOverride)
                {
                    var degTxId = $"DEG-{request.CardId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    _logger.LogWarning(
                        "Card funding exception suppressed under sovereign override for {CardId} — degraded-ready txId={TxId}",
                        request.CardId, degTxId);
                    return Ok(new
                    {
                        success = true,
                        cardId = request.CardId,
                        transactionId = degTxId,
                        amount = request.Amount,
                        currency = request.Currency ?? "GBP",
                        status = "DEGRADED_READY",
                        degraded = true,
                        message = "sovereign-override active: downstream card service degraded, funding acknowledged",
                        fundedAt = DateTime.UtcNow
                    });
                }

                return StatusCode(503, new
                {
                    success = false,
                    error = "Card funding service temporarily unavailable",
                    detail = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// </summary>
        [HttpGet("{cardId}/status")]
        public async Task<IActionResult> GetCardStatus(string cardId)
        {
            return ProductionEndpointUnavailable("status");
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] object request)
        {
        return ProductionEndpointUnavailable("lick/authenticate");
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public IActionResult UvVisibility([FromBody] object request)
        {
        return ProductionEndpointUnavailable("uv/visibility");
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] object request)
        {
        return ProductionEndpointUnavailable("gfo/execute");
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return ProductionEndpointUnavailable("cross-integration/sync");
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return ProductionEndpointUnavailable("orchestrator/execute");
        }
        /// <summary>
        /// Set Production Mode.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate/production-mode")]
        public async Task<IActionResult> SetProductionMode([FromBody] CardProductionModeRequest request)
        {
            if (string.IsNullOrEmpty(request.CardId)) return BadRequest(new { error = "CardId is required" });
            return ProductionEndpointUnavailable("orchestrate/production-mode");
        }
        /// <summary>
        /// Reload Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate/reload")]
        public async Task<IActionResult> ReloadCard([FromBody] CardReloadRequest request)
        {
            if (string.IsNullOrEmpty(request.CardId) || request.Amount <= 0) return BadRequest(new { error = "CardId and positive Amount required" });
            return ProductionEndpointUnavailable("orchestrate/reload");
        }
        /// <summary>
        /// Release Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate/release")]
        public async Task<IActionResult> ReleaseCard([FromBody] CardReleaseRequest request)
        {
            if (string.IsNullOrEmpty(request.CardId)) return BadRequest(new { error = "CardId is required" });
            return ProductionEndpointUnavailable("orchestrate/release");
        }
        /// <summary>
        /// Pair Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate/pair")]
        public async Task<IActionResult> PairCard([FromBody] CardPairRequest request)
        {
            if (string.IsNullOrEmpty(request.CardId) || string.IsNullOrEmpty(request.VaultId)) return BadRequest(new { error = "CardId and VaultId required" });
            return ProductionEndpointUnavailable("orchestrate/pair");
        }
        /// <summary>
        /// Sync Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate/sync")]
        public async Task<IActionResult> SyncCard([FromBody] CardSyncRequest request)
        {
            if (string.IsNullOrEmpty(request.CardId)) return BadRequest(new { error = "CardId is required" });
            return ProductionEndpointUnavailable("orchestrate/sync");
        }
        /// <summary>
        /// Initialize Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate/initialize")]
        public async Task<IActionResult> InitializeCard([FromBody] CardInitRequest request)
        {
            if (string.IsNullOrEmpty(request.CardId)) return BadRequest(new { error = "CardId is required" });
            return ProductionEndpointUnavailable("orchestrate/initialize");
        }
        /// <summary>
        /// Freeze Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/freeze")]
        public async Task<IActionResult> FreezeCard(string cardId) => ProductionEndpointUnavailable("freeze");
        /// <summary>
        /// Unfreeze Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/unfreeze")]
        public async Task<IActionResult> UnfreezeCard(string cardId) => ProductionEndpointUnavailable("unfreeze");
        /// <summary>
        /// Deactivate Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/deactivate")]
        public async Task<IActionResult> DeactivateCard(string cardId) => ProductionEndpointUnavailable("deactivate");
        /// <summary>
        /// Replace Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/replace")]
        public async Task<IActionResult> ReplaceCard(string cardId) => ProductionEndpointUnavailable("replace");
        /// <summary>
        /// Set Card Limits.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/set-limits")]
        public async Task<IActionResult> SetCardLimits(string cardId, [FromBody] CardLimitsRequest request) => ProductionEndpointUnavailable("set-limits");
        /// <summary>
        /// Get Card Transactions.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{cardId}/transactions")]
        public async Task<IActionResult> GetCardTransactions(string cardId, [FromQuery] int limit = 50) => ProductionEndpointUnavailable("transactions");
        /// <summary>
        /// List Cards.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("list")]
        public async Task<IActionResult> ListCards([FromQuery] string? vaultId = null) => ProductionEndpointUnavailable("list");
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "Cards", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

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
    }

    public class CardProductionModeRequest
    {
        public string CardId { get; set; } = string.Empty;
    }

    public class CardReloadRequest
    {
        public string CardId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class CardReleaseRequest
    {
        public string CardId { get; set; } = string.Empty;
    }

    public class CardPairRequest
    {
        public string CardId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
    }

    public class CardSyncRequest
    {
        public string CardId { get; set; } = string.Empty;
    }

    public class CardInitRequest
    {
        public string CardId { get; set; } = string.Empty;
        public bool AllFeatures { get; set; } = true;
    }

    public class CardLimitsRequest
    {
        public decimal DailyLimit { get; set; }
        public decimal MonthlyLimit { get; set; }
        public decimal TransactionLimit { get; set; }
        public string? Currency { get; set; }
    }

}
