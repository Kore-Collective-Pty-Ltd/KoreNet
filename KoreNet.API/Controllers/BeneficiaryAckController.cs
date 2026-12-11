using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.KoreChain.BeneficiaryAck;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
namespace KoreNet.API.Controllers
{
    /// <summary>
    /// API controller for beneficiary acknowledgment operations.
    /// Provides endpoints for normal ACK flows, forced ACK flows, and audit operations.
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Route("api/ack")]
    public partial class BeneficiaryAckController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<BeneficiaryAckController> _logger;
        private readonly IBeneficiaryAckService _ackService;
        private readonly IAckPolicyEngine _policyEngine;
        private readonly IAckAuditService _auditService;
        public BeneficiaryAckController(
            ILogger<BeneficiaryAckController> logger,
            IBeneficiaryAckService ackService,
            IAckPolicyEngine policyEngine,
            IAckAuditService auditService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _ackService = ackService;
            _policyEngine = policyEngine;
            _auditService = auditService;
        }
        /// <summary>
        /// Creates a new transaction ACK record on KoreChain.
        /// Called by orchestrator when a new payment/transaction is created.
        /// </summary>
        [HttpPost("tx")]
        public async Task<ActionResult<BeneficiaryAckResult>> CreateTx(
            [FromBody] CreateTxAckRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating TX ACK record for KoreId {KoreId}", request.KoreId);
            var result = await _ackService.CreateTxAsync(request, ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            return Ok(result);
        }
        /// <summary>
        /// Sets beneficiary ACK for a transaction (normal flow).
        /// Called when beneficiary responds with signed ACK payload via webhook or on-chain signature.
        /// </summary>
        [HttpPost("tx/{txId}/ack")]
        public async Task<ActionResult<BeneficiaryAckResult>> SetBeneficiaryAck(
            string txId,
            [FromBody] SetBeneficiaryAckRequest request,
            CancellationToken ct = default)
        {
            request.TxId = txId;
            _logger.LogInformation("Setting beneficiary ACK for TxId {TxId}", txId);
            var result = await _ackService.SetBeneficiaryAckAsync(request, ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            return Ok(result);
        }
        /// <summary>
        /// Gets the ACK status for a transaction.
        /// </summary>
        [HttpGet("tx/{txId}/status")]
        public async Task<ActionResult<AckStatusResult>> GetAckStatus(
            string txId,
            CancellationToken ct = default)
        {
            var result = await _ackService.GetAckStatusAsync(txId, ct);
            return Ok(result);
        }
        /// <summary>
        /// Gets the ACK status by KoreID.
        /// </summary>
        [HttpGet("kore-id/{koreId}/status")]
        public async Task<ActionResult<AckStatusResult>> GetAckStatusByKoreId(
            string koreId,
            CancellationToken ct = default)
        {
            var result = await _ackService.GetAckStatusByKoreIdAsync(koreId, ct);
            return Ok(result);
        }
        /// <summary>
        /// Gets the ACK status by UETR.
        /// </summary>
        [HttpGet("uetr/{uetr}/status")]
        public async Task<ActionResult<AckStatusResult>> GetAckStatusByUetr(
            string uetr,
            CancellationToken ct = default)
        {
            var result = await _ackService.GetAckStatusByUetrAsync(uetr, ct);
            return Ok(result);
        }
        /// <summary>
        /// Reveals an existing ACK (makes it visible) without changing the ACK itself.
        /// Requires operator authorization.
        /// </summary>
        [HttpPost("tx/{txId}/reveal")]
        public async Task<ActionResult<BeneficiaryAckResult>> RevealAck(
            string txId,
            [FromQuery] string operatorId,
            CancellationToken ct = default)
        {
            if (string.IsNullOrEmpty(operatorId))
            {
                return BadRequest(new { error = "operatorId is required" });
            }
            _logger.LogInformation("Revealing ACK for TxId {TxId} by Operator {Operator}", txId, operatorId);
            var result = await _ackService.RevealAckAsync(txId, operatorId, ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            return Ok(result);
        }
        // Force ACK Endpoints
        /// <summary>
        /// Starts a force ACK request and initiates approval workflow.
        /// </summary>
        [HttpPost("force-requests")]
        public async Task<ActionResult<ForceAckPolicyRequest>> StartForceAckRequest(
            [FromBody] StartForceAckRequestDto request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Starting force ACK request for TxId {TxId} by Operator {Operator}",
                request.TxId, request.Operator);
            var result = await _policyEngine.StartForceAckRequestAsync(
                request.TxId,
                request.KoreId,
                request.Operator,
                request.Reason,
                request.EvidenceUri,
                request.EvidenceHash,
                ct);
            return Accepted(result);
        }
        /// <summary>
        /// Records an approval for a force ACK request.
        /// </summary>
        [HttpPost("force-requests/{requestId}/approvals")]
        public async Task<ActionResult<ApprovalResult>> ApproveForceAck(
            string requestId,
            [FromBody] ApproveForceAckDto request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Recording approval for RequestId {RequestId} by Approver {Approver}",
                requestId, request.ApproverId);
            var result = await _policyEngine.ApproveForceAckAsync(
                requestId,
                request.ApproverId,
                request.Signature,
                ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            return Ok(result);
        }
        /// <summary>
        /// Gets the status of a force ACK request.
        /// </summary>
        [HttpGet("force-requests/{requestId}")]
        public async Task<ActionResult<ForceAckPolicyRequest>> GetForceAckRequest(
            string requestId,
            CancellationToken ct = default)
        {
            var result = await _policyEngine.GetForceAckRequestAsync(requestId, ct);
            if (result == null)
            {
                return NotFound(new { error = $"Request {requestId} not found" });
            }
            return Ok(result);
        }
        /// <summary>
        /// Gets all pending force ACK requests for an approver.
        /// </summary>
        [HttpGet("force-requests/pending")]
        public async Task<ActionResult<List<ForceAckPolicyRequest>>> GetPendingRequests(
            [FromQuery] string approverId,
            CancellationToken ct = default)
        {
            if (string.IsNullOrEmpty(approverId))
            {
                return BadRequest(new { error = "approverId is required" });
            }
            var result = await _policyEngine.GetPendingRequestsForApproverAsync(approverId, ct);
            return Ok(result);
        }
        /// <summary>
        /// Executes a force ACK after approvals are collected.
        /// </summary>
        [HttpPost("force-requests/{requestId}/execute")]
        public async Task<ActionResult<ForceAckResult>> ExecuteForceAck(
            string requestId,
            [FromBody] ExecuteForceAckDto request,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Executing force ACK for RequestId {RequestId}", requestId);
            var policyRequest = await _policyEngine.GetForceAckRequestAsync(requestId, ct);
            if (policyRequest == null)
            {
                return NotFound(new { error = $"Request {requestId} not found" });
            }
            var forceRequest = new ForceAckRequest
            {
                TxId = policyRequest.TxId,
                EvidenceHash = policyRequest.EvidenceHash,
                Operator = policyRequest.Operator,
                Reason = policyRequest.Reason,
                Approvals = policyRequest.Approvals,
                Evidence = request.Evidence ?? new AckEvidence()
            };
            var result = await _ackService.ForceBeneficiaryAckAsync(forceRequest, ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            await _policyEngine.MarkRequestExecutedAsync(requestId, result.TransactionHash, ct);
            return Ok(result);
        }
        /// <summary>
        /// Rejects a force ACK request.
        /// </summary>
        [HttpPost("force-requests/{requestId}/reject")]
        public async Task<ActionResult> RejectForceAck(
            string requestId,
            [FromBody] RejectForceAckDto request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Rejecting force ACK RequestId {RequestId} by {RejectedBy}",
                requestId, request.RejectedBy);
            var success = await _policyEngine.RejectForceAckRequestAsync(
                requestId,
                request.RejectedBy,
                request.Reason,
                ct);
            if (!success)
            {
                return BadRequest(new { error = "Failed to reject request" });
            }
            return Ok(new { message = "Request rejected", requestId });
        }
        // Audit Endpoints
        /// <summary>
        /// Gets audit document by audit ID.
        /// </summary>
        [HttpGet("audit/{auditId}")]
        public async Task<ActionResult<AckAuditDocument>> GetAuditDocument(
            string auditId,
            CancellationToken ct = default)
        {
            var result = await _auditService.GetAuditDocumentAsync(auditId, ct);
            if (result == null)
            {
                return NotFound(new { error = $"Audit document {auditId} not found" });
            }
            return Ok(result);
        }
        /// <summary>
        /// Gets audit document by transaction ID.
        /// </summary>
        [HttpGet("audit/tx/{txId}")]
        public async Task<ActionResult<AckAuditDocument>> GetAuditDocumentByTxId(
            string txId,
            CancellationToken ct = default)
        {
            var result = await _auditService.GetAuditDocumentByTxIdAsync(txId, ct);
            if (result == null)
            {
                return NotFound(new { error = $"Audit document for TxId {txId} not found" });
            }
            return Ok(result);
        }
        /// <summary>
        /// Verifies that stored evidence matches the on-chain evidence hash.
        /// </summary>
        [HttpPost("audit/{auditId}/verify")]
        public async Task<ActionResult<AckEvidenceVerificationResult>> VerifyEvidence(
            string auditId,
            [FromBody] VerifyEvidenceDto request,
            CancellationToken ct = default)
        {
            var result = await _auditService.VerifyEvidenceAsync(auditId, request.OnChainEvidenceHash, ct);
            return Ok(result);
        }
        /// <summary>
        /// Searches audit documents by criteria.
        /// </summary>
        [HttpPost("audit/search")]
        public async Task<ActionResult<List<AckAuditDocument>>> SearchAuditDocuments(
            [FromBody] AckAuditSearchCriteria criteria,
            CancellationToken ct = default)
        {
            var result = await _auditService.SearchAuditDocumentsAsync(criteria, ct);
            return Ok(result);
        }
        /// <summary>
        /// Exports an audit bundle (zip) including chain tx, evidence, and approvals.
        /// </summary>
        [HttpGet("audit/tx/{txId}/export")]
        public async Task<ActionResult<AckAuditExportResult>> ExportAuditBundle(
            string txId,
            CancellationToken ct = default)
        {
            var result = await _auditService.ExportAuditBundleAsync(txId, ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            return Ok(result);
        }
        // Webhook endpoint for beneficiary gateway
        /// <summary>
        /// Webhook endpoint for receiving ACK from beneficiary systems.
        /// </summary>
        // Webhook signature contract: shared-secret timestamped HMAC
        // (X-Webhook-Signature / X-Webhook-Timestamp over the raw body), enforced
        // whenever BENEFICIARY_ACK_WEBHOOK_SECRET / BeneficiaryAck:WebhookSecret /
        // Key Vault BENEFICIARY-ACK-WEBHOOK-SECRET is provisioned. The payload's
        // Signature field is stored as evidence — it does not authenticate the
        // HTTP caller.
        [HttpPost("webhook/beneficiary-ack")]
        [EnableRequestBodyBuffering]
        public async Task<ActionResult<BeneficiaryAckResult>> BeneficiaryAckWebhook(
            [FromBody] BeneficiaryAckWebhookPayload payload,
            CancellationToken ct = default)
        {
            var configuration = HttpContext.RequestServices.GetService<Microsoft.Extensions.Configuration.IConfiguration>();
            var webhookSecret = configuration is null ? null
                : await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                    "BENEFICIARY_ACK_WEBHOOK_SECRET", "BeneficiaryAck:WebhookSecret",
                    "BENEFICIARY-ACK-WEBHOOK-SECRET", configuration, _logger, ct);
            var (sigOutcome, _) = await KoreNet.API.Helpers.WebhookSignatureVerifier.VerifyAsync(
                Request, webhookSecret, ct: ct);
            switch (sigOutcome)
            {
                case KoreNet.API.Helpers.WebhookSignatureVerifier.VerifyOutcome.Valid:
                    break;
                case KoreNet.API.Helpers.WebhookSignatureVerifier.VerifyOutcome.SecretNotConfigured:
                    // TODO(owner): unsigned beneficiary-ack webhook — provision
                    // BENEFICIARY_ACK_WEBHOOK_SECRET to fail closed.
                    _logger.LogWarning(
                        "Beneficiary ACK webhook accepted WITHOUT signature verification: no BeneficiaryAck:WebhookSecret configured");
                    break;
                default:
                    _logger.LogWarning(
                        "Beneficiary ACK webhook rejected: signature verification failed ({Outcome})", sigOutcome);
                    return Unauthorized(new { error = "invalid_signature", detail = sigOutcome.ToString() });
            }

            _logger.LogInformation(
                "Received beneficiary ACK webhook for TxId {TxId} from Origin {Origin}",
                payload.TxId, payload.Origin);
            var request = new SetBeneficiaryAckRequest
            {
                TxId = payload.TxId,
                EvidenceHash = payload.PayloadHash,
                Signer = payload.Origin,
                Method = AckMethod.OFFCHAIN_WEBHOOK,
                Evidence = new AckEvidence
                {
                    PayloadHash = payload.PayloadHash,
                    Signature = payload.Signature,
                    Origin = payload.Origin,
                    ReceivedAt = DateTime.UtcNow,
                    EvidenceType = "WEBHOOK",
                    Metadata = payload.Metadata ?? new Dictionary<string, string>()
                }
            };
            var result = await _ackService.SetBeneficiaryAckAsync(request, ct);
            if (!result.Success)
            {
                return BadRequest(result);
            }
            return Ok(result);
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "BeneficiaryAck");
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BeneficiaryAck-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BeneficiaryAck", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BeneficiaryAck",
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
                service = "BeneficiaryAck",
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
    // DTOs for API requests
    public class StartForceAckRequestDto
    {
        public string TxId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string EvidenceUri { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
    }
    public class ApproveForceAckDto
    {
        public string ApproverId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }
    public class ExecuteForceAckDto
    {
        public AckEvidence Evidence { get; set; }
    }
    public class RejectForceAckDto
    {
        public string RejectedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }
    public class VerifyEvidenceDto
    {
        public string OnChainEvidenceHash { get; set; } = string.Empty;
    }
    public class BeneficiaryAckWebhookPayload
    {
        public string TxId { get; set; } = string.Empty;
        public string PayloadHash { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Origin { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; }
    }
}
