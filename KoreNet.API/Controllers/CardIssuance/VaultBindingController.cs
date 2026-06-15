using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using CardIssuanceSvc = Fabric.Data.Services.CardIssuance;

namespace KoreNet.API.Controllers.CardIssuance
{
    /// <summary>
    /// API controller for card-to-vault binding and spending controls.
    /// KoreOne Global Black Mastercard World Elite program.
    /// Default: HARD_BLOCK until activation + LICK approval.
    /// </summary>
    [ApiController]
    [Route("api/v1/vaults")]
    [Authorize]
    public class VaultBindingController : ControllerBase
    {
        private readonly CardIssuanceSvc.IVaultInstrumentBindingService _vaultBindingService;
        private readonly ILogger<VaultBindingController> _logger;

        public VaultBindingController(
            CardIssuanceSvc.IVaultInstrumentBindingService vaultBindingService,
            ILogger<VaultBindingController> logger)
        {
            _vaultBindingService = vaultBindingService;
            _logger = logger;
        }

        /// <summary>
        /// Bind a card to a Treasury Vault.
        /// Default spending state is HARD_BLOCK until activation.
        /// </summary>
        [HttpPost("{vaultId}/cards/{cardId}/bind")]
        [ProducesResponseType(typeof(CardIssuanceSvc.BindCardToVaultResult), 201)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> BindCardToVault(string vaultId, string cardId, [FromBody] BindCardToVaultApiRequest request)
        {
            _logger.LogInformation("Binding card {CardId} to vault {VaultId}", cardId, vaultId);

            var serviceRequest = new CardIssuanceSvc.BindCardToVaultRequest
            {
                ExternalCardId = cardId,
                VaultId = vaultId,
                KoreId = request.KoreId,
                LimitsProfileId = request.LimitsProfileId,
                LiquidityDirection = request.LiquidityDirection,
                AutoTopupEnabled = request.AutoTopupEnabled,
                AutoTopupThreshold = request.AutoTopupThreshold,
                AutoTopupAmount = request.AutoTopupAmount,
                AutoTopupCurrency = request.AutoTopupCurrency,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp,
                LickVariant = request.LickVariant
            };

            var result = await _vaultBindingService.BindCardToVaultAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_FAILED" });
            }

            return CreatedAtAction(nameof(GetVaultBindingStatus), new { vaultId, bindingId = result.BindingId }, result);
        }

