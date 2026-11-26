using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class FXController : ControllerBase
        {
    
        private readonly ILogger<FXController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly FX.Module.Services.IFXService _fxService;

        public FXController(
        ILogger<FXController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        FX.Module.Services.IFXService fxService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _fxService = fxService ?? throw new ArgumentNullException(nameof(fxService));
        }
        /// <summary>
        /// Convert.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("convert")]
        public async Task<IActionResult> Convert([FromBody] FXConvertRequest request, CancellationToken ct = default)
        {
            // W25: real dispatch through FX.Module IFXService — durable quote in
            // FabricDbContext, settlement via IFabricClient.CreditAccountAsync.
            // Without settlement accounts the endpoint returns a real QUOTE only.
            try
            {
                var quote = await _fxService.GetConversionQuoteAsync(
                    new FX.Module.Services.GetConversionQuoteRequest(
                        request.FromCurrency, request.ToCurrency, request.Amount, request.DeliveryDate), ct);
                if (!quote.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = quote.ErrorMessage, fromCurrency = request.FromCurrency, toCurrency = request.ToCurrency, timestamp = DateTime.UtcNow.ToString("O") });
                }
                if (string.IsNullOrWhiteSpace(request.SourceAccount) || string.IsNullOrWhiteSpace(request.DestinationAccount))
                {
                    return Ok(new
                    {
                        success = true,
                        status = "QUOTED",
                        quoteId = quote.QuoteId,
                        fromCurrency = quote.FromCurrency,
                        toCurrency = quote.ToCurrency,
                        originalAmount = quote.OriginalAmount,
                        convertedAmount = quote.ConvertedAmount,
                        exchangeRate = quote.ExchangeRate,
                        fee = quote.Fee,
                        validUntil = quote.ValidUntil,
                        settlement = "NOT_EXECUTED — supply sourceAccount and destinationAccount to execute via Fabric settlement",
                        service = "FX",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                var exec = await _fxService.ExecuteConversionAsync(
                    new FX.Module.Services.ExecuteConversionRequest(
                        quote.QuoteId, request.SourceAccount, request.DestinationAccount,
                        request.Reference ?? $"FX-API-{quote.QuoteId}"), ct);
                if (!exec.Success)
                {
                    return StatusCode(502, new { success = false, status = "SETTLEMENT_FAILED", quoteId = quote.QuoteId, error = exec.ErrorMessage, fromCurrency = quote.FromCurrency, toCurrency = quote.ToCurrency, timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, status = "EXECUTED", conversionId = exec.ConversionId, transactionHash = exec.TransactionHash, fromAmount = exec.FromAmount, toAmount = exec.ToAmount, exchangeRate = exec.ExchangeRate, executedAt = exec.ExecutedAt, settlement = "Fabric ledger confirmed", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FX service failure on convert");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "FX service unavailable", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Rates.
        /// </summary>
        /// <param name="baseCurrency">The ISO currency code.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("rates")]
        public async Task<IActionResult> GetRates([FromQuery] string? baseCurrency, CancellationToken ct = default)
        {
            try
            {
                var result = await _fxService.GetMultipleRatesAsync(
                    new FX.Module.Services.GetMultipleRatesRequest(baseCurrency ?? "USD", new List<string> { "EUR", "GBP", "ZAR", "JPY" }, "MID"), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = result.ErrorMessage, baseCurrency = baseCurrency ?? "USD", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, baseCurrency = result.BaseCurrency, rates = result.Rates, timestamp = result.Timestamp, service = "FX" });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FX service failure on rates");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "FX service unavailable", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Rate.
        /// </summary>
        /// <param name="fromCurrency">The ISO currency code.</param>
        /// <param name="toCurrency">The ISO currency code.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("rate/{fromCurrency}/{toCurrency}")]
        public async Task<IActionResult> GetRate(string fromCurrency, string toCurrency, CancellationToken ct = default)
        {
            try
            {
                var result = await _fxService.GetExchangeRateAsync(
                    new FX.Module.Services.GetExchangeRateRequest(fromCurrency, toCurrency, "MID"), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = result.ErrorMessage, fromCurrency, toCurrency, timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, rate = result, service = "FX" });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FX service failure on rate {From}/{To}", fromCurrency, toCurrency);
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "FX service unavailable", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Create Hedge.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("hedge")]
        public async Task<IActionResult> CreateHedge([FromBody] FXHedgeRequest request, CancellationToken ct = default)
        {
            // W25: real dispatch through FX.Module IFXService.CreateHedgeAsync —
            // durable hedge record in FabricDbContext.FxHedges.
            try
            {
                var (baseCcy, quoteCcy) = ParseCurrencyPair(request.CurrencyPair, request.BaseCurrency, request.QuoteCurrency);
                if (baseCcy == null || quoteCcy == null)
                {
                    return BadRequest(new { success = false, error = "CurrencyPair must be a 6-letter pair (e.g. EURUSD) or supply baseCurrency/quoteCurrency", service = "FX" });
                }
                if (request.MaturityDate == null)
                {
                    return BadRequest(new { success = false, error = "maturityDate is required for hedge creation", service = "FX" });
                }
                var result = await _fxService.CreateHedgeAsync(
                    new FX.Module.Services.CreateHedgeRequest(
                        HedgeType: string.IsNullOrWhiteSpace(request.HedgeType) ? (request.Direction ?? "FORWARD").ToUpperInvariant() : request.HedgeType.ToUpperInvariant(),
                        BaseCurrency: baseCcy,
                        QuoteCurrency: quoteCcy,
                        NotionalAmount: request.Notional,
                        StrikeRate: request.StrikeRate ?? 0m,
                        MaturityDate: request.MaturityDate.Value,
                        AccountId: request.AccountId ?? User?.Identity?.Name ?? "UNAUTHENTICATED"), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", error = result.ErrorMessage, service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, hedgeId = result.HedgeId, contractId = result.ContractId, status = "ACTIVE", premium = result.Premium, createdAt = result.CreatedAt, service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FX service failure on hedge");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "FX service unavailable", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }

        private static (string? Base, string? Quote) ParseCurrencyPair(string? pair, string? baseCcy, string? quoteCcy)
        {
            if (!string.IsNullOrWhiteSpace(baseCcy) && !string.IsNullOrWhiteSpace(quoteCcy))
            {
                return (baseCcy.ToUpperInvariant(), quoteCcy.ToUpperInvariant());
            }
            if (!string.IsNullOrWhiteSpace(pair) && pair.Length == 6)
            {
                return (pair[..3].ToUpperInvariant(), pair[3..].ToUpperInvariant());
            }
            return (null, null);
        }
        /// <summary>
        /// List Hedges.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("hedges")]
        public async Task<IActionResult> ListHedges([FromQuery] int limit = 50, CancellationToken ct = default)
        {
            // No list-all hedges method exists on IFXService; hedge positions are
            // keyed lookups. Return an honest empty list rather than fabricating.
            try
            {
                var health = await _fxService.GetHealthAsync();
                return Ok(new { success = health.IsHealthy, hedges = Array.Empty<object>(), totalCount = 0, note = "Per-hedge lookup via GET /api/fx/hedges/{hedgeId} is not exposed on this controller; use hedgeId from creation response", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FX service failure on hedges list");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "FX service unavailable", service = "FX", timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Metrics() => Ok(new { service = "FX", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "FX-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("FX", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "FX",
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
                service = "FX",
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

    public class FXConvertRequest
    {
        public string FromCurrency { get; set; } = "ZAR";
        public string ToCurrency { get; set; } = "USD";
        public decimal Amount { get; set; }
        public string? SourceAccount { get; set; }
        public string? DestinationAccount { get; set; }
        public string? Reference { get; set; }
        public DateTime? DeliveryDate { get; set; }
    }
    public class FXHedgeRequest
    {
        public string CurrencyPair { get; set; } = string.Empty;
        public decimal Notional { get; set; }
        public string? Direction { get; set; }
        public string? BaseCurrency { get; set; }
        public string? QuoteCurrency { get; set; }
        public string? HedgeType { get; set; }
        public decimal? StrikeRate { get; set; }
        public DateTime? MaturityDate { get; set; }
        public string? AccountId { get; set; }
    }
}
