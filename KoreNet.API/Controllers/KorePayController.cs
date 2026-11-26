using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KorePayController : ControllerBase
        {
    
        private readonly ILogger<KorePayController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly KorePay.Module.Services.IKorePayService _korePayService;

        public KorePayController(
        ILogger<KorePayController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        KorePay.Module.Services.IKorePayService korePayService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _korePayService = korePayService ?? throw new ArgumentNullException(nameof(korePayService));
        }
        /// <summary>
        /// Initiate Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> InitiatePayment([FromBody] KorePayInitiateRequest request, CancellationToken ct = default)
        {
            // W25: real dispatch through KorePay.Module IKorePayService →
            // KOREPAY_API_ENDPOINT payments rail with duplicate-execution
            // truth guards. Unreachable rail → honest 503, never fabricated.
            try
            {
                var payerId = !string.IsNullOrWhiteSpace(request.PayerId)
                    ? request.PayerId
                    : User?.Identity?.Name ?? "UNAUTHENTICATED";
                var result = await _korePayService.InitiatePaymentAsync(
                    new KorePay.Module.Services.InitiatePaymentRequest(
                        PayerId: payerId,
                        PayeeId: request.PayeeId ?? request.Beneficiary,
                        Amount: request.Amount,
                        Currency: string.IsNullOrWhiteSpace(request.Currency) ? "USD" : request.Currency,
                        PaymentType: string.IsNullOrWhiteSpace(request.PaymentType) ? "TRANSFER" : request.PaymentType,
                        PaymentMethod: string.IsNullOrWhiteSpace(request.PaymentMethod) ? "INTERNAL" : request.PaymentMethod,
                        Reference: string.IsNullOrWhiteSpace(request.Reference) ? $"KOREPAY-API-{Guid.NewGuid():N}" : request.Reference,
                        Description: request.Description ?? string.Empty,
                        ScheduledDate: request.ScheduledDate,
                        Metadata: request.Metadata ?? new Dictionary<string, string>()), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", paymentId = result.PaymentId, error = result.ErrorMessage, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, paymentId = result.PaymentId, status = result.Status, uetr = result.Uetr, createdAt = result.CreatedAt, rail = "korepay", fundsMovement = "SUBMITTED — remote rail acceptance only", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "KorePay rail unreachable for initiate");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "KorePay payments rail unreachable", rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{paymentId}")]
        public async Task<IActionResult> GetPayment(string paymentId, CancellationToken ct = default)
        {
            try
            {
                var result = await _korePayService.GetPaymentAsync(paymentId, ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", paymentId, error = result.ErrorMessage, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, payment = result, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "KorePay rail unreachable for get {PaymentId}", paymentId);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", paymentId, error = "KorePay payments rail unreachable", rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Confirm Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{paymentId}/confirm")]
        public async Task<IActionResult> ConfirmPayment(string paymentId, [FromQuery] string? confirmationCode, CancellationToken ct = default)
        {
            try
            {
                var result = await _korePayService.ConfirmPaymentAsync(
                    new KorePay.Module.Services.ConfirmPaymentRequest(paymentId, confirmationCode ?? string.Empty), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", paymentId, error = result.ErrorMessage, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, paymentId = result.PaymentId, status = result.Status, confirmedAt = result.ConfirmedAt, rail = "korepay", fundsMovement = "CONFIRMED by payments rail", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "KorePay rail unreachable for confirm {PaymentId}", paymentId);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", paymentId, error = "KorePay payments rail unreachable", rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Cancel Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{paymentId}/cancel")]
        public async Task<IActionResult> CancelPayment(string paymentId, [FromQuery] string? reason, CancellationToken ct = default)
        {
            try
            {
                var result = await _korePayService.CancelPaymentAsync(
                    new KorePay.Module.Services.CancelPaymentRequest(paymentId, reason ?? "Cancelled via KoreNet.API"), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", paymentId, error = result.ErrorMessage, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, paymentId = result.PaymentId, status = "CANCELLED", cancelledAt = result.CancelledAt, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "KorePay rail unreachable for cancel {PaymentId}", paymentId);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", paymentId, error = "KorePay payments rail unreachable", rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get History.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("history")]
        public async Task<IActionResult> GetHistory([FromQuery] int limit = 50, [FromQuery] string? status = null, CancellationToken ct = default)
        {
            try
            {
                var result = await _korePayService.QueryPaymentsAsync(
                    new KorePay.Module.Services.QueryPaymentsRequest(null, null, status, null, null, null, Math.Clamp(limit, 1, 500), null), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = result.ErrorMessage, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, payments = result.Payments, totalCount = result.TotalCount, nextPageToken = result.NextPageToken, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "KorePay rail unreachable for history");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "KorePay payments rail unreachable", rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Batch Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("batch")]
        public async Task<IActionResult> BatchPayment([FromBody] KorePayBatchRequest request, CancellationToken ct = default)
        {
            if (request.Payments == null || request.Payments.Length == 0)
            {
                return BadRequest(new { success = false, error = "Batch requires at least one payment" });
            }
            try
            {
                var items = request.Payments.Select((p, i) => new KorePay.Module.Services.BatchPaymentItemDto(
                    PayerId: string.IsNullOrWhiteSpace(p.PayerId) ? (User?.Identity?.Name ?? "UNAUTHENTICATED") : p.PayerId,
                    PayeeId: p.PayeeId ?? p.Beneficiary,
                    Amount: p.Amount,
                    Currency: string.IsNullOrWhiteSpace(p.Currency) ? "USD" : p.Currency,
                    Reference: string.IsNullOrWhiteSpace(p.Reference) ? $"KOREPAY-BATCH-{Guid.NewGuid():N}-{i}" : p.Reference)).ToList();
                var created = await _korePayService.CreatePaymentBatchAsync(
                    new KorePay.Module.Services.CreatePaymentBatchRequest(
                        BatchName: request.BatchName ?? $"API-Batch-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        BatchType: "PAYMENT",
                        Payments: items,
                        ScheduledDate: null), ct);
                if (!created.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = created.ErrorMessage, rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
                }
                var processed = await _korePayService.ProcessPaymentBatchAsync(
                    new KorePay.Module.Services.ProcessPaymentBatchRequest(created.BatchId), ct);
                return Ok(new { success = true, batchId = created.BatchId, paymentCount = created.PaymentCount, totalAmount = created.TotalAmount, status = processed.Status, processedCount = processed.ProcessedCount, failedCount = processed.FailedCount, rail = "korepay", fundsMovement = "SUBMITTED — remote rail acceptance only", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "KorePay rail unreachable for batch");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "KorePay payments rail unreachable", rail = "korepay", timestamp = DateTime.UtcNow.ToString("O") });
            }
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "KorePay", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KorePay-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KorePay", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KorePay",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "KorePay",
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
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
    }

    public class KorePayInitiateRequest
    {
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string Beneficiary { get; set; } = string.Empty;
        public string? PayerId { get; set; }
        public string? PayeeId { get; set; }
        public string? PaymentType { get; set; }
        public string? PaymentMethod { get; set; }
        public string? Reference { get; set; }
        public string? Description { get; set; }
        public DateTime? ScheduledDate { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }
    public class KorePayBatchRequest
    {
        public KorePayInitiateRequest[]? Payments { get; set; }
        public string? BatchName { get; set; }
    }
}
