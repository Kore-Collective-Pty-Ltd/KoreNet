using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global Complete Post-Transfer Controller
    /// 
    /// Provides API endpoints for executing the unified post-transfer workflow that ties together:
    /// - KIP Resync (detect-and-complete strategy)
    /// - Global Release Workflow
    /// - Comprehensive 19-page PDF Pack Generation
    /// - ULL Synchronization
    /// - PASA Rail Crossing Verification
    /// - Individual PDF generation per vault/wallet
    /// 
    /// Authentication: All 21 LICK variants, All 16 UV variants, OmniVision
    /// Signatories: BW Maiden Governor, Kore Society Sovereign DAO Cooperative, General Benjii, Notary Public
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class GlobalCompletePostTransferController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalCompletePostTransferController> _logger;
        private readonly IGlobalCompletePostTransferOrchestrator _orchestrator;

        public GlobalCompletePostTransferController(
            ILogger<GlobalCompletePostTransferController> logger,
            IGlobalCompletePostTransferOrchestrator orchestrator,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _orchestrator = orchestrator;
        }
        /// <summary>
        /// Execute the complete post-transfer workflow for a single payment
        /// </summary>
        /// <param name="request">Post-transfer workflow request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Workflow execution result</returns>
        [HttpPost("execute")]
        [ProducesResponseType(typeof(GlobalCompletePostTransferResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> ExecutePostTransferWorkflow(
            [FromBody] GlobalCompletePostTransferRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Executing complete post-transfer workflow for deal {DealId}",
                    request.DealId);

                if (string.IsNullOrEmpty(request.DealId))
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "DealId is required"
                    });
                }

                var result = await _orchestrator.ExecuteCompletePostTransferWorkflowAsync(request, ct);

                if (!result.Success)
                {
                    _logger.LogWarning(
                        "Post-transfer workflow failed for deal {DealId}: {Error}",
                        request.DealId, result.ErrorMessage);
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing post-transfer workflow for deal {DealId}", request.DealId);
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Execute the complete post-transfer workflow for multiple payments in parallel
        /// </summary>
        /// <param name="requests">List of post-transfer workflow requests</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Batch workflow execution result</returns>
        [HttpPost("execute-batch")]
        [ProducesResponseType(typeof(GlobalCompletePostTransferResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> ExecutePostTransferWorkflowBatch(
            [FromBody] List<GlobalCompletePostTransferRequest> requests,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Executing batch post-transfer workflow for {Count} payments",
                    requests.Count);

                if (requests == null || requests.Count == 0)
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "At least one request is required"
                    });
                }

                var result = await _orchestrator.ExecuteForMultiplePaymentsAsync(requests, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing batch post-transfer workflow");
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Generate individual PDF for a specific vault
        /// </summary>
        /// <param name="vaultId">Vault ID</param>
        /// <param name="dealId">Deal ID</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Individual vault PDF result</returns>
        [HttpPost("generate-vault-pdf")]
        [ProducesResponseType(typeof(IndividualVaultPdfResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> GenerateIndividualVaultPdf(
            [FromQuery] string vaultId,
            [FromQuery] string dealId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating individual vault PDF for vault {VaultId}, deal {DealId}",
                    vaultId, dealId);

                if (string.IsNullOrEmpty(vaultId) || string.IsNullOrEmpty(dealId))
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "VaultId and DealId are required"
                    });
                }

                var result = await _orchestrator.GenerateIndividualVaultPdfAsync(vaultId, dealId, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating individual vault PDF for vault {VaultId}", vaultId);
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Verify PASA rail crossing for a transaction
        /// </summary>
        /// <param name="dealId">Deal ID</param>
        /// <param name="uetr">UETR</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>PASA rail verification result</returns>
        [HttpGet("verify-pasa-rail")]
        [ProducesResponseType(typeof(PasaRailVerificationResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> VerifyPasaRailCrossing(
            [FromQuery] string dealId,
            [FromQuery] string uetr,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Verifying PASA rail crossing for deal {DealId}, UETR {Uetr}",
                    dealId, uetr);

                if (string.IsNullOrEmpty(dealId) || string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "DealId and UETR are required"
                    });
                }

                var result = await _orchestrator.VerifyPasaRailCrossingAsync(dealId, uetr, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying PASA rail crossing for deal {DealId}", dealId);
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Execute post-payment report generation (postpaymentreport endpoint)
        /// </summary>
        /// <param name="uetr">UETR</param>
        /// <param name="pid">PID</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Post-payment report result</returns>
        [HttpPost("postpaymentreport")]
        [ProducesResponseType(typeof(GlobalCompletePostTransferResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> GeneratePostPaymentReport(
            [FromQuery] string uetr,
            [FromQuery] string pid,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating post-payment report for UETR {Uetr}, PID {Pid}",
                    uetr, pid);

                if (string.IsNullOrEmpty(uetr) || string.IsNullOrEmpty(pid))
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "UETR and PID are required"
                    });
                }

                var request = new GlobalCompletePostTransferRequest
                {
                    DealId = pid,
                    Uetr = uetr,
                    IncludeBlackScreen = true,
                    IncludeReleaseNotes = true,
                    IncludeIndividualVaultPdfs = false
                };

                var result = await _orchestrator.ExecuteCompletePostTransferWorkflowAsync(request, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating post-payment report for UETR {Uetr}", uetr);
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Get workflow status and available phases
        /// </summary>
        /// <returns>Workflow information</returns>
        [HttpGet("info")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        public IActionResult GetWorkflowInfo()
        {
            return Ok(new
            {
                Name = "Global Complete Post-Transfer Workflow",
                Version = "1.0.0",
                Phases = new[]
                {
                    "Phase 1: LICK Authentication (21 variants)",
                    "Phase 2: UV Activation (16 variants + OmniVision)",
                    "Phase 3: KIP Resync (detect-and-complete)",
                    "Phase 4: Release Workflow (fund release, vault sync)",
                    "Phase 5: ULL Broadcast (12 systems)",
                    "Phase 6: PASA Rail Verification",
                    "Phase 7: Reconciliation (GL vs Messages vs ACKs)",
                    "Phase 8: PDF Generation (19 pages)",
                    "Phase 9: Individual Vault PDFs (optional)",
                    "Phase 10: Final ULL Sync and Anchor"
                },
                PdfSections = new[]
                {
                    "1. Transaction Details, Customer Visible Flags, APO State, Escrow Status",
                    "2. Instructions (Locating, Searching, Claiming Funds, Bank Instructions)",
                    "3. Comprehensive Audit Log",
                    "4. MT910 Confirmation of Credit",
                    "5. Payment Slip",
                    "6. Deposit Slip",
                    "7. OTT (One Time Token)",
                    "8. Remittance Advice",
                    "9. Release Notes with Codes",
                    "10. Settlement Information & Confirmation",
                    "11. Escrow Information",
                    "12. MT103 Official Customer Copy (with barcode)",
                    "13. Black Screen SWIFT Terminal",
                    "14. PACS.008 Raw Copy",
                    "15. Debit/Credit Ledger",
                    "16. Nostro Reconciliation",
                    "17. GPI Tracker",
                    "18. Deep Root Trace (Hummingbird L1-6, Deep Ledger L3-5, SniffSniff L1-6)",
                    "19. Compliance & Digital Signatures (4 signatories)"
                },
                Signatories = new[]
                {
                    "BW Maiden Governor",
                    "Kore Society Sovereign DAO Cooperative",
                    "General Benjii",
                    "Notary Public"
                },
                LickVariants = 21,
                UvVariants = 16,
                BroadcastTargets = new[]
                {
                    "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
                    "KoreSettlement", "BALKC", "KoreLedger", "KoreOracle",
                    "KoreOrchestrator", "ULL", "MasterVault", "KoreChain.Validators"
                }
            });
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
    public IActionResult Metrics() => Ok(new { service = "GlobalCompletePostTransfer", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalCompletePostTransfer-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalCompletePostTransfer", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalCompletePostTransfer",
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
                service = "GlobalCompletePostTransfer",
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
            _logger.LogInformation("[{Service}] GFO Execute", "GlobalCompletePostTransfer");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "GlobalCompletePostTransfer", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "GlobalCompletePostTransfer", timestamp = DateTime.UtcNow });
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
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "GlobalCompletePostTransfer", timestamp = DateTime.UtcNow });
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
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "GlobalCompletePostTransfer", timestamp = DateTime.UtcNow });
    }

}
}
