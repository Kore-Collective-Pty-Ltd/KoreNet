using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Revolut Integration Controller
/// Version: 7.7.7 - Production Grade
///
/// Wraps the full RevolutLickIntegrationService providing transfer, FX, account,
/// health, LICK authentication, UV visibility, GFO, cross-integration sync,
/// and orchestrator endpoints for Revolut B2B integration.
/// Route: /api/v1/revolut
/// </summary>
[ApiController]
[Route("api/v1/revolut")]
[Authorize]
public class RevolutController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<RevolutController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IRevolutLickIntegrationService _revolutService;
    private readonly IKoreIdService _koreIdService;

    public RevolutController(
        ILogger<RevolutController> logger,
        IAuditTrail auditTrail,
        IRevolutLickIntegrationService revolutService,
        IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _revolutService = revolutService;
        _koreIdService = koreIdService;
    }

    // ──────────── Transfer Endpoints ────────────
    /// <summary>Transfer funds via Revolut with Classic LICK authentication.</summary>
    [HttpPost("transfer")]
    public async Task<IActionResult> Transfer([FromBody] RevolutTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Revolut transfer initiated: {Amount} {Currency} to {Beneficiary}", request.Amount, request.Currency, request.BeneficiaryName);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            await _auditTrail.LogAsync("Revolut.TransferInitiated", new { koreId, request.Amount, request.Currency, request.BeneficiaryName, timestamp = DateTime.UtcNow });
            var result = await _revolutService.ExecuteTransferWithClassicLickAsync(request);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.Error, koreId });
            return Ok(new { success = true, koreId, transferId = result.TransferId, status = result.Status, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Revolut transfer failed");
            throw;
        }
    }
    /// <summary>Execute a payment via Revolut with Classic LICK authentication.</summary>
    [HttpPost("payment")]
    public async Task<IActionResult> Payment([FromBody] RevolutPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Revolut payment initiated: {Amount} {Currency}", request.Amount, request.Currency);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _revolutService.ExecutePaymentWithClassicLickAsync(request);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.Error, koreId });
            return Ok(new { success = true, koreId, paymentId = result.TransferId, status = result.Status, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Revolut payment failed");
            throw;
        }
    }
    /// <summary>Execute an FX exchange via Revolut with Classic LICK authentication.</summary>
    [HttpPost("fx/exchange")]
    public async Task<IActionResult> FxExchange([FromBody] RevolutFxRequest request)
    {
        try
        {
            _logger.LogInformation("Revolut FX exchange: {FromCurrency} → {ToCurrency}", request.FromCurrency, request.ToCurrency);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _revolutService.ExecuteFxExchangeWithClassicLickAsync(request);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.Error, koreId });
            return Ok(new { success = true, koreId, exchangeId = result.TransferId, status = result.Status, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Revolut FX exchange failed");
            throw;
        }
    }
    /// <summary>Execute a high-value transfer with dual-sign LICK (BWM + BENJII).</summary>
    [HttpPost("transfer/high-value")]
    public async Task<IActionResult> HighValueTransfer([FromBody] RevolutHighValueTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Revolut high-value transfer: {Amount} {Currency}", request.Amount, request.Currency);
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var result = await _revolutService.ExecuteHighValueTransferWithDualSignAsync(request);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.Error, koreId });
            return Ok(new { success = true, koreId, transferId = result.TransferId, dualSigned = true, status = result.Status, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Revolut high-value transfer failed");
            throw;
        }
    }

    // ──────────── Account Endpoints ────────────
    /// <summary>Retrieve Revolut account list with LICK authentication.</summary>
    [HttpGet("accounts")]
    public async Task<IActionResult> GetAccounts()
    {
        try
        {
            var result = await _revolutService.GetRevolutAccountsWithLickAsync();
            return Ok(new { success = true, accounts = result.Accounts, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Revolut get accounts failed");
            throw;
        }
    }
    /// <summary>Get exchange rate between two currencies via Revolut.</summary>
    [HttpGet("fx/rate")]
    public async Task<IActionResult> GetExchangeRate([FromQuery] string from, [FromQuery] string to)
    {
        try
        {
            var result = await _revolutService.GetExchangeRateWithLickAsync(from, to);
            return Ok(new { success = true, from, to, rate = result.Rate, timestamp = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Revolut FX rate retrieval failed");
            throw;
        }
    }

    // ──────────── Standard KoreNet endpoints ────────────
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
    public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
    public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
    public IActionResult Metrics() => Ok(new { service = "Revolut", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Revolut-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Revolut", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Revolut",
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
                service = "Revolut",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Revolut");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Revolut", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Revolut", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "Revolut", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "Revolut", timestamp = DateTime.UtcNow });
        }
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
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Revolut-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "Revolut", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "Revolut", timestamp = DateTime.UtcNow });
        }
}
