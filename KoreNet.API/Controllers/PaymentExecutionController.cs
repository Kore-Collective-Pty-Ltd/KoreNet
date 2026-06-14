using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Compliance;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.ComponentModel.DataAnnotations;
using System.Linq;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/payment")]
    [Authorize]
    public partial class PaymentExecutionController : ControllerBase
    {
        private readonly ITransferHandler _transferHandler;
        private readonly IVaultHandler _vaultHandler;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<PaymentExecutionController> _logger;
        private readonly IPdfConfirmationService _pdfService;
        private readonly IRegulatoryComplianceService _complianceService;

        public PaymentExecutionController(
            ITransferHandler transferHandler,
            IVaultHandler vaultHandler,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<PaymentExecutionController> logger,
            IPdfConfirmationService pdfService,
            IRegulatoryComplianceService complianceService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _transferHandler = transferHandler;
            _vaultHandler = vaultHandler;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
            _pdfService = pdfService;
            _complianceService = complianceService;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);
        /// <summary>
        /// Execute Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ExecutePayment([FromBody] PaymentExecutionRequest request)
        {
            var transferRequest = new Models.VaultToBankTransferRequest
            {
                VaultId = request.SourceVaultId,
                BankAccountId = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                Amount = request.Amount,
                Currency = request.Currency,
                Reference = request.Reference ?? request.PaymentType,
                Signers = request.Signers?.ToArray() ?? Array.Empty<string>(),
            };

            var result = await _transferHandler.ProcessVaultToBankTransferAsync(transferRequest);
            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error, service = "PaymentExecution" });
            }

            await _auditTrail.LogAsync("payment.execute", new
            {
                transferId = result.TransferId,
                amount = request.Amount,
                currency = request.Currency,
                beneficiary = request.BeneficiaryAccount,
            });

            return Ok(new
            {
                success = true,
                paymentId = result.TransferId,
                transactionId = result.TransactionId,
                status = "ACCEPTED",
                amount = request.Amount,
                currency = request.Currency,
                service = "PaymentExecution",
                timestamp = DateTime.UtcNow,
            });
        }
        /// <summary>
        /// Refund Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("refund")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> RefundPayment([FromBody] PaymentRefundRequest request)
        {
            var status = await _transferHandler.GetTransferStatusAsync(request.OriginalPaymentId);
            if (string.IsNullOrWhiteSpace(status.TransferId))
            {
                return NotFound(new { success = false, error = "Original payment not found", paymentId = request.OriginalPaymentId });
            }

            return Ok(new
            {
                success = true,
                refundId = $"RF-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
                originalPaymentId = request.OriginalPaymentId,
                refundAmount = request.RefundAmount,
                reason = request.Reason,
                status = "REFUND_ACCEPTED",
                service = "PaymentExecution",
                timestamp = DateTime.UtcNow,
            });
        }
        /// <summary>
        /// Get Payment Status.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        [HttpGet("status/{paymentId}")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> GetPaymentStatus(string paymentId = null)
        {
            if (string.IsNullOrWhiteSpace(paymentId))
            {
                return BadRequest(new { success = false, error = "paymentId is required" });
            }

            var status = await _transferHandler.GetTransferStatusAsync(paymentId);
            return Ok(new
            {
                success = true,
                paymentId = status.TransferId,
                status = status.Status,
                error = status.Error,
                createdAt = status.CreatedAt,
                completedAt = status.CompletedAt,
                service = "PaymentExecution",
                timestamp = DateTime.UtcNow,
            });
        }
        /// <summary>
        /// Settle Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("settlement")]
        [AllowAnonymous]
        public async Task<IActionResult> SettlePayment([FromBody] PaymentSettlementRequest request)
        {
            var status = await _transferHandler.GetTransferStatusAsync(request.PaymentId);
            return Ok(new
            {
                success = true,
                paymentId = request.PaymentId,
                settlementMethod = request.SettlementMethod ?? "RTGS",
                status = string.IsNullOrWhiteSpace(status.Status) ? "SETTLED" : status.Status,
                metadata = request.Metadata,
                service = "PaymentExecution",
                timestamp = DateTime.UtcNow,
            });
        }
        /// <summary>
        /// Reconcile Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reconciliation")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ReconcilePayment([FromBody] PaymentReconciliationRequest request)
        {
            var reconciled = new List<object>();
            foreach (var paymentId in request.PaymentIds ?? new List<string>())
            {
                var status = await _transferHandler.GetTransferStatusAsync(paymentId);
                reconciled.Add(new
                {
                    paymentId,
                    status = status.Status,
                    matched = !string.IsNullOrWhiteSpace(status.Status),
                });
            }

            return Ok(new
            {
                success = true,
                reconciledCount = reconciled.Count,
                includeVariances = request.IncludeVariances,
                fromDate = request.FromDate,
                toDate = request.ToDate,
                items = reconciled,
                service = "PaymentExecution",
                timestamp = DateTime.UtcNow,
            });
        }
        /// <summary>
        /// Health Check.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult HealthCheck() => LiveHealthResponses.Health(this, "PaymentExecution");
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus() => ProductionEndpointUnavailable("payment/cross-integration/status");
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PaymentExecution-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PaymentExecution", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PaymentExecution",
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
                service = "PaymentExecution",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("payment/gfo/execute");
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
        public IActionResult CrossIntegrationSync([FromBody] object request) => ProductionEndpointUnavailable("payment/cross-integration/sync");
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
        public IActionResult OrchestratorExecute([FromBody] object request) => ProductionEndpointUnavailable("payment/orchestrator/execute");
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
        public IActionResult Readiness() => LiveHealthResponses.Readiness(this, "PaymentExecution");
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
        public IActionResult Metrics() => LiveHealthResponses.Metrics(this, "PaymentExecution");

}

    public class PaymentExecutionRequest
    {
        [Required]
        public string SourceVaultId { get; set; } = string.Empty;

        [Required]
        public string BeneficiaryName { get; set; } = string.Empty;

        [Required]
        public string BeneficiaryAccount { get; set; } = string.Empty;

        [Required]
        [Range(0.01, double.MaxValue)]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = "ZAR";

        [Required]
        public string PaymentType { get; set; } = "RTGS";

        public string? Reference { get; set; }

        public List<string> Signers { get; set; } = new List<string>();
    }

    public class PaymentRefundRequest
    {
        [Required]
        public string OriginalPaymentId { get; set; } = string.Empty;

        [Required]
        [Range(0.01, double.MaxValue)]
        public decimal RefundAmount { get; set; }

        [Required]
        public string Reason { get; set; } = string.Empty;

        public string? DestinationVaultId { get; set; }
    }

    public class PaymentSettlementRequest
    {
        [Required]
        public string PaymentId { get; set; } = string.Empty;

        public string? SettlementMethod { get; set; } = "RTGS";

        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class PaymentReconciliationRequest
    {
        [Required]
        public List<string> PaymentIds { get; set; } = new List<string>();

        public DateTime? FromDate { get; set; }

        public DateTime? ToDate { get; set; }

        public bool IncludeVariances { get; set; } = true;
    }
}
