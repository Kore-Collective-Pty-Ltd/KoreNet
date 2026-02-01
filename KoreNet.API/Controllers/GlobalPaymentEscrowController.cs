using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global Payment Escrow Controller - Version 7.7.7
    /// 
    /// Provides API endpoints for comprehensive payment processing with escrow protection:
    /// - Payment processing with escrow protection
    /// - Compliance verification (Basel III, FATF, OFAC)
    /// - ULL broadcasting
    /// - Multi-signature validation
    /// </summary>
    [ApiController]
    [Route("api/global-payment-escrow")]
    public class GlobalPaymentEscrowController : ControllerBase
    {
        private readonly IGlobalPaymentEscrowOrchestrator _orchestrator;
        private readonly ILogger<GlobalPaymentEscrowController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalPaymentEscrowController(
            IGlobalPaymentEscrowOrchestrator orchestrator,
            ILogger<GlobalPaymentEscrowController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Process payment with escrow protection.
        /// </summary>
        [HttpPost("process")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalPaymentEscrowResult>> ProcessPaymentWithEscrow(
            [FromBody] GlobalPaymentEscrowApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_PAYMENT_ESCROW: Starting operation {OperationId} - KoreId: {KoreId}, Amount: {Amount} {Currency}",
                operationId, request.KoreId, request.Amount, request.Currency);

            await _auditTrail.LogAsync("GlobalPaymentEscrowApiRequest", new
            {
                operationId,
                koreId = request.KoreId,
                uetr = request.Uetr,
                amount = request.Amount,
                currency = request.Currency,
                sourceVaultId = request.SourceVaultId,
                destinationVaultId = request.DestinationVaultId,
                escrowType = request.EscrowType,
                requestedBy = request.RequestedBy,
                timestamp = DateTime.UtcNow
            });

            try
            {
                var serviceRequest = new GlobalPaymentEscrowRequest
                {
                    OperationId = operationId,
                    KoreId = request.KoreId ?? operationId,
                    Uetr = request.Uetr ?? Guid.NewGuid().ToString().ToUpper(),
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    SourceVaultId = request.SourceVaultId,
                    DestinationVaultId = request.DestinationVaultId,
                    EscrowType = request.EscrowType ?? "GLOBAL_PAYMENT",
                    RequestedBy = request.RequestedBy ?? "API_REQUEST",
                    ComplianceChecks = request.ComplianceChecks ?? new List<string> { "BASEL_III", "FATF", "OFAC" },
                    BroadcastToUll = request.BroadcastToUll
                };

                var result = await _orchestrator.ProcessPaymentWithEscrowAsync(serviceRequest, ct);

                if (result.Success)
                {
                    return Ok(result);
                }
                else
                {
                    return StatusCode(500, result);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_PAYMENT_ESCROW: Failed for {OperationId}", operationId);

                await _auditTrail.LogAsync("GlobalPaymentEscrowApiFailed", new
                {
                    operationId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message,
                    operationId
                });
            }
        }

        /// <summary>
        /// Process payment with escrow using auto-configuration (AllowAnonymous for scheduled jobs).
        /// </summary>
        [HttpPost("process-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalPaymentEscrowResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ProcessPaymentWithEscrowAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global payment escrow");

                var operationId = $"GPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

                var request = new GlobalPaymentEscrowRequest
                {
                    OperationId = operationId,
                    KoreId = operationId,
                    Uetr = Guid.NewGuid().ToString().ToUpper(),
                    Amount = 0,
                    Currency = "USD",
                    SourceVaultId = "VAULT-TREASURY-001",
                    DestinationVaultId = "VAULT-ESCROW-001",
                    EscrowType = "GLOBAL_PAYMENT",
                    RequestedBy = "AutoScheduler",
                    ComplianceChecks = new List<string> { "BASEL_III", "FATF", "OFAC" },
                    BroadcastToUll = true
                };

                var result = await _orchestrator.ProcessPaymentWithEscrowAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global payment escrow");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Verify payment escrow status.
        /// </summary>
        [HttpGet("verify/{escrowId}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<EscrowVerificationResult>> VerifyPaymentEscrow(
            string escrowId,
            CancellationToken ct)
        {
            try
            {
                var result = await _orchestrator.VerifyPaymentEscrowAsync(escrowId, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_PAYMENT_ESCROW: Failed to verify escrow {EscrowId}", escrowId);
                return StatusCode(500, new { error = ex.Message, escrowId });
            }
        }

        /// <summary>
        /// Broadcast payment to ULL.
        /// </summary>
        [HttpPost("broadcast-ull")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ULLBroadcastResult>> BroadcastPaymentToULL(
            [FromBody] ULLBroadcastApiRequest request,
            CancellationToken ct)
        {
            try
            {
                var result = await _orchestrator.BroadcastPaymentToULLAsync(
                    request.KoreId,
                    request.TargetSystems,
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_PAYMENT_ESCROW: Failed to broadcast to ULL");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Health check endpoint for global payment escrow service.
        /// </summary>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return Ok(new
            {
                service = "GlobalPaymentEscrowOrchestrator",
                version = "7.7.7",
                status = "healthy",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "payment_processing_with_escrow",
                    "compliance_verification",
                    "basel_iii_compliance",
                    "fatf_compliance",
                    "ofac_screening",
                    "ull_broadcast",
                    "multi_signature_validation",
                    "escrow_verification"
                },
                supportedCurrencies = new[] { "USD", "EUR", "ZAR", "GBP", "AED", "USDT", "USDC" }
            });
        }
    }

    #region API Request Models

    public class GlobalPaymentEscrowApiRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        
        [Required]
        public decimal Amount { get; set; }
        
        public string? Currency { get; set; }
        public string? SourceVaultId { get; set; }
        public string? DestinationVaultId { get; set; }
        public string? EscrowType { get; set; }
        public string? RequestedBy { get; set; }
        public List<string>? ComplianceChecks { get; set; }
        public bool BroadcastToUll { get; set; } = true;
    }

    public class ULLBroadcastApiRequest
    {
        [Required]
        public string KoreId { get; set; } = string.Empty;
        public List<string>? TargetSystems { get; set; }
    }

    #endregion
}
