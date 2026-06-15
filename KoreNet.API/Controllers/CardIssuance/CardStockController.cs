using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using CardIssuanceSvc = Fabric.Data.Services.CardIssuance;

namespace KoreNet.API.Controllers.CardIssuance
{
    /// <summary>
    /// API controller for card stock batch and item management.
    /// KoreOne Global Black Mastercard World Elite program.
    /// </summary>
    [ApiController]
    [Route("api/v1/card-stock")]
    [Authorize]
    public class CardStockController : ControllerBase
    {
        private readonly CardIssuanceSvc.IKoreOneCardIssuanceService _cardIssuanceService;
        private readonly ILogger<CardStockController> _logger;

        public CardStockController(
            CardIssuanceSvc.IKoreOneCardIssuanceService cardIssuanceService,
            ILogger<CardStockController> logger)
        {
            _cardIssuanceService = cardIssuanceService;
            _logger = logger;
        }

        /// <summary>
        /// Register a new card stock batch from supplier.
        /// </summary>
        [HttpPost("batches")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CardStockBatchResult), 201)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> RegisterCardStockBatch([FromBody] RegisterCardStockBatchApiRequest request)
        {
            _logger.LogInformation("Registering card stock batch: {BatchRef} from {Supplier}", request.BatchRef, request.Supplier);

            if (!ModelState.IsValid)
            {
                return BadRequest(new ErrorResponse { Error = "Invalid request", ErrorCode = "INVALID_REQUEST" });
            }

            var serviceRequest = new CardIssuanceSvc.RegisterCardStockBatchRequest
            {
                Supplier = request.Supplier,
                BatchRef = request.BatchRef,
                Quantity = request.Quantity,
                BinRange = request.BinRange,
                CardDesignRef = request.CardDesignRef,
                ChipType = request.ChipType,
                ContactlessEnabled = request.ContactlessEnabled,
                DualInterface = request.DualInterface,
                SupplierInvoiceRef = request.SupplierInvoiceRef,
                SupplierDeliveryNote = request.SupplierDeliveryNote,
                WarehouseLocation = request.WarehouseLocation,
                Notes = request.Notes,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.RegisterCardStockBatchAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "BATCH_REGISTRATION_FAILED" });
            }

            return CreatedAtAction(nameof(GetCardStockBatch), new { batchId = result.BatchId }, result);
        }

        /// <summary>
        /// Get card stock batch details.
        /// </summary>
        [HttpGet("batches/{batchId}")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CardStockBatchResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> GetCardStockBatch(long batchId)
        {
            _logger.LogInformation("Getting card stock batch: {BatchId}", batchId);

            var result = await _cardIssuanceService.UpdateCardStockBatchStatusAsync(new CardIssuanceSvc.UpdateCardStockBatchStatusRequest
            {
                BatchId = batchId,
                NewStatus = string.Empty,
                LickSignature = string.Empty,
                LickTimestamp = 0
            });

            if (!result.Success && result.Error?.Contains("not found") == true)
            {
                return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BATCH_NOT_FOUND" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Update card stock batch status.
        /// </summary>
        [HttpPut("batches/{batchId}/status")]
        [ProducesResponseType(typeof(CardIssuanceSvc.CardStockBatchResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 403)]
        public async Task<IActionResult> UpdateCardStockBatchStatus(long batchId, [FromBody] UpdateBatchStatusApiRequest request)
        {
            _logger.LogInformation("Updating card stock batch {BatchId} status to {NewStatus}", batchId, request.NewStatus);

            var serviceRequest = new CardIssuanceSvc.UpdateCardStockBatchStatusRequest
            {
                BatchId = batchId,
                NewStatus = request.NewStatus,
                Notes = request.Notes,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.UpdateCardStockBatchStatusAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "STATUS_UPDATE_FAILED" });
            }

            return Ok(result);
        }

        /// <summary>
        /// Reserve a card stock item from a batch.
        /// </summary>
        [HttpPost("batches/{batchId}/reserve")]
        [ProducesResponseType(typeof(CardIssuanceSvc.ReserveCardStockResult), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 400)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        public async Task<IActionResult> ReserveCardStockItem(long batchId, [FromBody] ReserveCardStockApiRequest request)
        {
            _logger.LogInformation("Reserving card stock item from batch {BatchId} for tenant {TenantId}", batchId, request.TenantId);

            var serviceRequest = new CardIssuanceSvc.ReserveCardStockItemRequest
            {
                BatchId = batchId,
                TenantId = request.TenantId,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            };

            var result = await _cardIssuanceService.ReserveCardStockItemAsync(serviceRequest);

            if (!result.Success)
            {
                if (result.Error?.Contains("not found") == true)
                {
                    return NotFound(new ErrorResponse { Error = result.Error, ErrorCode = "BATCH_NOT_FOUND" });
                }
                if (result.Error?.Contains("LICK") == true)
                {
                    return StatusCode(403, new ErrorResponse { Error = result.Error, ErrorCode = "LICK_AUTH_FAILED" });
                }
                return BadRequest(new ErrorResponse { Error = result.Error, ErrorCode = "RESERVATION_FAILED" });
            }

            return Ok(result);
        }
    }

    // API Request Models
    public class RegisterCardStockBatchApiRequest
    {
        public string Supplier { get; set; } = string.Empty;
        public string BatchRef { get; set; } = string.Empty;
        public int Quantity { get; set; }
        public string? BinRange { get; set; }
        public string? CardDesignRef { get; set; }
        public string? ChipType { get; set; }
        public bool ContactlessEnabled { get; set; } = true;
        public bool DualInterface { get; set; } = true;
        public string? SupplierInvoiceRef { get; set; }
        public string? SupplierDeliveryNote { get; set; }
        public string? WarehouseLocation { get; set; }
        public string? Notes { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class UpdateBatchStatusApiRequest
    {
        public string NewStatus { get; set; } = string.Empty;
        public string? Notes { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ReserveCardStockApiRequest
    {
        public string TenantId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
    }

    public class ErrorResponse
    {
        public bool Success { get; set; } = false;
        public string Error { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
}
