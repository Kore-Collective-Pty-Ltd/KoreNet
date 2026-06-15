using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.GBCC;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// GBCC Operational Authority Controller
    /// Brings GBCC from OBSERVE mode to FULL OPERATIONAL AUTHORITY for live treasury execution
    /// Scope: GLOBAL | ALL REGIONS | ALL BANKS | ALL ACTIVE LEDGERS
    /// </summary>
    [ApiController]
    [Route("api/gbcc/authority")]
    [Authorize]
    public partial class GBCCOperationalAuthorityController : ControllerBase
    {
        private readonly IGBCCOperationalAuthorityService _authorityService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GBCCOperationalAuthorityController> _logger;

        public GBCCOperationalAuthorityController(
            IGBCCOperationalAuthorityService authorityService,
            ILogger<GBCCOperationalAuthorityController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _authorityService = authorityService;
            _logger = logger;
        }
        /// <summary>
        /// Activate GBCC Full Operational Authority
        /// Enables all 7 subsystems: TOEB, FPA, DVM, CBTO, Sentinel Authority, Ops Contact Resolver, C2C Verifier
        /// </summary>
        [HttpPost("activate")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GBCCOperationalAuthorityResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ActivateFullOperationalAuthority(
            [FromBody] GBCCOperationalAuthorityRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "GBCC AUTHORITY API: Activation requested by {RequestedBy} - Scope: {Scope}",
                    request.RequestedBy, request.Scope);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.ActivateFullOperationalAuthorityAsync(request, ct);

                if (result.Success)
                {
                    _logger.LogInformation(
                        "GBCC AUTHORITY API: Activation successful - {ActivationId} | Hash: {Hash}",
                        result.ActivationId, result.ConfirmationHash);

                    return Ok(new
                    {
                        success = true,
                        message = result.ConfirmationArtifact,
                        data = result
                    });
                }
                else
                {
                    _logger.LogWarning(
                        "GBCC AUTHORITY API: Activation failed - Errors: {Errors}",
                        string.Join(", ", result.Errors));

                    return BadRequest(new
                    {
                        success = false,
                        message = "GBCC Operational Authority activation failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC AUTHORITY API: Activation error");
                throw;
            }
        }
        /// <summary>
        /// Deactivate GBCC Operational Authority - Return to OBSERVE mode
        /// </summary>
        [HttpPost("deactivate")]
        [ProducesResponseType(typeof(GBCCOperationalAuthorityResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> DeactivateOperationalAuthority(
            [FromBody] DeactivationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "GBCC AUTHORITY API: Deactivation requested by {RequestedBy} - Reason: {Reason}",
                    request.RequestedBy, request.Reason);

                var result = await _authorityService.DeactivateOperationalAuthorityAsync(
                    request.RequestedBy, request.Reason, ct);

                return Ok(new
                {
                    success = result.Success,
                    message = result.ConfirmationArtifact,
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC AUTHORITY API: Deactivation error");
                throw;
            }
        }
        /// <summary>
        /// Get current GBCC operational mode
        /// </summary>
        [HttpGet("status")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        public async Task<IActionResult> GetCurrentMode(CancellationToken ct = default)
        {
            try
            {
                var mode = await _authorityService.GetCurrentModeAsync(ct);

                return Ok(new
                {
                    success = true,
                    mode = mode.ToString(),
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC AUTHORITY API: Status check error");
                throw;
            }
        }

        #region Treasury Ops Escalation Bus (TOEB)
        /// <summary>
        /// Restart the Treasury Ops Escalation Bus with updated configuration
        /// </summary>
        [HttpPost("toeb/restart")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(TreasuryOpsEscalationBusConfig), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RestartTreasuryEscalationBus(
            [FromBody] RestartTOEBRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TOEB API: Restart requested by {RequestedBy}",
                    request.RequestedBy);

                var result = await _authorityService.RestartTreasuryEscalationBusAsync(
                    request.RequestedBy, ct);

                return Ok(new
                {
                    success = true,
                    message = $"Treasury Ops Escalation Bus restarted - BusId: {result.BusId}",
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TOEB API: Restart error");
                throw;
            }
        }
        /// <summary>
        /// Escalate a transaction via Treasury Ops Escalation Bus
        /// </summary>
        [HttpPost("toeb/escalate")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(global::Common.Fabric.GBCC.EscalationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> EscalateTransaction(
            [FromBody] EscalationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TOEB API: Escalation requested for transaction {TransactionId}",
                    request.TransactionId);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"ESC-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.EscalateTransactionAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Transaction escalated to {result.TargetTeam}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Escalation failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TOEB API: Escalation error");
                throw;
            }
        }

        #endregion

        #region Forced Posting Authority (FPA)
        /// <summary>
        /// Issue manual credit confirmation via Forced Posting Authority
        /// </summary>
        [HttpPost("fpa/manual-credit")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(ManualCreditConfirmationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> IssueManualCreditConfirmation(
            [FromBody] ManualCreditConfirmationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "FPA API: Manual credit confirmation requested for transaction {TransactionId}",
                    request.TransactionId);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"MCC-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.IssueManualCreditConfirmationAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Manual credit confirmation issued - Status: {result.Status}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Manual credit confirmation failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FPA API: Manual credit confirmation error");
                throw;
            }
        }
        /// <summary>
        /// Request ledger override via Forced Posting Authority
        /// </summary>
        [HttpPost("fpa/ledger-override")]
        [ProducesResponseType(typeof(LedgerOverrideResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RequestLedgerOverride(
            [FromBody] LedgerOverrideRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "FPA API: Ledger override requested for entry {EntryId}",
                    request.EntryId);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"LOR-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.RequestLedgerOverrideAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Ledger override requested - Status: {result.Status}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Ledger override request failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FPA API: Ledger override error");
                throw;
            }
        }

        #endregion

        #region Downstream Visibility Monitor (DVM)
        /// <summary>
        /// Trace downstream visibility for a transaction
        /// </summary>
        [HttpPost("dvm/trace")]
        [ProducesResponseType(typeof(VisibilityTraceResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> TraceDownstreamVisibility(
            [FromBody] VisibilityTraceRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "DVM API: Visibility trace requested for transaction {TransactionId}",
                    request.TransactionId);

                if (string.IsNullOrEmpty(request.TraceId))
                {
                    request.TraceId = $"VT-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.TraceDownstreamVisibilityAsync(request, ct);

                return Ok(new
                {
                    success = result.AllCheckpointsVisible,
                    message = result.AllCheckpointsVisible
                        ? "All checkpoints visible"
                        : $"Visibility break at: {result.FailurePoint}",
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "DVM API: Visibility trace error");
                throw;
            }
        }

        #endregion

        #region Correspondent Bank Trace Orchestrator (CBTO)
        /// <summary>
        /// Trace correspondent bank chain for a transaction
        /// </summary>
        [HttpPost("cbto/trace")]
        [ProducesResponseType(typeof(CorrespondentTraceResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> TraceCorrespondentBank(
            [FromBody] CorrespondentTraceRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "CBTO API: Correspondent trace requested for UETR {UETR}",
                    request.UETR);

                if (string.IsNullOrEmpty(request.TraceRequestId))
                {
                    request.TraceRequestId = $"CTR-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.TraceCorrespondentBankAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Correspondent trace completed - Status: {result.OverallStatus}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Correspondent trace failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CBTO API: Correspondent trace error");
                throw;
            }
        }

        #endregion

        #region Sentinel-Bound Authority
        /// <summary>
        /// Execute a Sentinel action
        /// </summary>
        [HttpPost("sentinel/execute")]
        [ProducesResponseType(typeof(SentinelExecutionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteSentinelAction(
            [FromBody] SentinelExecutionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "SENTINEL API: Action {ActionType} requested for transaction {TransactionId}",
                    request.ActionType, request.TargetTransactionId);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"SEX-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.ExecuteSentinelActionAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Sentinel action executed - Status: {result.Status}",
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Sentinel action failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SENTINEL API: Action execution error");
                throw;
            }
        }

        #endregion

        #region Ops Contact Resolver
        /// <summary>
        /// Resolve ops contacts for escalation
        /// </summary>
        [HttpPost("contacts/resolve")]
        [ProducesResponseType(typeof(ContactResolutionResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ResolveOpsContacts(
            [FromBody] ContactResolutionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "OCR API: Contact resolution requested for BIC {BIC}",
                    request.InstitutionBIC);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"CR-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.ResolveOpsContactsAsync(request, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        message = $"Resolved {result.ResolvedContacts.Count} contacts",
                        fromCache = result.FromCache,
                        data = result
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = "Contact resolution failed",
                        errors = result.Errors
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OCR API: Contact resolution error");
                throw;
            }
        }

        #endregion

        #region Certificate-to-Cash Verifier
        /// <summary>
        /// Verify certificate-to-cash linkage
        /// </summary>
        [HttpPost("c2c/verify")]
        [ProducesResponseType(typeof(CertificateVerificationResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> VerifyCertificateToCash(
            [FromBody] CertificateVerificationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "C2C API: Verification requested for certificate {CertificateId}",
                    request.CertificateId);

                if (string.IsNullOrEmpty(request.RequestId))
                {
                    request.RequestId = $"C2CV-API-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }

                var result = await _authorityService.VerifyCertificateToCashAsync(request, ct);

                return Ok(new
                {
                    success = result.FundsCallable,
                    message = result.FundsCallable
                        ? "Certificate verified - Funds callable"
                        : $"Verification issue: {result.FailureReason}",
                    data = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "C2C API: Verification error");
                throw;
            }
        }

        #endregion

        #region Auto-Arming
        /// <summary>
        /// Check and auto-arm GBCC based on trigger conditions
        /// </summary>
        [HttpPost("auto-arm/check")]
        [ProducesResponseType(200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> CheckAndAutoArm(
            [FromBody] AutoArmCheckRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "AUTO-ARM API: Check requested for transaction {TransactionId}",
                    request.TransactionId);

                var armed = await _authorityService.CheckAndAutoArmAsync(
                    request.TransactionId,
                    request.UETR,
                    request.CurrentState,
                    request.PostingConfirmed,
                    request.SettlementPending,
                    request.CertificateIssued,
                    request.FundsCallable,
                    request.ElapsedMinutes,
                    ct);

                return Ok(new
                {
                    success = true,
                    armed = armed,
                    message = armed
                        ? "GBCC auto-armed due to trigger conditions"
                        : "No auto-arm required",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "AUTO-ARM API: Check error");
                throw;
            }
        }

        #endregion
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GBCCOperationalAuthority-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GBCCOperationalAuthority", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GBCCOperationalAuthority",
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
                service = "GBCCOperationalAuthority",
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Metrics() => Ok(new { service = "GBCCOperationalAuthority", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region Request Models

    public class DeactivationRequest
    {
        public string RequestedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class AutoArmCheckRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public TransactionVisibilityState CurrentState { get; set; }
        public bool PostingConfirmed { get; set; }
        public bool SettlementPending { get; set; }
        public bool CertificateIssued { get; set; }
        public bool FundsCallable { get; set; }
        public int ElapsedMinutes { get; set; }
    }

    public class RestartTOEBRequest
    {
        public string RequestedBy { get; set; } = string.Empty;
    }
#endregion
}
