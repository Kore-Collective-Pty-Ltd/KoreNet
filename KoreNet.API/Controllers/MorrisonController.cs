using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class MorrisonController : ControllerBase
    {
    private readonly ILogger<MorrisonController> _logger;
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;

        private readonly IMorrisonHandler _morrisonHandler;

        public MorrisonController(IMorrisonHandler morrisonHandler, ILogger<MorrisonController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

        _logger = logger;

            _morrisonHandler = morrisonHandler;
        }
        /// <summary>
        /// Issue Kore Black Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/issue-kore-black")]
        public async Task<IActionResult> IssueKoreBlackCard(Guid vaultId, [FromBody] MorrisonCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.IssueKoreBlackCardAsync(vaultId, request.CardholderName);
                return Ok(new
                {
                    cardId,
                    cardType = "kore_black",
                    cardholderName = request.CardholderName,
                    status = "issued",
                    provider = "Ultra Virtual Cards (Test)",
                    module = "Morrison"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Issue Ambient Black Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/issue-ambient-black")]
        public async Task<IActionResult> IssueAmbientBlackCard(Guid vaultId, [FromBody] MorrisonCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.IssueAmbientBlackCardAsync(vaultId, request.CardholderName);
                return Ok(new
                {
                    cardId,
                    cardType = "ambient_black",
                    cardholderName = request.CardholderName,
                    status = "issued",
                    provider = "Ultra Virtual Cards (Test)",
                    module = "Morrison"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Get Issued Cards.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/cards")]
        [AllowAnonymous]
        public async Task<IActionResult> GetIssuedCards(Guid vaultId)
        {
            try
            {
                var cards = await _morrisonHandler.GetIssuedCardsAsync(vaultId);
                return Ok(new { vaultId, cards, module = "Morrison" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Get Card Details.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cards/{cardId}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCardDetails(string cardId)
        {
            try
            {
                var cardDetails = await _morrisonHandler.GetCardDetailsAsync(cardId);
                return Ok(cardDetails);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Validate Card Issuance.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/validate-issuance")]
        [AllowAnonymous]
        public async Task<IActionResult> ValidateCardIssuance(Guid vaultId, [FromBody] ValidateIssuanceRequest request)
        {
            try
            {
                var isValid = await _morrisonHandler.ValidateCardIssuanceAsync(vaultId, request.CardType);
                return Ok(new { vaultId, cardType = request.CardType, isValid, module = "Morrison" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Pair Tyme Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/pair-tyme-card")]
        [AllowAnonymous]
        public async Task<IActionResult> PairTymeCard(Guid vaultId, [FromBody] PairTymeCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.PairTymeCardAsync(
                    vaultId,
                    request.CardNumber,
                    request.ExpiryDate,
                    request.CVV,
                    request.CardholderName
                );

                var syncResult = await _morrisonHandler.SyncTymeCardAsync(cardId, vaultId);
                var initResult = await _morrisonHandler.InitializeTymeCardAsync(cardId, vaultId);

                return Ok(new
                {
                    cardId,
                    cardType = "tyme_card",
                    cardholderName = request.CardholderName,
                    status = "paired_and_initialized",
                    provider = "TymeBank",
                    module = "Morrison",
                    synchronized = syncResult,
                    initialized = initResult,
                    bankAccount = "510-022-85785",
                    branchCode = "678910"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Pair Capitec Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/pair-capitec-card")]
        [AllowAnonymous]
        public async Task<IActionResult> PairCapitecCard(string vaultId, [FromBody] PairCapitecCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.PairCapitecCardAsync(
                    vaultId,
                    request.CardNumber,
                    request.ExpiryDate,
                    request.CVV,
                    request.CardholderName,
                    request.SavingsAccount
                );

                var syncResult = await _morrisonHandler.SyncCapitecCardAsync(cardId, vaultId);
                var initResult = await _morrisonHandler.InitializeCapitecCardAsync(cardId, vaultId);

                return Ok(new
                {
                    cardId,
                    cardType = "capitec_debit",
                    cardholderName = request.CardholderName,
                    status = "paired_and_initialized",
                    provider = "Capitec",
                    module = "Morrison",
                    custodian = "Bergman",
                    synchronized = syncResult,
                    initialized = initResult,
                    savingsAccount = request.SavingsAccount,
                    vaultId = vaultId,
                    primaryFundingSource = true
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Update Tyme Card3DS Phone.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cards/update-3ds-phone")]
        [AllowAnonymous]
        public async Task<IActionResult> UpdateTymeCard3DSPhone([FromBody] Update3DSPhoneRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.FindTymeCardByPanAsync(request.Last4Digits);
                var success = await _morrisonHandler.UpdateTymeCard3DSPhoneAsync(request.CardNumber, request.PhoneNumber);
                
                if (success)
                {
                    return Ok(new
                    {
                        cardId,
                        last4 = request.Last4Digits,
                        phoneNumber = request.PhoneNumber,
                        status = "updated",
                        provider = "TymeBank",
                        module = "Morrison",
                        updatedAt = DateTime.UtcNow,
                        message = "3D Secure phone number updated successfully"
                    });
                }
                else
                {
                    return BadRequest(new { error = "Failed to update 3D Secure phone number", module = "Morrison" });
                }
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Resync Tyme Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cards/{cardId}/resync")]
        [AllowAnonymous]
        public async Task<IActionResult> ResyncTymeCard(string cardId, [FromBody] ResyncCardRequest request)
        {
            try
            {
                var syncResult = await _morrisonHandler.SyncTymeCardAsync(cardId, request.VaultId);
                var initResult = await _morrisonHandler.InitializeTymeCardAsync(cardId, request.VaultId);

                return Ok(new
                {
                    cardId,
                    vaultId = request.VaultId,
                    synchronized = syncResult,
                    initialized = initResult,
                    status = "resynced",
                    provider = "TymeBank",
                    module = "Morrison",
                    resyncedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Load Tyme Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cards/{cardId}/load")]
        [AllowAnonymous]
        public async Task<IActionResult> LoadTymeCard(string cardId, [FromBody] LoadCardRequest request)
        {
            try
            {
                var success = await _morrisonHandler.LoadTymeCardAsync(cardId, request.VaultId, request.Amount, request.Currency);
                
                if (success)
                {
                    return Ok(new
                    {
                        cardId,
                        vaultId = request.VaultId,
                        amount = request.Amount,
                        currency = request.Currency,
                        status = "loaded",
                        provider = "TymeBank",
                        module = "Morrison",
                        loadedAt = DateTime.UtcNow,
                        message = $"Card loaded with {request.Amount:N2} {request.Currency}"
                    });
                }
                else
                {
                    return BadRequest(new { error = "Failed to load card", module = "Morrison" });
                }
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Get Card3DS Phone.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cards/{cardId}/3ds-phone")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCard3DSPhone(string cardId)
        {
            try
            {
                var phoneNumber = await _morrisonHandler.GetCard3DSPhoneAsync(cardId);
                
                if (!string.IsNullOrEmpty(phoneNumber))
                {
                    return Ok(new
                    {
                        cardId,
                        phoneNumber,
                        provider = "TymeBank",
                        module = "Morrison",
                        retrievedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    return NotFound(new { error = "3D Secure phone number not found for this card", cardId, module = "Morrison" });
                }
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }
        /// <summary>
        /// Test Morrison Module.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("test")]
        [AllowAnonymous]
        public IActionResult TestMorrisonModule()
        {
            return Ok(new
            {
                module = "Morrison",
                status = "Active",
                provider = "TymeBank Production",
                supportedCardTypes = new[] { "kore_black", "ambient_black", "tyme_card", "capitec_debit" },
                testMode = false,
                databasePersistence = true,
                timestamp = DateTime.UtcNow
            });
        }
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
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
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
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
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
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Morrison",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Morrison-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Morrison", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Morrison",
                timestamp = DateTime.UtcNow
            });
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
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Morrison",
                timestamp = DateTime.UtcNow
            });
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
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class MorrisonCardRequest
    {
        public string CardholderName { get; set; } = string.Empty;
    }

    public class ValidateIssuanceRequest
    {
        public string CardType { get; set; } = string.Empty;
    }

    public class PairTymeCardRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
    }

    public class PairCapitecCardRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public string SavingsAccount { get; set; } = string.Empty;
    }

    public class Update3DSPhoneRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string Last4Digits { get; set; } = string.Empty;
        public string PhoneNumber { get; set; } = string.Empty;
    }

    public class ResyncCardRequest
    {
        public Guid VaultId { get; set; }
    }

    public class LoadCardRequest
    {
        public Guid VaultId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";

}
}