        /// <summary>
        /// Activate a vault binding. Starts the 72-hour dampening window.
        /// </summary>
        [HttpPost("{vaultId}/bindings/{bindingId}/activate")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ActivateVaultBindingResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> ActivateVaultBinding(string vaultId, long bindingId, [FromBody] ActivateVaultBindingApiRequest request)
        {
            _logger.LogInformation("Activating vault binding {BindingId}", bindingId);

            var serviceRequest = new CardIssuanceSvc.ActivateVaultBindingRequest
            {
                BindingId = bindingId,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp,
                LickVariant = request.LickVariant
            };

            var result = await _vaultBindingService.ActivateVaultBindingAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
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
        /// Freeze a vault binding.
        /// </summary>
        [HttpPost("{vaultId}/bindings/{bindingId}/freeze")]
        [ProducesResponseType(typeof(CardIssuanceSvc.FreezeVaultBindingResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> FreezeVaultBinding(string vaultId, long bindingId, [FromBody] FreezeVaultBindingApiRequest request)
        {
            _logger.LogInformation("Freezing vault binding {BindingId}: {Reason}", bindingId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.FreezeVaultBindingRequest
            {
                BindingId = bindingId,
                Reason = request.Reason,
                InitiatedBy = request.InitiatedBy,
                SentinelAlertId = request.SentinelAlertId,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _vaultBindingService.FreezeVaultBindingAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "FREEZE_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Unfreeze a vault binding.
        /// </summary>
        [HttpPost("{vaultId}/bindings/{bindingId}/unfreeze")]
        [ProducesResponseType(typeof(CardIssuanceSvc.UnfreezeVaultBindingResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> UnfreezeVaultBinding(string vaultId, long bindingId, [FromBody] UnfreezeVaultBindingApiRequest request)
        {
            _logger.LogInformation("Unfreezing vault binding {BindingId}", bindingId);

            var serviceRequest = new CardIssuanceSvc.UnfreezeVaultBindingRequest
            {
                BindingId = bindingId,
                Reason = request.Reason,
                ApprovedBy = request.ApprovedBy,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _vaultBindingService.UnfreezeVaultBindingAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "UNFREEZE_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Unbind a card from a vault.
        /// </summary>
        [HttpPost("{vaultId}/bindings/{bindingId}/unbind")]
        [ProducesResponseType(typeof(CardIssuanceSvc.UnbindCardFromVaultResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> UnbindCardFromVault(string vaultId, long bindingId, [FromBody] UnbindCardFromVaultApiRequest request)
        {
            _logger.LogInformation("Unbinding card from vault, binding {BindingId}: {Reason}", bindingId, request.Reason);

            var serviceRequest = new CardIssuanceSvc.UnbindCardFromVaultRequest
            {
                BindingId = bindingId,
                Reason = request.Reason,
                RequestedBy = request.RequestedBy,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _vaultBindingService.UnbindCardFromVaultAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "UNBIND_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Get vault binding status.
        /// </summary>
        [HttpGet("{vaultId}/bindings/{bindingId}")]
        [ProducesResponseType(typeof(CardIssuanceSvc.VaultBindingStatusResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> GetVaultBindingStatus(string vaultId, long bindingId)
        {
            _logger.LogInformation("Getting vault binding status: {BindingId}", bindingId);

            var result = await _vaultBindingService.GetVaultBindingStatusAsync(bindingId);

            if (!result.Success)
            {
                return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Update spending state for a binding.
        /// </summary>
        [HttpPut("{vaultId}/bindings/{bindingId}/spending-state")]
        [ProducesResponseType(typeof(CardIssuanceSvc.UpdateSpendingStateResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> UpdateSpendingState(string vaultId, long bindingId, [FromBody] UpdateSpendingStateApiRequest request)
        {
            _logger.LogInformation("Updating spending state for binding {BindingId} to {NewState}", bindingId, request.NewSpendingState);

            var serviceRequest = new CardIssuanceSvc.UpdateSpendingStateRequest
            {
                BindingId = bindingId,
                NewSpendingState = request.NewSpendingState,
                Reason = request.Reason,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _vaultBindingService.UpdateSpendingStateAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "UPDATE_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Apply a limits profile to a binding.
        /// </summary>
        [HttpPost("{vaultId}/bindings/{bindingId}/limits")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ApplyLimitsProfileResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> ApplyLimitsProfile(string vaultId, long bindingId, [FromBody] ApplyLimitsProfileApiRequest request)
        {
            _logger.LogInformation("Applying limits profile {LimitsProfileId} to binding {BindingId}", request.LimitsProfileId, bindingId);

            var serviceRequest = new CardIssuanceSvc.ApplyLimitsProfileRequest
            {
                BindingId = bindingId,
                LimitsProfileId = request.LimitsProfileId,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _vaultBindingService.ApplyLimitsProfileAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "APPLY_LIMITS_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Configure auto-topup for a binding.
        /// </summary>
        [HttpPut("{vaultId}/bindings/{bindingId}/auto-topup")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ConfigureAutoTopupResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> ConfigureAutoTopup(string vaultId, long bindingId, [FromBody] ConfigureAutoTopupApiRequest request)
        {
            _logger.LogInformation("Configuring auto-topup for binding {BindingId}", bindingId);

            var serviceRequest = new CardIssuanceSvc.ConfigureAutoTopupRequest
            {
                BindingId = bindingId,
                Enabled = request.Enabled,
                Threshold = request.Threshold,
                Amount = request.Amount,
                Currency = request.Currency,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _vaultBindingService.ConfigureAutoTopupAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BINDING_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "CONFIG_FAILED" });
            }

            return Ok(result);
        }
    }

    // API Request Models
    public class BindCardToVaultApiRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public long? LimitsProfileId { get; set; }
        public string? LiquidityDirection { get; set; }
        public bool AutoTopupEnabled { get; set; }
        public decimal? AutoTopupThreshold { get; set; }
        public decimal? AutoTopupAmount { get; set; }
        public string? AutoTopupCurrency { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }
    }

    public class ActivateVaultBindingApiRequest
    {
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }
    }

    public class FreezeVaultBindingApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string? InitiatedBy { get; set; }
        public string? SentinelAlertId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class UnfreezeVaultBindingApiRequest
    {
        public string? Reason { get; set; }
        public string? ApprovedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class UnbindCardFromVaultApiRequest
    {
        public string Reason { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class UpdateSpendingStateApiRequest
    {
        public string NewSpendingState { get; set; } = string.Empty;
        public string? Reason { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ApplyLimitsProfileApiRequest
    {
        public long LimitsProfileId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ConfigureAutoTopupApiRequest
    {
        public bool Enabled { get; set; }
        public decimal? Threshold { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }
}
