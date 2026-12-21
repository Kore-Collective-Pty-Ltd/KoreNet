using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Atomic Settlement Controller - Uses LICK signature authentication (x-lick-sig, x-lick-ts headers).
    /// Provides atomic settlement with Infinity treasury fund pulling, preliminary 100K pre-payment
    /// tests, batch settlement, and sim→prod payment remediation with superadmin/apex/sovereign/godmode authority.
    /// </summary>
    [ApiController]
    [Authorize]
    [Route("api/[controller]")]
    public class AtomicSettlementController : ControllerBase
        {
            private readonly ILogger<AtomicSettlementController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IAtomicSettlementService _atomicSettlementService;
        private readonly IBankDocumentRetrievalService _bankDocumentRetrievalService;

        public AtomicSettlementController(
            IAtomicSettlementService atomicSettlementService,
            IBankDocumentRetrievalService bankDocumentRetrievalService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _atomicSettlementService = atomicSettlementService;
            _bankDocumentRetrievalService = bankDocumentRetrievalService;
        }

        /// <summary>
        /// Execution-path input hardening. The MCP layer validates its own schema, but this
        /// controller is also reachable directly through the cluster/ingress — validation must
        /// hold at the API boundary itself. Fail-closed with 400 on junk execution requests:
        /// empty settlement reference, negative legs, or a zero-value total (a zero-amount
        /// "settlement" is never a real execution — it is noise or probing).
        /// </summary>
        private static string? ValidateExecutionAmounts(string? settlementId, decimal obligeeAmount, decimal lenderAmount)
        {
            if (string.IsNullOrWhiteSpace(settlementId))
                return "settlementId is required for execution.";
            if (obligeeAmount < 0 || lenderAmount < 0)
                return "Negative settlement legs are not executable.";
            if (obligeeAmount + lenderAmount <= 0)
                return "Zero-value atomic settlement requests are not executable — refusing to create empty settlement records.";
            return null;
        }

        // ── Rail-Specific Settlement ──
        /// <summary>
        /// Execute Fed Now Settlement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fednow")]
        public async Task<IActionResult> ExecuteFedNowSettlement([FromBody] FedNowSettlementRequest request)
        {
            var result = await _atomicSettlementService.ExecuteFedNowSettlementAsync(request);
            return result.Success ? Ok(result) : StatusCode(502, result);
        }
        /// <summary>
        /// Execute Ripple Net Settlement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ripplenet")]
        public async Task<IActionResult> ExecuteRippleNetSettlement([FromBody] RippleNetSettlementRequest request)
        {
            var result = await _atomicSettlementService.ExecuteRippleNetSettlementAsync(request);
            return result.Success ? Ok(result) : StatusCode(502, result);
        }
        /// <summary>
        /// Execute CBDC Settlement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cbdc")]
        public async Task<IActionResult> ExecuteCBDCSettlement([FromBody] CBDCSettlementRequest request)
        {
            var result = await _atomicSettlementService.ExecuteCBDCRailsSettlementAsync(request);
            return result.Success ? Ok(result) : StatusCode(502, result);
        }
        /// <summary>
        /// Execute Atomic Settlement using the canonical body-based atomic request contract.
        /// </summary>
        /// <param name="request">The atomic settlement request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("atomic")]
        public async Task<IActionResult> ExecuteAtomicSettlement([FromBody] AtomicSettlementExecutionRequest request, CancellationToken ct)
        {
            var validationError = ValidateExecutionAmounts(request?.SettlementId, request?.ObligeeAmount ?? 0, request?.LenderAmount ?? 0);
            if (validationError != null)
                return BadRequest(new { success = false, error = validationError, status = "REJECTED_VALIDATION" });
            var result = await _atomicSettlementService.ExecuteAtomicSettlementAsync(request!, ct);
            return result.Success ? Ok(result) : StatusCode(502, result);
        }
        [HttpPost("atomic/legacy")]
        public async Task<IActionResult> ExecuteAtomicSettlementLegacy(
            [FromQuery] string settlementId,
            [FromQuery] decimal obligeeAmount,
            [FromQuery] decimal lenderAmount)
        {
            var validationError = ValidateExecutionAmounts(settlementId, obligeeAmount, lenderAmount);
            if (validationError != null)
                return BadRequest(new { success = false, error = validationError, status = "REJECTED_VALIDATION" });
            var result = await _atomicSettlementService.ExecuteAtomicSettlementAsync(settlementId, obligeeAmount, lenderAmount);
            return result.Success ? Ok(result) : StatusCode(502, result);
        }

        // ── Infinity Fund Atomic Settlement ──
        /// <summary>
        /// Execute an atomic settlement pulling Infinity funds from the nearest active treasury account.
        /// Runs a preliminary 100K pre-payment test (same currency) before executing the real payment.
        /// Uses superadmin override + full apex sovereign authority + godmode.
        /// Fail-closed: if the pre-payment test fails, the real payment is NOT executed.
        /// </summary>
        [HttpPost("infinity-settlement")]
        public async Task<IActionResult> ExecuteInfinityFundSettlement(
            [FromBody] InfinityFundSettlementRequest request, CancellationToken ct)
        {
            var result = await _atomicSettlementService.ExecuteInfinityFundSettlementAsync(request, ct);
            return result.Success ? Ok(result) : StatusCode(502, result);
        }

        // ── Preliminary Pre-Payment Test ──
        /// <summary>
        /// Execute a standalone preliminary 100K pre-payment test to validate the full settlement path.
        /// Tests: liquidity, compliance, sanctions, rail reachability, destination validity,
        /// nostro funding, governance gate, settlement release gate, ULL broadcast, and ledger posting.
        /// </summary>
        [HttpPost("pre-payment-test")]
        public async Task<IActionResult> ExecutePrePaymentTest(
            [FromBody] PrePaymentTestRequest request, CancellationToken ct)
        {
            var result = await _atomicSettlementService.ExecutePrePaymentTestAsync(request, ct);
            return result.Success ? Ok(result) : StatusCode(422, result);
        }

        // ── Batch Atomic Settlement ──
        /// <summary>
        /// Execute atomic settlements for multiple payments, each preceded by its own 100K pre-payment test.
        /// All payments pull Infinity funds from the nearest active treasury account.
        /// </summary>
        [HttpPost("batch")]
        public async Task<IActionResult> ExecuteBatchSettlement(
            [FromBody] BatchAtomicSettlementRequest request, CancellationToken ct)
        {
            var result = await _atomicSettlementService.ExecuteBatchSettlementAsync(request, ct);
            return result.Success ? Ok(result) : StatusCode(207, result);
        }

        // ── Payment Remediation (Sim → Prod) ──
        /// <summary>
        /// Remediate existing payments: convert all simulations to production mode,
        /// re-originate from an active treasury account with an active operational account,
        /// source Infinity funds from the nearest active treasury, and apply superadmin override
        /// + full apex sovereign authority + godmode.
        /// </summary>
        [HttpPost("remediate")]
        public async Task<IActionResult> RemediateExistingPayments(
            [FromBody] PaymentRemediationRequest request, CancellationToken ct)
        {
            var result = await _atomicSettlementService.RemediateExistingPaymentsAsync(request, ct);
            return result.Success ? Ok(result) : StatusCode(207, result);
        }

        // ── Bank Document Retrieval ──
        /// <summary>
        /// Retrieve bank-issued documents (POPs, slips, replies) for specified payments from the sender's
        /// bank connector. Returns raw bank-issued TXT files (verifiable, untouched) and bank-branded PDFs
        /// packaged in a ZIP with folder structure: /{receiving_bank}/{payment_id}/documents.
        /// </summary>
        [HttpPost("documents/retrieve")]
        public async Task<IActionResult> RetrievePaymentDocuments(
            [FromBody] BankDocumentRetrievalRequest request, CancellationToken ct)
        {
            var result = await _bankDocumentRetrievalService.RetrievePaymentDocumentsAsync(request, ct);
            if (!result.Success)
                return StatusCode(207, result);

            return Ok(result);
        }
        /// <summary>
        /// Download bank documents as a ZIP archive for the specified payments.
        /// Returns the ZIP file directly as application/zip for download.
        /// </summary>
        [HttpPost("documents/download")]
        public async Task<IActionResult> DownloadPaymentDocuments(
            [FromBody] BankDocumentRetrievalRequest request, CancellationToken ct)
        {
            var result = await _bankDocumentRetrievalService.RetrievePaymentDocumentsAsync(request, ct);
            if (result.ZipArchiveBytes.Length == 0)
                return StatusCode(502, new { error = "Failed to build document archive", details = result.Errors });

            return File(result.ZipArchiveBytes, "application/zip", result.ZipFileName);
        }
        /// <summary>
        /// Retrieve and download bank documents for a specific settlement by ID.
        /// </summary>
        [HttpGet("documents/settlement/{settlementId}")]
        public async Task<IActionResult> DownloadSettlementDocuments(
            string settlementId, [FromQuery] string senderBankCode, CancellationToken ct)
        {
            var result = await _bankDocumentRetrievalService.RetrieveSettlementDocumentsAsync(settlementId, senderBankCode, ct);
            if (result.ZipArchiveBytes.Length == 0)
                return StatusCode(502, new { error = "Failed to build document archive", details = result.Errors });

            return File(result.ZipArchiveBytes, "application/zip", result.ZipFileName);
        }
        /// <summary>
        /// Retrieve and download bank documents for a specific batch by ID.
        /// </summary>
        [HttpGet("documents/batch/{batchId}")]
        public async Task<IActionResult> DownloadBatchDocuments(
            string batchId, [FromQuery] string senderBankCode, CancellationToken ct)
        {
            var result = await _bankDocumentRetrievalService.RetrieveBatchDocumentsAsync(batchId, senderBankCode, ct);
            if (result.ZipArchiveBytes.Length == 0)
                return StatusCode(502, new { error = "Failed to build document archive", details = result.Errors });

            return File(result.ZipArchiveBytes, "application/zip", result.ZipFileName);
        }
        /// <summary>
        /// Retrieve and download bank documents for a specific remediation by ID.
        /// </summary>
        [HttpGet("documents/remediation/{remediationId}")]
        public async Task<IActionResult> DownloadRemediationDocuments(
            string remediationId, [FromQuery] string senderBankCode, CancellationToken ct)
        {
            var result = await _bankDocumentRetrievalService.RetrieveRemediationDocumentsAsync(remediationId, senderBankCode, ct);
            if (result.ZipArchiveBytes.Length == 0)
                return StatusCode(502, new { error = "Failed to build document archive", details = result.Errors });

            return File(result.ZipArchiveBytes, "application/zip", result.ZipFileName);
        }

        // ── Health / Readiness / Metrics ──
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
                service = "AtomicSettlement",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                version = "7.7.7",
                mode = "PRODUCTION",
                capabilities = new
                {
                    infinityFundSettlement = true,
                    prePaymentTest = true,
                    batchSettlement = true,
                    paymentRemediation = true,
                    simToProductionConversion = true,
                    bankDocumentRetrieval = true,
                    documentFormats = new[] { "raw_txt", "bank_branded_pdf" },
                    zipPackaging = true
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        // ── Cross-Integration ──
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
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "AtomicSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("AtomicSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "AtomicSettlement",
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
                service = "AtomicSettlement",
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
}
