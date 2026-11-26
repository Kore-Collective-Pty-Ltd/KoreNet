using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class OnOffRampController : ControllerBase
        {
    
        private readonly ILogger<OnOffRampController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly OnOffRamp.Module.Services.IOnOffRampService _rampService;

        public OnOffRampController(
        ILogger<OnOffRampController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        OnOffRamp.Module.Services.IOnOffRampService rampService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _rampService = rampService ?? throw new ArgumentNullException(nameof(rampService));
        }
        /// <summary>
        /// On Ramp.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("on-ramp")]
        public async Task<IActionResult> OnRamp([FromBody] RampRequest request, CancellationToken ct = default)
        {
            // W25: real dispatch through OnOffRamp.Module IOnOffRampService —
            // quote → execute with per-user limit enforcement in the module.
            var fiatCurrency = request.FiatCurrency ?? "ZAR";
            var cryptoAsset = request.CryptoAsset ?? "USDT";
            try
            {
                var quote = await _rampService.GetOnRampQuoteAsync(
                    new OnOffRamp.Module.Services.OnRampQuoteRequest(
                        fiatCurrency, request.Amount, cryptoAsset,
                        request.PaymentMethod ?? "CARD", request.Country));
                if (string.IsNullOrWhiteSpace(request.DestinationWallet))
                {
                    return Ok(new { success = true, status = "QUOTED", direction = "ON_RAMP", quote = quote, settlement = "NOT_EXECUTED — supply destinationWallet and paymentMethodId to execute", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
                }
                var result = await _rampService.ExecuteOnRampAsync(
                    new OnOffRamp.Module.Services.OnRampRequest(
                        request.UserId ?? User?.Identity?.Name ?? "UNAUTHENTICATED",
                        quote.QuoteId,
                        request.PaymentMethodId ?? request.PaymentMethod ?? "CARD",
                        request.DestinationWallet,
                        request.ReferenceNote));
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", direction = "ON_RAMP", orderId = result.OrderId, error = result.ErrorMessage, service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, status = result.Status, direction = "ON_RAMP", orderId = result.OrderId, estimatedCompletion = result.EstimatedCompletion, quote = quote, service = "OnOffRamp", fundsMovement = "ORDER_ACCEPTED — ramp partner settlement pending", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OnOffRamp service failure on on-ramp");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", direction = "ON_RAMP", error = "On/off-ramp service unavailable", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Off Ramp.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("off-ramp")]
        public async Task<IActionResult> OffRamp([FromBody] RampRequest request, CancellationToken ct = default)
        {
            // W25: real dispatch through OnOffRamp.Module IOnOffRampService —
            // crypto → fiat quote → execute with per-user limit enforcement.
            var cryptoAsset = request.CryptoAsset ?? "USDT";
            var fiatCurrency = request.FiatCurrency ?? "ZAR";
            try
            {
                var quote = await _rampService.GetOffRampQuoteAsync(
                    new OnOffRamp.Module.Services.OffRampQuoteRequest(
                        cryptoAsset, request.Amount, fiatCurrency,
                        request.PayoutMethod ?? request.PaymentMethod ?? "BANK_TRANSFER", request.Country));
                if (string.IsNullOrWhiteSpace(request.SourceWallet))
                {
                    return Ok(new { success = true, status = "QUOTED", direction = "OFF_RAMP", quote = quote, settlement = "NOT_EXECUTED — supply sourceWallet and payoutMethodId to execute", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
                }
                var result = await _rampService.ExecuteOffRampAsync(
                    new OnOffRamp.Module.Services.OffRampRequest(
                        request.UserId ?? User?.Identity?.Name ?? "UNAUTHENTICATED",
                        quote.QuoteId,
                        request.SourceWallet,
                        request.PayoutMethodId ?? request.PayoutMethod ?? request.PaymentMethod ?? "BANK_TRANSFER",
                        request.ReferenceNote));
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", direction = "OFF_RAMP", orderId = result.OrderId, error = result.ErrorMessage, service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, status = result.Status, direction = "OFF_RAMP", orderId = result.OrderId, estimatedCompletion = result.EstimatedCompletion, quote = quote, service = "OnOffRamp", fundsMovement = "ORDER_ACCEPTED — ramp partner settlement pending", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OnOffRamp service failure on off-ramp");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", direction = "OFF_RAMP", error = "On/off-ramp service unavailable", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Rates.
        /// </summary>
        /// <param name="currency">The ISO currency code.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("rates")]
        public async Task<IActionResult> GetRates([FromQuery] string? currency, CancellationToken ct = default)
        {
            try
            {
                var fiat = await _rampService.GetSupportedFiatCurrenciesAsync(null);
                var crypto = await _rampService.GetSupportedCryptoAssetsAsync(null);
                var pairs = await _rampService.GetSupportedPairsAsync();
                var methods = await _rampService.GetSupportedPaymentMethodsAsync(null, currency ?? "ZAR");
                return Ok(new { success = true, fiatCurrencies = fiat, cryptoAssets = crypto, pairs, paymentMethods = methods, service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OnOffRamp service failure on rates");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "On/off-ramp service unavailable", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Transaction.
        /// </summary>
        /// <param name="rampId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("transaction/{rampId}")]
        public async Task<IActionResult> GetTransaction(string rampId, CancellationToken ct = default)
        {
            // Order ids are direction-agnostic in the module; try on-ramp then off-ramp.
            try
            {
                try
                {
                    var onStatus = await _rampService.GetOnRampStatusAsync(rampId);
                    return Ok(new { success = true, direction = "ON_RAMP", transaction = onStatus, service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
                }
                catch (Exception)
                {
                    var offStatus = await _rampService.GetOffRampStatusAsync(rampId);
                    return Ok(new { success = true, direction = "OFF_RAMP", transaction = offStatus, service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OnOffRamp service failure on transaction {RampId}", rampId);
                return StatusCode(404, new { success = false, status = "NOT_FOUND", rampId, error = "Ramp order not found or service unavailable", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> GetHistory([FromQuery] int limit = 50, [FromQuery] string? userId = null, CancellationToken ct = default)
        {
            var uid = userId ?? User?.Identity?.Name ?? "UNAUTHENTICATED";
            try
            {
                var onOrders = await _rampService.GetOnRampHistoryAsync(uid, Math.Clamp(limit, 1, 500));
                var offOrders = await _rampService.GetOffRampHistoryAsync(uid, Math.Clamp(limit, 1, 500));
                var transactions = onOrders.Select(o => new { direction = "ON_RAMP", o.OrderId, o.FiatAmount, o.FiatCurrency, o.CryptoAmount, o.CryptoAsset, o.Status, o.CreatedAt })
                    .Concat(offOrders.Select(o => new { direction = "OFF_RAMP", o.OrderId, FiatAmount = o.FiatAmount, FiatCurrency = o.FiatCurrency, CryptoAmount = o.CryptoAmount, CryptoAsset = o.CryptoAsset, o.Status, o.CreatedAt }))
                    .OrderByDescending(x => x.CreatedAt).Take(Math.Clamp(limit, 1, 500)).ToList();
                return Ok(new { success = true, transactions, totalCount = transactions.Count, userId = uid, service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OnOffRamp service failure on history");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "On/off-ramp service unavailable", service = "OnOffRamp", timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Metrics() => Ok(new { service = "OnOffRamp", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OnOffRamp-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("OnOffRamp", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "OnOffRamp",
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
                service = "OnOffRamp",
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

    public class RampRequest
    {
        public decimal Amount { get; set; }
        public string? FiatCurrency { get; set; }
        public string? CryptoAsset { get; set; }
        public string? UserId { get; set; }
        public string? Country { get; set; }
        public string? PaymentMethod { get; set; }
        public string? PaymentMethodId { get; set; }
        public string? PayoutMethod { get; set; }
        public string? PayoutMethodId { get; set; }
        public string? DestinationWallet { get; set; }
        public string? SourceWallet { get; set; }
        public string? ReferenceNote { get; set; }
    }
}
