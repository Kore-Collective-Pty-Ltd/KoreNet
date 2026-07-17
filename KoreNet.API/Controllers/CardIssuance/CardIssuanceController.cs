using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using CardIssuanceSvc = Fabric.Data.Services.CardIssuance;

namespace KoreNet.API.Controllers.CardIssuance
{
    /// <summary>
    /// API controller for card issuance and lifecycle management.
    /// Supports multiple card networks (MASTERCARD, VISA) and product tiers (WORLD_ELITE, INFINITE, etc.).
    /// </summary>
    [ApiController]
    [Route("api/v1/cards")]
    [Authorize]
    public class CardIssuanceController : ControllerBase
    {
        private readonly CardIssuanceSvc.IKoreOneCardIssuanceService _cardIssuanceService;
        private readonly ILogger<CardIssuanceController> _logger;

        public CardIssuanceController(
            CardIssuanceSvc.IKoreOneCardIssuanceService cardIssuanceService,
            ILogger<CardIssuanceController> logger)
        {
            _cardIssuanceService = cardIssuanceService;
            _logger = logger;
        }

        /// <summary>
        /// Issue a new KoreOne card. Supports MASTERCARD and VISA networks with multiple product tiers.
        /// </summary>
        [HttpPost("issue")]
        [ProducesResponseType(typeof(CardIssuanceSvc.IssueCardResult), 201)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> IssueCard([FromBody] IssueCardApiRequest request)
        {
            _logger.LogInformation("Issuing card for KoreID {KoreId}, Type={CardType}", request.CardholderKoreId, request.CardType);

            if (!ModelState.IsValid)
            {
                return BadRequest(new ErrorResponse { Error = "Invalid request", ErrorCode = "INVALID_REQUEST" });
            }

            var serviceRequest = new CardIssuanceSvc.IssueCardRequest
            {
                CardholderKoreId = request.CardholderKoreId,
                CardType = request.CardType,
                Scheme = request.Scheme,
                ProductTier = request.ProductTier,
                CardStockItemId = request.CardStockItemId,
                LimitsProfileId = request.LimitsProfileId,
                CardholderNameEncrypted = request.CardholderNameEncrypted,
                BillingAddressEncrypted = request.BillingAddressEncrypted,
                ShippingAddressEncrypted = request.ShippingAddressEncrypted,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp,
                LickVariant = request.LickVariant
            };

            var result = await _cardIssuanceService.IssueCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_ISSUANCE_FAILED" });
            }

            return CreatedAtAction(nameof(GetCardStatus), new { cardId = result.ExternalCardId }, result);
        }

