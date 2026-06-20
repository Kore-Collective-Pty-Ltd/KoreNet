using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using CardIssuanceSvc = Fabric.Data.Services.CardIssuance;

namespace KoreNet.API.Controllers.CardIssuance
{
    /// <summary>
    /// API controller for virtual card mirroring and wallet provisioning.
    /// KoreOne Global Black Mastercard World Elite program.
    /// </summary>
    [ApiController]
    [Route("api/v1/cards")]
    [Authorize]
    public class VirtualCardController : ControllerBase
    {
        private readonly CardIssuanceSvc.IVirtualCardMirroringService _virtualCardService;
        private readonly ILogger<VirtualCardController> _logger;

        public VirtualCardController(
            CardIssuanceSvc.IVirtualCardMirroringService virtualCardService,
            ILogger<VirtualCardController> logger)
        {
            _virtualCardService = virtualCardService;
            _logger = logger;
        }

        /// <summary>
        /// Create a virtual card mirror for a physical card.
        /// </summary>
        [HttpPost("{cardId}/virtual/create")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CreateVirtualCardResult), 201)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> CreateVirtualCard(string cardId, [FromBody] CreateVirtualCardApiRequest request)
        {
            _logger.LogInformation("Creating virtual card for physical card {CardId}", cardId);

            var serviceRequest = new CardIssuanceSvc.CreateVirtualCardRequest
            {
                PhysicalCardExternalId = cardId,
                WalletProvider = request.WalletProvider,
                WalletAccountId = request.WalletAccountId,
                DeviceType = request.DeviceType,
                DeviceName = request.DeviceName,
                DeviceId = request.DeviceId,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _virtualCardService.CreateVirtualCardAsync(serviceRequest);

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
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "VIRTUAL_CARD_CREATION_FAILED" });
            }

            return CreatedAtAction(nameof(GetMirrorGroupStatus), new { cardId }, result);
        }

        /// <summary>
        /// Provision virtual card to wallet (Apple Pay, Google Pay, Samsung Pay).
        /// </summary>
        [HttpPost("{cardId}/virtual/{virtualMirrorId}/provision")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ProvisionToWalletResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> ProvisionToWallet(string cardId, long virtualMirrorId, [FromBody] ProvisionToWalletApiRequest request)
        {
            _logger.LogInformation("Provisioning virtual card {VirtualMirrorId} to wallet {WalletProvider}", virtualMirrorId, request.WalletProvider);

            var serviceRequest = new CardIssuanceSvc.ProvisionToWalletRequest
            {
                VirtualMirrorId = virtualMirrorId,
                WalletProvider = request.WalletProvider,
                WalletAccountId = request.WalletAccountId,
                DeviceId = request.DeviceId,
                ActivationData = request.ActivationData,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _virtualCardService.ProvisionToWalletAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "VIRTUAL_MIRROR_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "PROVISIONING_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Suspend virtual token.
        /// </summary>
        [HttpPost("{cardId}/virtual/{virtualMirrorId}/suspend")]
        [ProducesResponseType(typeof(CardIssuanceSvc.SuspendVirtualTokenResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> SuspendVirtualToken(string cardId, long virtualMirrorId, [FromBody] SuspendVirtualTokenApiRequest request)
        {
            _logger.LogInformation("Suspending virtual token {VirtualMirrorId}: {Reason}", virtualMirrorId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.SuspendVirtualTokenRequest
            {
                VirtualMirrorId = virtualMirrorId,
                Reason = request.Reason,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _virtualCardService.SuspendVirtualTokenAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "VIRTUAL_MIRROR_NOT_FOUND" });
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
        /// Reactivate virtual token.
        /// </summary>
        [HttpPost("{cardId}/virtual/{virtualMirrorId}/reactivate")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ReactivateVirtualTokenResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> ReactivateVirtualToken(string cardId, long virtualMirrorId, [FromBody] ReactivateVirtualTokenApiRequest request)
        {
            _logger.LogInformation("Reactivating virtual token {VirtualMirrorId}", virtualMirrorId);

            var serviceRequest = new CardIssuanceSvc.ReactivateVirtualTokenRequest
            {
                VirtualMirrorId = virtualMirrorId,
                Reason = request.Reason,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _virtualCardService.ReactivateVirtualTokenAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "VIRTUAL_MIRROR_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "REACTIVATION_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Deactivate virtual token permanently.
        /// </summary>
        [HttpPost("{cardId}/virtual/{virtualMirrorId}/deactivate")]
        [ProducesResponseType(typeof(CardIssuanceSvc.DeactivateVirtualTokenResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> DeactivateVirtualToken(string cardId, long virtualMirrorId, [FromBody] DeactivateVirtualTokenApiRequest request)
        {
            _logger.LogInformation("Deactivating virtual token {VirtualMirrorId}: {Reason}", virtualMirrorId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.DeactivateVirtualTokenRequest
            {
                VirtualMirrorId = virtualMirrorId,
                Reason = request.Reason,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _virtualCardService.DeactivateVirtualTokenAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "VIRTUAL_MIRROR_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "DEACTIVATION_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Get mirror group status.
        /// </summary>
        [HttpGet("{cardId}/mirror-group")]
        [ProducesResponseType(typeof(CardIssuanceSvc.MirrorGroupStatusResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> GetMirrorGroupStatus(string cardId)
        {
            _logger.LogInformation("Getting mirror group status for card {CardId}", cardId);

            var result = await _virtualCardService.GetMirrorGroupStatusAsync(cardId);

            if (!result.Success)
            {
                return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "MIRROR_GROUP_NOT_FOUND" });
            }

            return Ok(result);
        }
    }

    // API Request Models
    public class CreateVirtualCardApiRequest
    {
        public string? WalletProvider { get; set; }
        public string? WalletAccountId { get; set; }
        public string? DeviceType { get; set; }
        public string? DeviceName { get; set; }
        public string? DeviceId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ProvisionToWalletApiRequest
    {
        public string WalletProvider { get; set; } = string.Empty;
        public string? WalletAccountId { get; set; }
        public string? DeviceId { get; set; }
        public string? ActivationData { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class SuspendVirtualTokenApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ReactivateVirtualTokenApiRequest
    {
        public string? Reason { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class DeactivateVirtualTokenApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }
}
