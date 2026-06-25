using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class TransactionProcessorController : ControllerBase
    {
        private readonly ITransactionProcessorService _processorService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<TransactionProcessorController> _logger;

        public TransactionProcessorController(
            ITransactionProcessorService processorService,
            IAuditTrail auditTrail,
            ILogger<TransactionProcessorController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _processorService = processorService;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Process a batch of transactions through the KoreNet transaction flow
        /// </summary>
        [HttpPost("process-batch")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ProcessTransactionBatch([FromBody] ProcessTransactionBatchRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("TransactionProcessor.ProcessBatch", 
                    new { TransactionCount = request.Transactions?.Count ?? 0, request.DryRun });

                var result = await _processorService.ProcessTransactionBatchAsync(request);

                return Ok(new
                {
                    success = result.Success,
                    processedCount = result.ProcessedCount,
                    failedCount = result.FailedCount,
                    settlementReport = result.SettlementReport,
                    errors = result.Errors,
                    processingId = result.ProcessingId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process transaction batch");
                throw;
            }
        }
        /// <summary>
        /// Process transactions from real KoreNet document formats
        /// </summary>
        [HttpPost("process-from-docs")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ProcessFromDocuments([FromBody] ProcessFromDocumentsRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("TransactionProcessor.ProcessFromDocs", 
                    new { DocumentCount = request.DocumentPaths?.Count ?? 0, request.DryRun });

                var result = await _processorService.ProcessFromDocumentsAsync(request);

                return Ok(new
                {
                    success = result.Success,
                    extractedCount = result.ExtractedCount,
                    processedCount = result.ProcessedCount,
                    failedCount = result.FailedCount,
                    settlementReport = result.SettlementReport,
                    errors = result.Errors,
                    processingId = result.ProcessingId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process transactions from documents");
                throw;
            }
        }
        /// <summary>
        /// Get processing status and results
        /// </summary>
        [HttpGet("status/{processingId}")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> GetProcessingStatus([FromRoute] string processingId)
        {
            try
            {
                var status = await _processorService.GetProcessingStatusAsync(processingId);
                
                if (status == null)
                {
                    return NotFound(new { error = "Processing session not found" });
                }

                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get processing status for {ProcessingId}", processingId);
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get settlement report for a processing session
        /// </summary>
        [HttpGet("settlement-report/{processingId}")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> GetSettlementReport([FromRoute] string processingId)
        {
            try
            {
                var report = await _processorService.GetSettlementReportAsync(processingId);
                
                if (report == null)
                {
                    return NotFound(new { error = "Settlement report not found" });
                }

                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get settlement report for {ProcessingId}", processingId);
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Webhook endpoint for external transaction events
        /// </summary>
        [HttpPost("webhook/transaction-event")]
        [AllowAnonymous]
        public async Task<IActionResult> TransactionEventWebhook([FromBody] TransactionEventWebhookRequest request)
        {
            try
            {
                // Validate LICK authentication if present
                if (HttpContext.Items.TryGetValue("LICKAuthenticated", out var lickAuthenticated) &&
                    lickAuthenticated is true)
                {
                    await _processorService.HandleTransactionEventAsync(request);
                    return Ok(new { success = true, message = "Event processed" });
                }

                return Unauthorized(new { error = "LICK authentication required" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process transaction event webhook");
                return BadRequest(new { error = ex.Message });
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
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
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
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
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
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TransactionProcessor",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
<<<<<<< HEAD
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
=======
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TransactionProcessor-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TransactionProcessor", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TransactionProcessor",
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
                service = "TransactionProcessor",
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
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
    [HttpPost("cross-integration/sync")]
=======
>>>>>>> origin/main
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
<<<<<<< HEAD
    [HttpPost("orchestrator/execute")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}

}
