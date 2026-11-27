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
        public SettlementCallbacksController(
            ILogger<SettlementCallbacksController> logger,
            IAuditTrail auditTrail,
            ITreasuryTransferService treasuryTransferService,
            IHubContext<UnifiedChatHub> hubContext,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IEscrowSettlementService escrowSettlementService,
            IRtnFinalityProjectionService rtnFinalityProjection,
            ISettlementLedgerPostingService ledgerPostings)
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
        /// <summary>
        /// Rail Termination Node evidence callback — the destination bank agent
        /// posts classified beneficiary-bank evidence here so the settlement leg
        /// can finalise on real bank evidence (finalityOn: credit_evidence).
        /// Terminal classes mutate transfer status only when the transfer is
        /// found; every call is audited; nothing is fabricated for unknown
        /// transfers — they are rejected, not recorded as delivered.
        /// POSTING_ACCEPTED is early authority evidence (ACK_POSTING_ACCEPTED):
        /// it permits escrow release but does not assert beneficiary credit.
        /// CREDIT_EVIDENCE is final evidence (ACK_BENEFICIARY_CREDITED).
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
                    request.BankCode, request.BankId, request.NodeId, rtnClass,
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
            // Two-ACK contract — anchored independently so authorization to
            // release can never be conflated with proof of beneficiary credit:
            //   POSTING_ACCEPTED / EARLY_ACK (non-terminal) = ACK_POSTING_ACCEPTED:
            //     the bank agent node accepted the posting instruction (pacs.002
            //     ACCP/ACSC/ACSP/ACWC/ACWP). Permits escrow release. Says nothing
            //     about beneficiary credit.
            //   CREDIT_EVIDENCE (terminal) = ACK_BENEFICIARY_CREDITED: final bank
            //     evidence (MT910/camt.054/core-ledger). Closes the escrow
            //     settlement via ConfirmBeneficiaryCreditAsync.
            var earlyAckRelease = (KoreNet.API.Models.EarlyAckReleaseResult?)null;
            var finalityProjection = (RtnFinalityProjectionResult?)null;
            string? ledgerPostingError = null;
            if (rtnClass == "POSTING_ACCEPTED" || rtnClass == "EARLY_ACK")
            {
                var bankId = request.BankId ?? request.BankCode;
                await _treasuryTransferService.RecordPostingAcceptanceAsync(
                    transfer.TransferId, request.KoreId, request.Uetr,
                    request.NodeId, request.ProviderReference, request.UpstreamDigest,
                    bankId: bankId);
                // ledger_finality.transactions INITIATED -> ACKNOWLEDGED. Fail-soft:
                // the anchor above is bank truth; a projection failure must never
                // bounce the evidence.
                try
                {
                    await _ledgerPostings.RecordPostingAcceptanceAsync(
                        transfer, request.KoreId, request.Uetr,
                        request.NodeId, bankId);
                }
                catch (Exception lpEx)
                {
                    ledgerPostingError = lpEx.Message;
                    _logger.LogError(lpEx,
                        "Ledger finality ACKNOWLEDGED transition failed for transfer {TransferId}; anchor already recorded",
                        transfer.TransferId);
                }
                // Project the anchored ACK into payment_finalities. Fail-soft:
                // the ACK is bank truth and is already anchored — a projection
                // failure must never bounce the callback or drop the anchor.
                try
                {
                    finalityProjection = await _rtnFinalityProjection.ProjectPostingAcceptanceAsync(
                        BuildProjectionInput(request, transfer, rtnClass));
                }
                catch (Exception projEx)
                {
                    _logger.LogError(projEx,
                        "RTN finality projection failed for transfer {TransferId} uetr {Uetr}; anchor already recorded",
                        transfer.TransferId, request.Uetr);
                }
                // Auto-release: the acceptance anchor this call just recorded is
                // the gate ExecuteMultisigReleaseAsync consumes (ACK_POSTING_ACCEPTED
                // + dual sign-off + releasable status + on-chain lock). A refusal
                // never fails the callback — the ACK is recorded regardless and
                // the refusal is surfaced in the response.
                if (!string.IsNullOrWhiteSpace(request.Uetr))
                {
                    earlyAckRelease = await _escrowSettlementService.ReleaseOnEarlyAckAsync(
                        request.Uetr,
                        new KoreNet.API.Models.PostingAcceptanceAck
                        {
                            Uetr = request.Uetr,
                            InstructionId = request.InstructionId ?? string.Empty,
                            NodeId = request.NodeId ?? string.Empty,
                            BankCode = bankId ?? string.Empty,
                            AcceptanceReference = request.ProviderReference ?? string.Empty,
                            UpstreamDigest = request.UpstreamDigest ?? string.Empty,
                            AcceptedAt = DateTime.UtcNow
                        });
                }
            }
            else if (isTerminal)
            {
                var target = rtnClass == "CREDIT_EVIDENCE"
                    ? Fabric.Data.Data.Models.TransferStatus.Completed
                    : Fabric.Data.Data.Models.TransferStatus.Failed;
                transfer = await _treasuryTransferService.UpdateTransferStatusAsync(
                    transfer.TransferId, target,
                    request.ProviderReference ?? request.UpstreamDigest,
                    rtnClass == "REJECTION" ? (request.ErrorMessage ?? "bank rejection observed at RTN") : null);
                if (rtnClass == "CREDIT_EVIDENCE")
                {
                    await _treasuryTransferService.RecordBeneficiaryCreditAsync(
                        transfer.TransferId, request.KoreId, request.Uetr,
                        request.ProviderReference, request.UpstreamDigest);
                    if (!string.IsNullOrWhiteSpace(request.Uetr))
                    {
                        await _escrowSettlementService.ConfirmBeneficiaryCreditAsync(
                            request.Uetr, request.ProviderReference, request.UpstreamDigest);
                    }
                    try
                    {
                        finalityProjection = await _rtnFinalityProjection.ProjectBeneficiaryCreditAsync(
                            BuildProjectionInput(request, transfer, rtnClass));
                    }
                    catch (Exception projEx)
                    {
                        _logger.LogError(projEx,
                            "RTN finality projection failed for transfer {TransferId} uetr {Uetr}; anchor already recorded",
                            transfer.TransferId, request.Uetr);
                    }
                    // DEFECT-20261027 fix — settlement legs on bank CREDIT_EVIDENCE:
                    // close the in-transit nostro position and mark the nostro leg
                    // SETTLED. Fail-soft (the anchor is bank truth) but the failure
                    // is surfaced in the response so ops sees the posting gap.
                    try
                    {
                        await _ledgerPostings.PostSettlementLegsAsync(
                            transfer, request.KoreId, request.Uetr,
                            request.ProviderReference, request.UpstreamDigest);
                    }
                    catch (Exception lpEx)
                    {
                        ledgerPostingError = lpEx.Message;
                        _logger.LogCritical(lpEx,
                            "Settlement legs failed for transfer {TransferId} uetr {Uetr} after CREDIT_EVIDENCE; anchor recorded, posting requires remediation",
                            transfer.TransferId, request.Uetr);
                    }
                }
                else if (rtnClass == "REJECTION")
                {
                    // DEFECT-20261027 fix — reversal on bank rejection: restore the
                    // vault and close the nostro leg REVERSED. Fail-soft as above.
                    try
                    {
                        await _ledgerPostings.PostReversalLegsAsync(
                            transfer, request.ErrorMessage ?? "bank rejection observed at RTN",
                            rejected: true);
                    }
                    catch (Exception lpEx)
                    {
                        ledgerPostingError = lpEx.Message;
                        _logger.LogCritical(lpEx,
                            "Reversal legs failed for transfer {TransferId} after REJECTION; funding requires manual reconciliation",
                            transfer.TransferId);
                    }
                }
            }
            await _auditTrail.LogAsync("SettlementCallback_RtnEvidence", new
            {
                transferId = transfer.TransferId,
                request.BankCode, request.BankId, request.NodeId, rtnClass,
                request.ClassificationBasis,
                request.InstructionId, request.EndToEndId, request.Uetr,
                request.Amount, request.Currency,
                request.ProviderReference, request.UpstreamDigest,
                ledgerPostingError,
                finality = finalityProjection is null ? (object?)null : new
                {
                    finalityProjection.KoreId,
                    finalityProjection.FinalState,
                    finalityProjection.Transitions,
                    finalityProjection.BlockReason
                },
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
                correlationId,
                ledgerPostingError,
                escrowRelease = earlyAckRelease is null ? (object?)null : new
                {
                    released = earlyAckRelease.Released,
                    escrowId = earlyAckRelease.EscrowId,
                    reason = earlyAckRelease.Reason
                },
                finality = finalityProjection is null ? (object?)null : new
                {
                    finalityProjection.EntityFound,
                    finalityProjection.Projected,
                    finalityProjection.FinalState,
                    finalityProjection.Transitions,
                    finalityProjection.BlockReason
                }
            });
        }
        /// <summary>
        /// Maps the anchored RTN evidence onto the finality-projection input.
        /// Every value was observed at the bank node — nothing is minted here.
        /// </summary>
        private static RtnFinalityProjectionInput BuildProjectionInput(
            RtnEvidenceCallbackRequest request,
            global::Fabric.Data.Data.Models.TreasuryTransfer transfer,
            string rtnClass) => new()
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                InstructionId = request.InstructionId,
                EndToEndId = request.EndToEndId,
                TransferId = transfer.TransferId,
                ProviderReference = request.ProviderReference,
                UpstreamDigest = request.UpstreamDigest,
                BankCode = request.BankCode ?? request.BankId,
                NodeId = request.NodeId,
                Amount = request.Amount,
                Currency = request.Currency,
                RtnClass = rtnClass,
                CorrelationId = request.CorrelationId,
                ObservedAt = DateTime.TryParse(request.ObservedAt, out var observed)
                    ? observed
                    : DateTime.UtcNow
            };
        /// <summary>RTN classes the bank-agent may report; anything else is rejected rather than persisted.</summary>
        private static readonly HashSet<string> AcceptedRtnClasses = new(StringComparer.Ordinal)
        {
            "POSTING_ACCEPTED", "EARLY_ACK", "CREDIT_EVIDENCE", "DEBIT_ADVICE", "REJECTION", "STATUS_UPDATE"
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
    /// <summary>Typed evidence envelope posted by a Rail Termination Node (bank-agent).</summary>
    public sealed class RtnEvidenceCallbackRequest
    {
        public string RtnClass { get; set; } = string.Empty;
        public string? ClassificationBasis { get; set; }
        public string? BankId { get; set; }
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
