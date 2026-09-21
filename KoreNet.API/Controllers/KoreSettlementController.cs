using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/kore-settlement")]
    [Authorize]
    public partial class KoreSettlementController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly KoreNet.API.Services.IRealTimeSettlementService _settlementService;
        private readonly KoreNet.API.Services.Settlement.ISettlementQueryService _settlementQuery;
        private readonly ILogger<KoreSettlementController> _logger;

        public KoreSettlementController(ILogger<KoreSettlementController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            KoreNet.API.Services.IRealTimeSettlementService settlementService,
            KoreNet.API.Services.Settlement.ISettlementQueryService settlementQuery)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _settlementService = settlementService;
            _settlementQuery = settlementQuery;
            _logger = logger;
        }
        /// <summary>
        /// Initiate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> Initiate([FromBody] KSInitiateRequest request)
        {
            if (string.IsNullOrWhiteSpace(request?.TransactionId) || request.Amount <= 0)
                return BadRequest(new { success = false, error = "TRANSACTION_ID_AND_POSITIVE_AMOUNT_REQUIRED" });

            var result = await _settlementService.ProcessSettlementAsync(new KoreNet.API.Services.SettlementRequest
            {
                TransactionId = request.TransactionId,
                Amount = request.Amount,
                Currency = request.Currency ?? "ZAR",
                SettlementRail = request.Rail ?? string.Empty,
                Priority = "STANDARD"
            });

            return StatusCode(result.Success ? StatusCodes.Status200OK : StatusCodes.Status502BadGateway, new
            {
                success = result.Success,
                result.SettlementId,
                transactionId = request.TransactionId,
                result.Status,
                result.Reference,
                result.BlockchainTxHash,
                result.Error,
                result.Timestamp
            });
        }
        /// <summary>
        /// Get Settlement.
        /// </summary>
        /// <param name="settlementId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{settlementId}")]
        public async Task<IActionResult> GetSettlement(string settlementId)
        {
            var status = await _settlementService.GetSettlementStatusAsync(settlementId);
            return Ok(new { success = true, settlementId, status, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Finalize.
        /// </summary>
        /// <param name="settlementId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{settlementId}/finalize")]
        public async Task<IActionResult> Finalize(string settlementId)
        {
            // Finality is whatever the settlement service reports; this endpoint never asserts it.
            var finality = await _settlementService.CalculateFinalityAsync(settlementId);
            var status = await _settlementService.GetSettlementStatusAsync(settlementId);
            return Ok(new
            {
                success = true,
                settlementId,
                status,
                finality,
                observedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Real Time Settle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("real-time")]
        public async Task<IActionResult> RealTimeSettle([FromBody] KSInitiateRequest request)
        {
            if (string.IsNullOrWhiteSpace(request?.TransactionId))
            {
                return BadRequest(new { success = false, error = "TRANSACTION_ID_REQUIRED" });
            }

            var result = await _settlementService.ProcessRealTimeSettlementAsync(new KoreNet.API.Services.SettlementRequest
            {
                TransactionId = request.TransactionId,
                Amount = request.Amount,
                Currency = request.Currency ?? "ZAR",
                SettlementRail = request.Rail ?? string.Empty,
                Priority = "REAL_TIME"
            });

            // Status and finality come from the settlement service; the API never asserts them.
            return StatusCode(result.Success ? 200 : 502, new
            {
                success = result.Success,
                settlementId = result.SettlementId,
                transactionId = request.TransactionId,
                mode = "REAL_TIME",
                status = result.Status,
                reference = result.Reference,
                finalityTimeSeconds = result.FinalityTimeSeconds,
                blockchainTxHash = result.BlockchainTxHash,
                error = string.IsNullOrWhiteSpace(result.Error) ? null : result.Error,
                timestamp = result.Timestamp
            });
        }
        /// <summary>
        /// Multi Party Settle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("multi-party")]
        public IActionResult MultiPartySettle([FromBody] KSMultiPartyRequest request)
        {
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "multi_party_settlement_provider_unavailable",
                detail = "No acknowledgement-capable multi-party settlement provider is registered for this route."
            });
        }
        /// <summary>
        /// List Pending.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pending")]
        public async Task<IActionResult> ListPending([FromQuery] string? window = null, CancellationToken ct = default)
            => Ok(await _settlementQuery.GetPendingAsync(window, ct));
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reconcile")]
        public async Task<IActionResult> Reconcile([FromBody] KSReconcileRequest request, CancellationToken ct = default)
            => Ok(await _settlementQuery.GetReconciliationAsync(request?.Window, ct));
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
        public IActionResult Metrics() => Ok(new { service = "KoreSettlement", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, settlementsProcessed = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreSettlement",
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
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "KoreSettlement",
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

    public class KSInitiateRequest { public string TransactionId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } public string? Rail { get; set; } }
    public class KSMultiPartyRequest { public int PartyCount { get; set; } public string[]? PartyIds { get; set; } }
    public class KSReconcileRequest { public string SettlementId { get; set; } = string.Empty; public string? LedgerSource { get; set; } public string? Window { get; set; } 
    }
}
