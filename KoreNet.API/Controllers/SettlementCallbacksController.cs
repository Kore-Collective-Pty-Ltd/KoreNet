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
using PaymentFinality.Module.Services;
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
        /// <summary>
        /// Terminal settlement claims. A callback asserting one of these
        /// states must carry evidence of the underlying settlement
        /// (bank/provider confirmation reference); non-terminal statuses such
        /// as DISPATCHED may pass through without it.
        /// </summary>
        private static readonly HashSet<string> TerminalCallbackStatuses = new(StringComparer.Ordinal)
        {
            Fabric.Data.Data.Models.TransferStatus.Completed,
            Fabric.Data.Data.Models.TransferStatus.Failed
        };
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SettlementCallbacksController> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ITreasuryTransferService _treasuryTransferService;
        private readonly IHubContext<UnifiedChatHub> _hubContext;
        private readonly IEscrowSettlementService _escrowSettlementService;
        private readonly IRtnFinalityProjectionService _rtnFinalityProjection;
        private readonly ISettlementLedgerPostingService _ledgerPostings;
        private readonly global::PaymentFinality.Module.Services.IRtnFinalityProjectionService _rtnProjection;
        private readonly global::KoreNet.Qgm.Truth.IBankTruthRoot? _bankTruth;
        private readonly global::Common.Fabric.Messaging.IMessageBus? _messageBus;
        private readonly KoreNet.API.Services.BankSideSettlementService? _bankSide;
        public SettlementCallbacksController(
            ILogger<SettlementCallbacksController> logger,
            IAuditTrail auditTrail,
            ITreasuryTransferService treasuryTransferService,
            IHubContext<UnifiedChatHub> hubContext,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IEscrowSettlementService escrowSettlementService,
            IRtnFinalityProjectionService rtnFinalityProjection,
            ISettlementLedgerPostingService ledgerPostings,
            global::KoreNet.Qgm.Truth.IBankTruthRoot? bankTruth = null,
            global::Common.Fabric.Messaging.IMessageBus? messageBus = null,
            KoreNet.API.Services.BankSideSettlementService? bankSide = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _auditTrail = auditTrail;
            _treasuryTransferService = treasuryTransferService;
            _hubContext = hubContext;
            _escrowSettlementService = escrowSettlementService;
            _rtnFinalityProjection = rtnFinalityProjection;
            _ledgerPostings = ledgerPostings;
            _rtnProjection = rtnFinalityProjection;
            _bankTruth = bankTruth;
            _messageBus = messageBus;
            _bankSide = bankSide;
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
        public async Task<IActionResult> LogicAppsCallback([FromBody] LogicAppsCallbackRequest request, CancellationToken ct = default)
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
                // Terminal claims (COMPLETED/FAILED) require evidence of the
                // underlying settlement. Accept any of the evidence reference
                // fields; ProviderReference also qualifies since it is the
                // provider-issued reference for the settlement. Non-terminal
                // statuses pass through unchanged.
                var evidenceReference = FirstNonEmpty(
                    request.EvidenceRef,
                    request.BankReference,
                    request.ConfirmationRef,
                    request.ProviderReference);
                if (TerminalCallbackStatuses.Contains(request.Status)
                    && string.IsNullOrWhiteSpace(evidenceReference))
                {
                    _logger.LogWarning(
                        "Rejected Logic Apps callback for transfer {TransferId}: terminal status {Status} without evidence reference",
                        request.TransferId, request.Status);
                    return Conflict(new
                    {
                        error = "Terminal settlement status requires an evidence reference",
                        requiredFields = new[] { "evidenceRef", "bankReference", "confirmationRef", "providerReference" }
                    });
                }
                // Bank-side settlement contract: on a COMPLETED callback with
                // verified bank-issued ack evidence, post the bank credit
                // (settlement-in-transit → beneficiary) onto the bank's own
                // ledger BEFORE the transfer status advances. An indeterminate
                // posting outcome fails the callback closed — the transfer is
                // not marked completed on an unproven bank-side position.
                // Provider-confirmed settlements without bank ack evidence take
                // the external-settlement path: no bank-core credit is claimed.
                KoreNet.API.Services.BankSidePostingReceipt? bankCredit = null;
                if (_bankSide is not null
                    && string.Equals(request.Status, Fabric.Data.Data.Models.TransferStatus.Completed, StringComparison.Ordinal))
                {
                    var transferForCredit = await _treasuryTransferService.GetTransferAsync(request.TransferId);
                    if (transferForCredit is not null)
                    {
                        var instruction = new KoreNet.API.Services.BankSideSettlementInstruction
                        {
                            PaymentId = request.KoreId ?? transferForCredit.TransferId,
                            CorrelationId = request.Uetr ?? transferForCredit.Uetr ?? request.TransferId,
                            IdempotencyKey = $"callback-{request.TransferId}",
                            Amount = transferForCredit.Amount,
                            Currency = transferForCredit.Currency,
                            Uetr = request.Uetr ?? transferForCredit.Uetr,
                            ExternalReference = request.Uetr ?? transferForCredit.Uetr,
                            CounterpartyName = transferForCredit.ToRecipientCode
                        };
                        var ack = await _bankSide.GetVerifiedAckAsync(instruction, ct);
                        if (ack is not null)
                        {
                            bankCredit = await _bankSide.PostBankCreditAsync(instruction, ack, ct);
                            await _auditTrail.LogAsync("SettlementBankCreditPosted", new
                            {
                                transferId = request.TransferId,
                                paymentId = instruction.PaymentId,
                                uetr = instruction.Uetr,
                                channel = bankCredit.Channel,
                                postingId = bankCredit.PostingId,
                                reference = bankCredit.Reference,
                                ackChannel = ack.Channel,
                                bankReference = ack.BankReference,
                                timestamp = DateTime.UtcNow
                            });
                        }
                    }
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
                    evidenceReference = evidenceReference,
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
                    evidenceReference = evidenceReference,
                    timestamp = DateTime.UtcNow
                });
                _logger.LogInformation("Settlement callback processed successfully for transfer {TransferId}", request.TransferId);
                return Ok(new
                {
                    success = true,
                    transferId = request.TransferId,
                    status = request.Status,
                    bankCreditChannel = bankCredit?.Channel,
                    bankCreditReference = bankCredit?.Reference,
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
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
        private static string? FirstNonEmpty(params string?[] values)
        {
            foreach (var value in values)
            {
                if (!string.IsNullOrWhiteSpace(value))
                {
                    return value;
                }
            }
            return null;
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this);
/* Inline RTN evidence action removed: superseded by the canonical implementation in
           SettlementCallbacksController.RtnEvidence.cs (merge/rtn-main-8621 duplication). */
    }
    public class LogicAppsCallbackRequest
    {
        public string TransferId { get; set; }
        public string KoreId { get; set; }
        public string Status { get; set; }
        public string Uetr { get; set; }
        public string Trn { get; set; }
        public string ProviderReference { get; set; }
        /// <summary>Evidence reference for the settlement claim (required for terminal statuses).</summary>
        public string? EvidenceRef { get; set; }
        /// <summary>Bank-issued reference evidencing the settlement (required for terminal statuses).</summary>
        public string? BankReference { get; set; }
        /// <summary>Confirmation reference evidencing the settlement (required for terminal statuses).</summary>
        public string? ConfirmationRef { get; set; }
        public string ErrorMessage { get; set; }
        public object SwiftResponse { get; set; }
        public string Timestamp { get; set; }
    }
/* RtnEvidenceCallbackRequest removed: canonical envelope lives in KoreNet.API.Models (RtnEvidenceModels.cs). */

}
