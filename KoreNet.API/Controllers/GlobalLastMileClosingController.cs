using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global Last Mile Closing Controller - System-wide end-of-day/end-of-period closing operations
    /// Coordinates closing operations across all jurisdictions with comprehensive documentation
    /// Version 7.7.7 - Production-ready implementation
    /// </summary>
    [ApiController]
    [Route("api/global-last-mile-closing")]
    [Authorize]
    public class GlobalLastMileClosingController : ControllerBase
    {
        private readonly IGlobalLastMileClosingOrchestrator _orchestrator;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalLastMileClosingController> _logger;

        public GlobalLastMileClosingController(
            IGlobalLastMileClosingOrchestrator orchestrator,
            ILogger<GlobalLastMileClosingController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _logger = logger;
        }
        /// <summary>
        /// Execute global last mile closing across all jurisdictions
        /// </summary>
        [HttpPost("execute")]
        [ProducesResponseType(typeof(GlobalLastMileClosingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGlobalClosing(
            [FromBody] GlobalLastMileClosingRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Executing global last mile closing for date {ClosingDate}, requested by {RequestedBy}",
                    request.ClosingDate, request.RequestedBy);

                var result = await _orchestrator.ExecuteGlobalClosingAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute global last mile closing");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute global last mile closing with auto-configuration (AllowAnonymous for scheduled jobs)
        /// </summary>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalLastMileClosingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGlobalClosingAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global last mile closing");

                var request = new GlobalLastMileClosingRequest
                {
                    ClosingDate = DateTime.UtcNow.Date,
                    ClosingType = "EOD",
                    RequestedBy = "AutoScheduler",
                    ExecuteGFOProtocol = true,
                    GenerateVaultDocumentation = true,
                    ConcludeEscrowContracts = true
                };

                var result = await _orchestrator.ExecuteGlobalClosingAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global last mile closing");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get global closing visibility report across all jurisdictions
        /// </summary>
        [HttpGet("visibility-report")]
        [ProducesResponseType(typeof(GlobalClosingVisibilityReport), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetGlobalClosingVisibilityReport(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Generating global closing visibility report");

                var report = await _orchestrator.GetGlobalClosingVisibilityReportAsync(ct);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to generate global closing visibility report");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Sync all ledgers globally for closing
        /// </summary>
        [HttpPost("sync-ledgers/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalClosingLedgerSyncResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SyncAllLedgersGlobally(
            string globalClosingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Syncing all ledgers globally for closing {GlobalClosingId}",
                    globalClosingId);

                var result = await _orchestrator.SyncAllLedgersGloballyAsync(globalClosingId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to sync ledgers globally for closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute GFO protocol for global closing finalization
        /// </summary>
        [HttpPost("execute-gfo/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalGFOClosingResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGlobalGFOClosingProtocol(
            string globalClosingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Executing GFO protocol for global closing {GlobalClosingId}",
                    globalClosingId);

                var result = await _orchestrator.ExecuteGlobalGFOClosingProtocolAsync(globalClosingId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute GFO protocol for global closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Conclude escrow contracts with smart contract finalization
        /// </summary>
        [HttpPost("conclude-escrows/{globalClosingId}")]
        [ProducesResponseType(typeof(EscrowConclusionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ConcludeEscrowContracts(
            string globalClosingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Concluding escrow contracts for global closing {GlobalClosingId}",
                    globalClosingId);

                var result = await _orchestrator.ConcludeEscrowContractsAsync(globalClosingId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to conclude escrow contracts for global closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate individual vault release documentation (PDF)
        /// </summary>
        [HttpPost("vault-documentation/{globalClosingId}/{vaultId}")]
        [ProducesResponseType(typeof(VaultReleaseDocumentation), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateVaultReleaseDocumentation(
            string globalClosingId,
            string vaultId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Generating vault release documentation for {VaultId} in global closing {GlobalClosingId}",
                    vaultId, globalClosingId);

                var result = await _orchestrator.GenerateVaultReleaseDocumentationAsync(globalClosingId, vaultId, ct);

                if (string.IsNullOrEmpty(result.ErrorMessage))
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to generate vault documentation for {VaultId}", vaultId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate comprehensive global closing report pack
        /// </summary>
        [HttpPost("report-pack/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalClosingReportPack), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateGlobalClosingReportPack(
            string globalClosingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Generating global closing report pack for {GlobalClosingId}",
                    globalClosingId);

                var result = await _orchestrator.GenerateGlobalClosingReportPackAsync(globalClosingId, ct);

                if (string.IsNullOrEmpty(result.ErrorMessage))
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to generate report pack for global closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Broadcast global closing status to all ULL targets
        /// </summary>
        [HttpPost("broadcast-ull/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalClosingBroadcastResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastGlobalClosingToULL(
            string globalClosingId,
            [FromBody] GlobalLastMileClosingResult result,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Broadcasting global closing {GlobalClosingId} to all ULL targets",
                    globalClosingId);

                var broadcastResult = await _orchestrator.BroadcastGlobalClosingToULLAsync(globalClosingId, result, ct);

                if (broadcastResult.Success)
                {
                    return Ok(broadcastResult);
                }

                return BadRequest(new { error = broadcastResult.ErrorMessage, result = broadcastResult });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to broadcast global closing {GlobalClosingId} to ULL", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get global closing metrics across all jurisdictions
        /// </summary>
        [HttpGet("metrics")]
        [ProducesResponseType(typeof(GlobalClosingMetrics), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetGlobalClosingMetrics(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Retrieving global closing metrics");

                var metrics = await _orchestrator.GetGlobalClosingMetricsAsync(ct);
                return Ok(metrics);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to retrieve global closing metrics");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute complete release workflow for all vaults
        /// Sequence: fund release -> dissolve pairings -> master vault sync -> ULL broadcast -> reinstate pairings -> documentation
        /// </summary>
        [HttpPost("release-workflow/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalReleaseWorkflowResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteGlobalReleaseWorkflow(
            string globalClosingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Executing global release workflow for closing {GlobalClosingId}",
                    globalClosingId);

                var result = await _orchestrator.ExecuteGlobalReleaseWorkflowAsync(globalClosingId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute release workflow for global closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate four-signatory digital notarization for closing documents
        /// Signatories: BW Maiden Governor, Kore Society Sovereign DAO Cooperative, General Benjii, Notary Public
        /// </summary>
        [HttpPost("notarization/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalClosingNotarizationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateFourSignatoryNotarization(
            string globalClosingId,
            [FromQuery] string documentType = "GlobalClosingReport",
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Generating four-signatory notarization for {DocumentType} in closing {GlobalClosingId}",
                    documentType, globalClosingId);

                var result = await _orchestrator.GenerateFourSignatoryNotarizationAsync(globalClosingId, documentType, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to generate notarization for global closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Retrieve Standard Settlement Instructions (SSI) for all jurisdictions
        /// </summary>
        [HttpGet("ssi")]
        [ProducesResponseType(typeof(GlobalSSIResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetGlobalStandardSettlementInstructions(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Retrieving global SSI for all jurisdictions");

                var result = await _orchestrator.GetGlobalStandardSettlementInstructionsAsync(ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to retrieve global SSI");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate comprehensive trace documentation with all trace levels
        /// Includes: Deep ledger traces L3-5, Hummingbird L1-6, SniffSniff L1-6, downstream traces
        /// </summary>
        [HttpPost("trace-documentation/{globalClosingId}/{transactionId}")]
        [ProducesResponseType(typeof(ComprehensiveTraceDocumentation), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateComprehensiveTraceDocumentation(
            string globalClosingId,
            string transactionId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Generating comprehensive trace documentation for transaction {TransactionId} in closing {GlobalClosingId}",
                    transactionId, globalClosingId);

                var result = await _orchestrator.GenerateComprehensiveTraceDocumentationAsync(globalClosingId, transactionId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to generate trace documentation for transaction {TransactionId}", transactionId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate KIP Report Pack on Kore Collective template
        /// </summary>
        [HttpPost("kip-report-pack/{globalClosingId}")]
        [ProducesResponseType(typeof(GlobalClosingKIPReportPackResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateKIPReportPack(
            string globalClosingId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "API: Generating KIP Report Pack for global closing {GlobalClosingId}",
                    globalClosingId);

                var result = await _orchestrator.GenerateKIPReportPackAsync(globalClosingId, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to generate KIP Report Pack for global closing {GlobalClosingId}", globalClosingId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Health check endpoint for global last mile closing service
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        public IActionResult HealthCheck()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalLastMileClosing-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalLastMileClosing", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalLastMileClosing",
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
                service = "GlobalLastMileClosing",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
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
=======
    [HttpPost("cross-integration/sync")]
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
=======
    [HttpPost("orchestrator/execute")]
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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

}
}
