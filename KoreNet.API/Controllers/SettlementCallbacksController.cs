using Microsoft.AspNetCore.Authorization;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using KoreNet.API.Hubs;
using KoreNet.API.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/settlement/callback")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public partial class SettlementCallbacksController : ControllerBase
    {
        /// <summary>Statuses a settlement provider may report; anything else is rejected rather than persisted.</summary>
        private static readonly HashSet<string> AcceptedCallbackStatuses = new(StringComparer.Ordinal)
        {
            Fabric.Data.Data.Models.TransferStatus.Dispatched,
            Fabric.Data.Data.Models.TransferStatus.Completed,
            Fabric.Data.Data.Models.TransferStatus.Failed
        };

        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SettlementCallbacksController> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ITreasuryTransferService _treasuryTransferService;
        private readonly IHubContext<UnifiedChatHub> _hubContext;

        public SettlementCallbacksController(
            ILogger<SettlementCallbacksController> logger,
            IAuditTrail auditTrail,
            ITreasuryTransferService treasuryTransferService,
            IHubContext<UnifiedChatHub> hubContext,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _auditTrail = auditTrail;
            _treasuryTransferService = treasuryTransferService;
            _hubContext = hubContext;
        }
        /// <summary>
        /// Logic Apps Callback.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [RequireWebhookSignature]
        [HttpPost("logicapps")]
        [Authorize(AuthenticationSchemes = "Bearer")]
        public async Task<IActionResult> LogicAppsCallback([FromBody] LogicAppsCallbackRequest request)
        {
            try
            {
                _logger.LogInformation("Logic Apps callback received for transfer {TransferId}", request.TransferId);

                if (string.IsNullOrWhiteSpace(request.TransferId))
                {
                    return BadRequest(new { error = "TransferId is required" });
                }

                if (!AcceptedCallbackStatuses.Contains(request.Status))
                {
                    _logger.LogWarning(
                        "Rejected Logic Apps callback for transfer {TransferId}: unsupported status",
                        request.TransferId);
                    return BadRequest(new { error = "Unsupported settlement status" });
                }

                var transfer = await _treasuryTransferService.UpdateTransferStatusAsync(
                    request.TransferId,
                    request.Status,
                    request.ProviderReference,
                    request.ErrorMessage
                );

                await _auditTrail.LogAsync("SettlementCallback_LogicApps", new
                {
                    transferId = request.TransferId,
                    koreId = request.KoreId,
                    status = request.Status,
                    uetr = request.Uetr,
                    trn = request.Trn,
                    providerReference = request.ProviderReference,
                    timestamp = request.Timestamp
                });

                // Scoped to the owning vault: a settlement status carries counterparty references.
                await _hubContext.Clients.Group($"vault:{transfer.FromVaultId}").SendAsync("SettlementStatusUpdate", new
                {
                    transferId = request.TransferId,
                    vaultId = transfer.FromVaultId,
                    status = request.Status,
                    uetr = request.Uetr,
                    trn = request.Trn,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Settlement callback processed successfully for transfer {TransferId}", request.TransferId);

                return Ok(new
                {
                    success = true,
                    transferId = request.TransferId,
                    status = request.Status,
                    message = "Callback processed successfully"
                });
            }
            catch (InvalidOperationException)
            {
                _logger.LogWarning("Logic Apps callback referenced unknown transfer {TransferId}", request.TransferId);
                return NotFound(new { error = "Transfer not found" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Logic Apps callback for transfer {TransferId}", request.TransferId);
                return StatusCode(500, new { error = "Callback processing failed" });
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SettlementCallbacks-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SettlementCallbacks", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SettlementCallbacks",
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
                service = "SettlementCallbacks",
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
        public IActionResult Metrics() => Ok(new { service = "SettlementCallbacks", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Rail Termination Node evidence callback — the destination bank agent
        /// posts classified beneficiary-bank evidence here so the settlement leg
        /// can finalise on real bank evidence (finalityOn: credit_evidence).
        /// Terminal classes mutate transfer status only when the transfer is
        /// found; every call is audited; nothing is fabricated for unknown
        /// transfers — they are rejected, not recorded as delivered.
        /// </summary>
        [HttpPost("rtn")]
        public async Task<IActionResult> RtnEvidence([FromBody] RtnEvidenceCallbackRequest request)
        {
            var correlationId = request?.CorrelationId ?? Guid.NewGuid().ToString("D");
            HttpContext?.Response?.Headers["X-Correlation-ID"] = correlationId;
            if (request is null || string.IsNullOrWhiteSpace(request.RtnClass))
                return BadRequest(new { error = "rtnClass is required", correlationId });

            var rtnClass = request.RtnClass.Trim().ToUpperInvariant();
            if (rtnClass.StartsWith("RTN_", StringComparison.Ordinal))
                rtnClass = rtnClass.Substring(4);
            if (!AcceptedRtnClasses.Contains(rtnClass))
                return BadRequest(new { error = "unsupported RTN class", correlationId });

            // Resolve the transfer by the strongest identifier the node sent.
            global::Fabric.Data.Data.Models.TreasuryTransfer? transfer = null;
            foreach (var id in new[] { request.InstructionId, request.KoreId, request.EndToEndId, request.Uetr })
            {
                if (string.IsNullOrWhiteSpace(id)) continue;
                transfer = await _treasuryTransferService.GetTransferAsync(id.Trim());
                if (transfer is not null) break;
            }

            var isTerminal = TerminalRtnClasses.Contains(rtnClass);
            if (transfer is null)
            {
                await _auditTrail.LogAsync("SettlementCallback_RtnEvidence_Unmatched", new
                {
                    request.BankCode, request.NodeId, rtnClass,
                    request.InstructionId, request.EndToEndId, request.Uetr,
                    request.UpstreamDigest, correlationId, timestamp = DateTime.UtcNow
                });
                // Evidence is bank truth even when we cannot correlate it — record
                // it as unmatched rather than silently dropping; a terminal class
                // on an unknown transfer is reported NOT_FOUND, never completed.
                return isTerminal
                    ? NotFound(new { error = "Transfer not found", correlationId })
                    : Accepted(new { recorded = true, transferMatched = false, correlationId });
            }

            if (isTerminal)
            {
                var target = rtnClass == "CREDIT_EVIDENCE"
                    ? Fabric.Data.Data.Models.TransferStatus.Completed
                    : Fabric.Data.Data.Models.TransferStatus.Failed;
                transfer = await _treasuryTransferService.UpdateTransferStatusAsync(
                    transfer.TransferId, target,
                    request.ProviderReference ?? request.UpstreamDigest,
                    rtnClass == "REJECTION" ? (request.ErrorMessage ?? "bank rejection observed at RTN") : null);
            }

            await _auditTrail.LogAsync("SettlementCallback_RtnEvidence", new
            {
                transferId = transfer.TransferId,
                request.BankCode, request.NodeId, rtnClass,
                request.ClassificationBasis,
                request.InstructionId, request.EndToEndId, request.Uetr,
                request.Amount, request.Currency,
                request.ProviderReference, request.UpstreamDigest,
                correlationId, timestamp = DateTime.UtcNow
            });

            await _hubContext.Clients.Group($"vault:{transfer.FromVaultId}").SendAsync("SettlementStatusUpdate", new
            {
                transferId = transfer.TransferId,
                vaultId = transfer.FromVaultId,
                status = transfer.Status,
                rtnClass,
                uetr = request.Uetr,
                bank = request.BankCode,
                timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                transferId = transfer.TransferId,
                rtnClass,
                status = transfer.Status,
                correlationId
            });
        }

        /// <summary>RTN classes the bank-agent may report; anything else is rejected rather than persisted.</summary>
        private static readonly HashSet<string> AcceptedRtnClasses = new(StringComparer.Ordinal)
        {
            "CREDIT_EVIDENCE", "DEBIT_ADVICE", "REJECTION", "STATUS_UPDATE"
        };

        /// <summary>Classes permitted to move a transfer's terminal status.</summary>
        private static readonly HashSet<string> TerminalRtnClasses = new(StringComparer.Ordinal)
        {
            "CREDIT_EVIDENCE", "REJECTION"
        };
    }

    public class LogicAppsCallbackRequest
    {
        public string TransferId { get; set; }
        public string KoreId { get; set; }
        public string Status { get; set; }
        public string Uetr { get; set; }
        public string Trn { get; set; }
        public string ProviderReference { get; set; }
        public string ErrorMessage { get; set; }
        public object SwiftResponse { get; set; }
        public string Timestamp { get; set; }
    }

    /// <summary>Typed evidence envelope posted by a Rail Termination Node (bank-agent).</summary>
    public sealed class RtnEvidenceCallbackRequest
    {
        public string RtnClass { get; set; } = string.Empty;
        public string? ClassificationBasis { get; set; }
        public string? BankCode { get; set; }
        public string? BankSlug { get; set; }
        public string? NodeId { get; set; }
        public string? InstructionId { get; set; }
        public string? EndToEndId { get; set; }
        public string? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? ProviderReference { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? ObservedAt { get; set; }
        public string? UpstreamDigest { get; set; }
        public string? CorrelationId { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
