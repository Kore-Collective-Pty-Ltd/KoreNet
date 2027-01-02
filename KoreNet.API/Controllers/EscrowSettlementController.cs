using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Utilities;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using KoreNet.API.Helpers;
namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Escrow Settlement Controller - Uses LICK signature authentication (x-lick-sig, x-lick-ts headers)
    /// </summary>
    [ApiController]
    [Authorize]
    [Route("api/escrow/ops")]
    public partial class EscrowSettlementOpsController : ControllerBase
    {
        private global::Common.Fabric.Services.IUniversalLickService _lickService => HttpContext.RequestServices.GetRequiredService<global::Common.Fabric.Services.IUniversalLickService>();
        private global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService => HttpContext.RequestServices.GetRequiredService<global::Common.Fabric.Services.IUniversalVisibilityService>();
        private readonly ILogger<EscrowSettlementOpsController> _logger;
        private readonly IEscrowSettlementService _escrowService;
        public EscrowSettlementOpsController(
            ILogger<EscrowSettlementOpsController> logger,
            IEscrowSettlementService escrowService)
        {
            _logger = logger;
            _escrowService = escrowService;
        }
        /// <summary>
        /// </summary>
        [HttpPost("settlement/initiate")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        [ProducesResponseType(typeof(EscrowSettlementResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> InitiateEscrowSettlement(
            [FromBody] EscrowSettlementRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Received escrow settlement request for {Amount} {Currency} to {Beneficiary}",
                    request.Amount, request.Currency, request.Beneficiary.AccountName);
                if (request.Amount <= 0)
                {
                    return BadRequest(new { error = "Amount must be greater than zero" });
                }
                if (string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new { error = "Currency is required" });
                }
                if (string.IsNullOrEmpty(request.Beneficiary.AccountName) ||
                    string.IsNullOrEmpty(request.Beneficiary.AccountNumber))
                {
                    return BadRequest(new { error = "Beneficiary account details are required" });
                }
                var result = await _escrowService.InitiateEscrowSettlementAsync(request, ct);
                if (!result.Success)
                {
                    return BadRequest(new { error = result.ErrorMessage, result });
                }
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating escrow settlement");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// </summary>
        [HttpGet("settlement/monitor/{uetr}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(BankCreditConfirmation), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> MonitorBankCreditConfirmation(
            string uetr,
            [FromQuery] int timeoutMinutes = 120,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Monitoring bank credit confirmation for UETR: {Uetr}", uetr);
                var confirmation = await _escrowService.MonitorBankCreditConfirmationAsync(
                    uetr, timeoutMinutes, ct);
                if (!confirmation.CreditConfirmed)
                {
                    return NotFound(new { error = "Bank credit confirmation not received", confirmation });
                }
                return Ok(confirmation);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error monitoring bank credit confirmation");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// </summary>
        [HttpPost("settlement/release/{escrowId}")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        [ProducesResponseType(typeof(MultisigReleaseRequest), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        public async Task<IActionResult> ExecuteMultisigRelease(
            string escrowId,
            [FromBody] PostingAcceptanceAck postingAcceptance,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing multisig release for escrow: {EscrowId}", escrowId);
                // Escrow release is gated on ACK_POSTING_ACCEPTED — authoritative
                // bank-agent acceptance of the posting instruction — verified
                // server-side against recorded RTN evidence. Beneficiary-credit
                // proof (MT910/camt.054) cannot exist until after release + posting,
                // so it is not and must not be a release precondition.
                if (postingAcceptance is null
                    || (string.IsNullOrWhiteSpace(postingAcceptance.Uetr)
                        && string.IsNullOrWhiteSpace(postingAcceptance.InstructionId)
                        && string.IsNullOrWhiteSpace(postingAcceptance.AcceptanceReference)
                        && string.IsNullOrWhiteSpace(postingAcceptance.UpstreamDigest)))
                {
                    return BadRequest(new { error = "A posting acceptance acknowledgement (ACK_POSTING_ACCEPTED) is required before release" });
                }
                var releaseRequest = await _escrowService.ExecuteMultisigReleaseAsync(
                    escrowId, postingAcceptance, ct);
                return Ok(releaseRequest);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing multisig release");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Body-based release for escrow ids that cannot be expressed as a single
        /// route segment (server-side ids contain '/').
        /// </summary>
        [HttpPost("settlement/release")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        [ProducesResponseType(typeof(MultisigReleaseRequest), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        public async Task<IActionResult> ExecuteMultisigReleaseByBody(
            [FromBody] ExecuteReleaseRequest request,
            CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(request.EscrowId))
                {
                    return BadRequest(new { error = "escrowId is required" });
                }
                if (request.PostingAcceptance == null
                    || (string.IsNullOrWhiteSpace(request.PostingAcceptance.Uetr)
                        && string.IsNullOrWhiteSpace(request.PostingAcceptance.InstructionId)
                        && string.IsNullOrWhiteSpace(request.PostingAcceptance.AcceptanceReference)
                        && string.IsNullOrWhiteSpace(request.PostingAcceptance.UpstreamDigest)))
                {
                    return BadRequest(new { error = "A posting acceptance acknowledgement (ACK_POSTING_ACCEPTED) is required before release" });
                }
                _logger.LogInformation("Executing multisig release for escrow: {EscrowId}", request.EscrowId);
                var releaseRequest = await _escrowService.ExecuteMultisigReleaseAsync(
                    request.EscrowId, request.PostingAcceptance, ct);
                return Ok(releaseRequest);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing multisig release");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Deliver the settlement leg for a dual-signed escrow that was locked
        /// without a payment instruction. The leg runs through universal settlement
        /// (ledger sync + ULL broadcast — no external rail). Idempotent on
        /// SETTLED_INTERNAL. Body-based escrowId — server-side ids contain '/'.
        /// </summary>
        [HttpPost("settlement/dispatch-bank-leg")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        [ProducesResponseType(typeof(BankLegDispatchResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        public async Task<IActionResult> DispatchBankLeg(
            [FromBody] BankLegDispatchRequest request,
            CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(request.EscrowId))
                {
                    return BadRequest(new { error = "escrowId is required" });
                }
                _logger.LogInformation("Dispatching bank leg for escrow: {EscrowId}", request.EscrowId);
                var result = await _escrowService.DispatchBankLegAsync(request.EscrowId, ct, request.ConfirmNotDuplicate);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error dispatching bank leg");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Owner bulk release (owner designation 2026-12-25): one authenticated owner
        /// ceremony signs and releases every escrow pending to date, regardless of the
        /// quorum that would otherwise apply — the owner is exempt from the
        /// two-signatory requirement. Roster-owner enforcement is fail-closed inside
        /// the service; the confirmation phrase is the owner's explicit gate.
        /// Each item carries its own genuine LICK signature, honestly labelled
        /// OWNER_SINGLE_SIGNATURE — nothing is fabricated, failures are itemized.
        /// </summary>
        [HttpPost("settlement/owner-release-all")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        [ProducesResponseType(typeof(OwnerBulkReleaseResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        public async Task<IActionResult> OwnerReleaseAll(
            [FromBody] OwnerBulkReleaseRequest request,
            CancellationToken ct = default)
        {
            try
            {
                if (!string.Equals(request?.ConfirmationPhrase, "CONFIRM OWNER RELEASE ALL PENDING", StringComparison.Ordinal))
                {
                    return BadRequest(new { error = "Exact confirmation phrase required: CONFIRM OWNER RELEASE ALL PENDING" });
                }
                _logger.LogWarning("Owner bulk release invoked by authenticated caller");
                var result = await _escrowService.ExecuteOwnerReleaseAllAsync(request.AsOf, request.SignerName, ct);
                if (!string.IsNullOrEmpty(result.ErrorMessage) && result.Candidates == 0 && result.Items.Count == 0)
                {
                    return StatusCode(403, new { error = result.ErrorMessage });
                }
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing owner bulk release");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("settlement/portal/{escrowId}")]
        [ProducesResponseType(typeof(ClientPortalUpdate), 200)]
        public async Task<IActionResult> UpdateClientPortal(
            string escrowId,
            [FromQuery] bool fundsVisible = true,
            [FromQuery] bool spendable = true,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Updating client portal for escrow: {EscrowId}", escrowId);
                var update = await _escrowService.UpdateClientPortalAsync(
                    escrowId, fundsVisible, spendable, ct);
                return Ok(update);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating client portal");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// </summary>
        [HttpPost("settlement/sign-off")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        [ProducesResponseType(typeof(SignOffResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        public async Task<IActionResult> ExecuteSignOff(
            [FromBody] SignOffRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing sign-off for escrow: {EscrowId}, Role: {SignerRole}",
                    LogSanitizer.Safe(request.EscrowId, 100),
                    LogSanitizer.Safe(request.SignerRole, 50));
                if (string.IsNullOrEmpty(request.EscrowId))
                {
                    return BadRequest(new { error = "EscrowId is required" });
                }
                if (string.IsNullOrEmpty(request.SignerName) || string.IsNullOrEmpty(request.SignerRole))
                {
                    return BadRequest(new { error = "Signer name and role are required" });
                }
                var result = await _escrowService.ExecuteSignOffAsync(request, ct);
                if (!result.Success)
                {
                    return BadRequest(new { error = result.ErrorMessage, result });
                }
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing sign-off for escrow: {EscrowId}", LogSanitizer.Safe(request?.EscrowId, 100));
                return StatusCode(500, new { error = "An error occurred while processing the sign-off request", code = "SIGNOFF_ERROR" });
            }
        }
        // settlement/status moved to EscrowStatusController (lightweight, no heavy DI)
        /// <summary>
        /// </summary>
        [HttpPost("settlement/rollback")]
        [ProducesResponseType(typeof(EscrowRollbackResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteRollback(
            [FromBody] EscrowRollbackRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogWarning("Executing rollback for escrow: {EscrowId}", request.EscrowId);
                var result = await _escrowService.ExecuteRollbackAsync(request, ct);
                if (!result.Success)
                {
                    return BadRequest(new { error = result.ErrorMessage, result });
                }
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing rollback");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// </summary>
        [HttpPost("postpaymentreport")]
        [ProducesResponseType(typeof(PostPaymentReportResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> GeneratePostPaymentReport(
            [FromQuery] string uetr,
            [FromQuery] string pid,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating post-payment report for UETR: {Uetr}, PID: {Pid}", uetr, pid);
                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new { error = "UETR parameter is required" });
                }
                if (string.IsNullOrEmpty(pid))
                {
                    return BadRequest(new { error = "PID parameter is required" });
                }
                // Truthful blocked: this route previously returned Success=true with a
                // ReportPath to a PDF that was never generated, listing components
                // (verifiable credit, compliance certificate, notarization) that do
                // not exist. Canonical implementation: PostPaymentReportController
                // (api/postpaymentreport, authorized, SettlementCompletionService + PDF).
                return StatusCode(501, new
                {
                    success = false,
                    error = "Post-payment report generation is not available on this route.",
                    canonicalEndpoint = "api/postpaymentreport",
                    uetr,
                    pid,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating post-payment report");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        // health, readiness, metrics moved to EscrowStatusController (lightweight, no heavy DI)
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "EscrowSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("EscrowSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "EscrowSettlement",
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
                service = "EscrowSettlement",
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
    public class PostPaymentReportResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string Pid { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ReportPath { get; set; } = string.Empty;
        public List<string> Components { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