        /// <summary>
        /// Activate an issued card. Starts the 72-hour dampening window.
        /// </summary>
        [HttpPost("{cardId}/activate")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ActivateCardResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> ActivateCard(string cardId, [FromBody] ActivateCardApiRequest request)
        {
            _logger.LogInformation("Activating card {CardId}", cardId);

            var serviceRequest = new CardIssuanceSvc.ActivateCardRequest
            {
                ExternalCardId = cardId,
                ActivationCode = request.ActivationCode,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp,
                LickVariant = request.LickVariant
            };

            var result = await _cardIssuanceService.ActivateCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "ACTIVATION_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Suspend a card.
        /// </summary>
        [HttpPost("{cardId}/suspend")]
        [ProducesResponseType(typeof(CardIssuanceSvc.SuspendCardResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> SuspendCard(string cardId, [FromBody] SuspendCardApiRequest request)
        {
            _logger.LogInformation("Suspending card {CardId}: {Reason}", cardId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.SuspendCardRequest
            {
                ExternalCardId = cardId,
                Reason = request.Reason,
                InitiatedBy = request.InitiatedBy,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.SuspendCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "SUSPENSION_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Unsuspend a card.
        /// </summary>
        [HttpPost("{cardId}/unsuspend")]
        [ProducesResponseType(typeof(CardIssuanceSvc.UnsuspendCardResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> UnsuspendCard(string cardId, [FromBody] UnsuspendCardApiRequest request)
        {
            _logger.LogInformation("Unsuspending card {CardId}", cardId);

            var serviceRequest = new CardIssuanceSvc.UnsuspendCardRequest
            {
                ExternalCardId = cardId,
                Reason = request.Reason,
                ApprovedBy = request.ApprovedBy,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.UnsuspendCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "UNSUSPENSION_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Close a card permanently.
        /// </summary>
        [HttpPost("{cardId}/close")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CloseCardResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> CloseCard(string cardId, [FromBody] CloseCardApiRequest request)
        {
            _logger.LogInformation("Closing card {CardId}: {Reason}", cardId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.CloseCardRequest
            {
                ExternalCardId = cardId,
                Reason = request.Reason,
                RequestedBy = request.RequestedBy,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.CloseCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "CLOSURE_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Replace a card with a new one.
        /// </summary>
        [HttpPost("{cardId}/replace")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ReplaceCardResult), 201)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> ReplaceCard(string cardId, [FromBody] ReplaceCardApiRequest request)
        {
            _logger.LogInformation("Replacing card {CardId}: {Reason}", cardId, request.ReplacementReason);

            var serviceRequest = new CardIssuanceSvc.ReplaceCardRequest
            {
                ExternalCardId = cardId,
                ReplacementReason = request.ReplacementReason,
                NewCardStockItemId = request.NewCardStockItemId,
                TransferLimits = request.TransferLimits,
                TransferVaultBinding = request.TransferVaultBinding,
                ShippingAddressEncrypted = request.ShippingAddressEncrypted,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.ReplaceCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "REPLACEMENT_FAILED" });
            }

            return CreatedAtAction(nameof(GetCardStatus), new { cardId = result.NewExternalCardId }, result);
        }

        /// <summary>
        /// Get card status.
        /// </summary>
        [HttpGet("{cardId}/status")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CardStatusResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> GetCardStatus(string cardId)
        {
            _logger.LogInformation("Getting card status: {CardId}", cardId);

            var result = await _cardIssuanceService.GetCardStatusAsync(cardId);

            if (!result.Success)
            {
                return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Get card details.
        /// </summary>
        [HttpGet("{cardId}")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CardDetailsResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> GetCardDetails(string cardId)
        {
            _logger.LogInformation("Getting card details: {CardId}", cardId);

            var result = await _cardIssuanceService.GetCardDetailsAsync(cardId);

            if (!result.Success)
            {
                return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Freeze a card via Sentinel controls.
        /// </summary>
        [HttpPost("{cardId}/freeze")]
        [ProducesResponseType(typeof(CardIssuanceSvc.SuspendCardResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> FreezeCard(string cardId, [FromBody] FreezeCardApiRequest request)
        {
            _logger.LogInformation("Freezing card {CardId} via Sentinel: {Reason}", cardId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.SuspendCardRequest
            {
                ExternalCardId = cardId,
                Reason = $"SENTINEL_FREEZE: {request.Reason}",
                InitiatedBy = request.InitiatedBy ?? "SENTINEL",
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.SuspendCardAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "CARD_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "FREEZE_FAILED" });
            }

            return Ok(result);
        }
    }

    // API Request Models
    public class IssueCardApiRequest
    {
        public string? CardholderKoreId { get; set; }
        public string CardType { get; set; } = "PHYSICAL";
        /// <summary>
        /// Card network/scheme: MASTERCARD or VISA. Defaults to MASTERCARD for backward compatibility.
        /// </summary>
        public string Scheme { get; set; } = "MASTERCARD";
        /// <summary>
        /// Product tier: WORLD_ELITE, INFINITE, BLACK, PLATINUM, SIGNATURE. Defaults to WORLD_ELITE.
        /// </summary>
        public string ProductTier { get; set; } = "WORLD_ELITE";
        public long? CardStockItemId { get; set; }
        public long? LimitsProfileId { get; set; }
        public string? CardholderNameEncrypted { get; set; }
        public string? BillingAddressEncrypted { get; set; }
        public string? ShippingAddressEncrypted { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }
    }

    public class ActivateCardApiRequest
    {
        public string? ActivationCode { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }
    }

    public class SuspendCardApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string? InitiatedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class UnsuspendCardApiRequest
    {
        public string? Reason { get; set; }
        public string? ApprovedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class CloseCardApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ReplaceCardApiRequest
    {
        public string ReplacementReason { get; set; } = string.Empty;
        public long? NewCardStockItemId { get; set; }
        public bool TransferLimits { get; set; } = true;
        public bool TransferVaultBinding { get; set; } = true;
        public string? ShippingAddressEncrypted { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class FreezeCardApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string? InitiatedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }
}
