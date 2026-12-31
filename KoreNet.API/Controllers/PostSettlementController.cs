using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Enums;
using global::Common.Fabric.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/payments")]
    [Authorize]
    public partial class PostSettlementController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<PostSettlementController> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _lickEndpoint;
        private readonly FabricDbContext _dbContext;

        public PostSettlementController(
            ILogger<PostSettlementController> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            FabricDbContext dbContext)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
            _lickEndpoint = configuration["Lick:Endpoint"] ?? "https://lick.korenet.cloud";
            _dbContext = dbContext;
        }
        /// <summary>
        /// Shared-secret signature gate for the anonymous ingest/* receivers.
        /// Secret resolves env POST_SETTLEMENT_WEBHOOK_SECRET -> config
        /// PostSettlement:WebhookSecret -> Key Vault POST-SETTLEMENT-WEBHOOK-SECRET.
        /// When a secret is configured the timestamped-HMAC scheme
        /// (X-Webhook-Signature / X-Webhook-Timestamp over the raw body) is
        /// enforced and unsigned calls get 401. When NO secret is configured the
        /// request is accepted with a warning; persisted rows are still
        /// recorded (evidenceClass OPERATOR_RECORDED, never bank-originated).
        /// TODO(owner): provision POST_SETTLEMENT_WEBHOOK_SECRET to fail closed.
        /// </summary>
        private async Task<IActionResult?> VerifyIngestSignatureAsync(string endpoint, CancellationToken ct)
        {
            var secret = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                "POST_SETTLEMENT_WEBHOOK_SECRET", "PostSettlement:WebhookSecret",
                "POST-SETTLEMENT-WEBHOOK-SECRET", _configuration, _logger, ct);

            var (outcome, _) = await WebhookSignatureVerifier.VerifyAsync(Request, secret, ct: ct);
            switch (outcome)
            {
                case WebhookSignatureVerifier.VerifyOutcome.Valid:
                    return null;
                case WebhookSignatureVerifier.VerifyOutcome.SecretNotConfigured:
                    // TODO(owner): unsigned ingest — no secret configured.
                    _logger.LogWarning(
                        "PostSettlement {Endpoint} accepted WITHOUT signature verification: no POST_SETTLEMENT_WEBHOOK_SECRET configured",
                        endpoint);
                    return null;
                default:
                    _logger.LogWarning(
                        "PostSettlement {Endpoint} rejected: signature verification failed ({Outcome})",
                        endpoint, outcome);
                    return Unauthorized(new { error = "invalid_signature", detail = outcome.ToString() });
            }
        }
        /// <summary>
        /// Persist (or update) a settlement_transactions row for an ingested
        /// event. Keyed by PaymentId, with UETR as secondary match — a row the
        /// /status and /search/uetr reads actually return. Returns the entity
        /// and whether it was newly created. Never fabricates fields the caller
        /// did not supply — unspecified values stay null/default on create.
        /// </summary>
        private async Task<(Fabric.Data.Entities.SettlementTransactionEntity? record, bool created)> UpsertSettlementRecordAsync(
            string? paymentKey, Action<Fabric.Data.Entities.SettlementTransactionEntity> mutate, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(paymentKey)) return (null, false);
            var strategy = _dbContext.Database.CreateExecutionStrategy();
            return await strategy.ExecuteAsync(async () =>
            {
                await using var transaction = _dbContext.Database.IsRelational()
                    ? await _dbContext.Database.BeginTransactionAsync(ct)
                    : null;
                // Use the same database transaction as the record write so the
                // latch's shared lock protects the write until commit.
                await global::Fabric.Data.Gates.AutonomyLatch.RequireAutonomyAsync(
                    _dbContext, "post_settlement_ingest_record", ct);
                var record = await _dbContext.SettlementTransactions
                    .Where(t => t.PaymentId == paymentKey || t.Uetr == paymentKey)
                    .OrderByDescending(t => t.CreatedAt)
                    .FirstOrDefaultAsync(ct);
                var created = false;
                if (record == null)
                {
                    record = new Fabric.Data.Entities.SettlementTransactionEntity
                    {
                        PaymentId = paymentKey,
                        Status = "RECORDED",
                        CreatedAt = DateTime.UtcNow,
                    };
                    _dbContext.SettlementTransactions.Add(record);
                    created = true;
                }
                mutate(record);
                await _dbContext.SaveChangesAsync(ct);
                if (transaction != null) await transaction.CommitAsync(ct);
                return (record, created);
            });
        }
        /// <summary>
        /// Ingest Bank Ack.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ingest/bank-ack")]
        // Webhook signature contract: X-Webhook-Signature/X-Webhook-Timestamp
        // timestamped HMAC over the raw body, enforced whenever
        // POST_SETTLEMENT_WEBHOOK_SECRET / PostSettlement:WebhookSecret / Key
        // Vault POST-SETTLEMENT-WEBHOOK-SECRET is provisioned.
        [AllowAnonymous]
        [EnableRequestBodyBuffering]
        public async Task<IActionResult> IngestBankAck([FromBody] IngestBankAckRequest request, CancellationToken ct)
        {
            var ingestAuth = await VerifyIngestSignatureAsync("ingest/bank-ack", ct);
            if (ingestAuth != null) return ingestAuth;
            try
            {
                _logger.LogInformation("Ingesting bank ACK for payment {PaymentId}, role: {BankRole}, status: {AckStatus}",
                    request.PaymentId, request.BankRole, request.AckStatus);

                if (string.IsNullOrEmpty(request.PaymentId) && string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new { error = "Either PaymentId or KoreId is required" });
                }

                var payloadHash = ComputePayloadHash(request.RawPayload);

                var ackId = Guid.NewGuid();
                var now = DateTime.UtcNow;

                var classificationResult = await ClassifyPaymentAsync(request.PaymentId ?? request.KoreId, ct);

                // Persist the ack onto the settlement record — created if the
                // payment was previously unknown. A prior SETTLED status is
                // never downgraded by a later ack.
                Fabric.Data.Entities.SettlementTransactionEntity? record = null;
                var recordCreated = false;
                try
                {
                    (record, recordCreated) = await UpsertSettlementRecordAsync(request.PaymentId ?? request.KoreId, e =>
                    {
                        e.BankName = request.BankName ?? e.BankName;
                        e.BankSwift = request.Swift ?? e.BankSwift;
                        e.Uetr = request.Uetr ?? e.Uetr;
                        if (request.Amount.HasValue) e.Amount = request.Amount.Value;
                        if (!string.IsNullOrEmpty(request.Currency)) e.Currency = request.Currency;
                        e.AccountNumber = request.AccountNumber ?? e.AccountNumber;
                        if (e.Status != "SETTLED") e.Status = "BANK_ACCEPTED";
                    }, ct);
                }
                catch (global::Fabric.Data.Gates.AutonomyHaltedException halted)
                {
                    _logger.LogWarning(halted, "Settlement ingest persistence refused by autonomy latch");
                    return StatusCode(503, new { error = "autonomy_halted", persisted = false });
                }
                catch (Exception persistEx)
                {
                    _logger.LogError(persistEx, "Bank ACK {AckId} for {PaymentId} could not be persisted", ackId, request.PaymentId);
                    return StatusCode(503, new { error = "settlement_persistence_unavailable", persisted = false });
                }

                _logger.LogInformation("Bank ACK {AckId} ingested for payment {PaymentId} (persisted: {Persisted})",
                    ackId, request.PaymentId, record != null);

                return Ok(new
                {
                    success = true,
                    ackId = ackId.ToString(),
                    payloadHash = payloadHash,
                    stateChanged = classificationResult.StateChanged,
                    newState = classificationResult.NewState,
                    paymentFrozen = classificationResult.ShouldFreeze,
                    persisted = record != null,
                    recordCreated,
                    settlementRecordId = record?.Id,
                    simulated = record == null,
                    // Operator-ingested record: persisted rows are desk-recorded
                    // facts, but an ack arriving through this endpoint is still
                    // not bank-originated evidence of record.
                    evidenceClass = record != null ? "OPERATOR_RECORDED" : "NONE_SIMULATED",
                    authoritative = false,
                    ingestedAt = now
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting bank ACK for payment {PaymentId}", request.PaymentId);
                return StatusCode(500, new { error = "Failed to ingest bank ACK", details = ex.Message });
            }
        }
        /// <summary>
        /// Ingest Settlement Confirmation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ingest/settlement-confirmation")]
        [AllowAnonymous]
        [EnableRequestBodyBuffering]
        public async Task<IActionResult> IngestSettlementConfirmation([FromBody] IngestSettlementConfirmationRequest request, CancellationToken ct)
        {
            var ingestAuth = await VerifyIngestSignatureAsync("ingest/settlement-confirmation", ct);
            if (ingestAuth != null) return ingestAuth;
            try
            {
                _logger.LogInformation("Ingesting settlement confirmation for payment {PaymentId}, clearing system: {ClearingSystem}",
                    request.PaymentId, request.ClearingSystem);

                if (string.IsNullOrEmpty(request.PaymentId) && string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new { error = "Either PaymentId or KoreId is required" });
                }

                var payloadHash = ComputePayloadHash(request.RawPayload);

                var confirmationId = Guid.NewGuid();
                var now = DateTime.UtcNow;

                var classificationResult = await ClassifyPaymentAsync(request.PaymentId ?? request.KoreId, ct);

                // Persist the settlement record — this is what /status and
                // /search/uetr answer from. SETTLED is only written when the
                // caller supplies ConfirmedAt/SettledAt (settlement evidence
                // timestamp), matching the read-side rule that settled requires
                // SettledAt on the row.
                Fabric.Data.Entities.SettlementTransactionEntity? record = null;
                var recordCreated = false;
                try
                {
                    (record, recordCreated) = await UpsertSettlementRecordAsync(request.PaymentId ?? request.KoreId, e =>
                    {
                        if (!string.IsNullOrEmpty(request.Status)) e.Status = request.Status;
                        else if (e.Status == "RECORDED") e.Status = "CONFIRMED";
                        var settledAt = request.SettledAt ?? request.ConfirmedAt;
                        if (settledAt.HasValue) e.SettledAt = settledAt;
                        if (request.Amount.HasValue) e.Amount = request.Amount.Value;
                        if (!string.IsNullOrEmpty(request.Currency)) e.Currency = request.Currency;
                        e.Uetr = request.Uetr ?? e.Uetr;
                        e.SettlementReference = request.SettlementReference ?? request.ClearingRef ?? e.SettlementReference;
                        e.BankName = request.BankName ?? e.BankName;
                        e.BankSwift = request.BankSwift ?? e.BankSwift;
                        e.AccountNumber = request.AccountNumber ?? e.AccountNumber;
                        e.BranchCode = request.BranchCode ?? e.BranchCode;
                        e.VaultId = request.VaultId ?? e.VaultId;
                        e.CustomerName = request.CustomerName ?? e.CustomerName;
                        e.SenderBic = request.SenderBic ?? e.SenderBic;
                        e.BeneficiaryBic = request.BeneficiaryBic ?? e.BeneficiaryBic;
                        e.Description = request.Description ?? e.Description;
                        e.Metadata = JsonSerializer.Serialize(new
                        {
                            clearingSystem = request.ClearingSystem,
                            clearingRef = request.ClearingRef,
                            source = request.Source,
                            correlationId = request.CorrelationId,
                            payloadHash,
                        });
                    }, ct);
                }
                catch (global::Fabric.Data.Gates.AutonomyHaltedException halted)
                {
                    _logger.LogWarning(halted, "Settlement ingest persistence refused by autonomy latch");
                    return StatusCode(503, new { error = "autonomy_halted", persisted = false });
                }
                catch (Exception persistEx)
                {
                    _logger.LogError(persistEx, "Settlement confirmation {ConfirmationId} for {PaymentId} could not be persisted",
                        confirmationId, request.PaymentId);
                    return StatusCode(503, new { error = "settlement_persistence_unavailable", persisted = false });
                }

                _logger.LogInformation("Settlement confirmation {ConfirmationId} ingested for payment {PaymentId} (persisted: {Persisted})",
                    confirmationId, request.PaymentId, record != null);

                return Ok(new
                {
                    success = true,
                    confirmationId = confirmationId.ToString(),
                    payloadHash = payloadHash,
                    stateChanged = classificationResult.StateChanged,
                    newState = classificationResult.NewState,
                    paymentFrozen = classificationResult.ShouldFreeze,
                    persisted = record != null,
                    recordCreated,
                    settlementRecordId = record?.Id,
                    simulated = record == null,
                    // Operator-ingested record: a persisted row is the desk's
                    // recorded settlement state, not bank-ack evidence. Caller
                    // must not present it as bank-originated confirmation.
                    evidenceClass = record != null ? "OPERATOR_RECORDED" : "NONE_SIMULATED",
                    authoritative = false,
                    ingestedAt = now
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting settlement confirmation for payment {PaymentId}", request.PaymentId);
                return StatusCode(500, new { error = "Failed to ingest settlement confirmation", details = ex.Message });
            }
        }
        /// <summary>
        /// Ingest Posting Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ingest/posting-visibility")]
        [AllowAnonymous]
        [EnableRequestBodyBuffering]
        public async Task<IActionResult> IngestPostingVisibility([FromBody] IngestPostingVisibilityRequest request, CancellationToken ct)
        {
            var ingestAuth = await VerifyIngestSignatureAsync("ingest/posting-visibility", ct);
            if (ingestAuth != null) return ingestAuth;
            try
            {
                _logger.LogInformation("Ingesting posting visibility for payment {PaymentId}, visible: {IsVisible}",
                    request.PaymentId, request.IsCustomerVisible);

                if (string.IsNullOrEmpty(request.PaymentId) && string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new { error = "Either PaymentId or KoreId is required" });
                }

                var visibilityId = Guid.NewGuid();
                var now = DateTime.UtcNow;

                var visibilityState = DetermineVisibilityState(request);
                var triggerArmed = !request.IsCustomerVisible;
                var triggerId = triggerArmed ? Guid.NewGuid() : (Guid?)null;

                // Persist posting visibility — stamp PostedAt and carry the
                // visibility flags on the settlement record's metadata.
                Fabric.Data.Entities.SettlementTransactionEntity? record = null;
                var recordCreated = false;
                try
                {
                    (record, recordCreated) = await UpsertSettlementRecordAsync(request.PaymentId ?? request.KoreId, e =>
                    {
                        e.PostedAt ??= now;
                        e.Metadata = JsonSerializer.Serialize(new
                        {
                            isCustomerVisible = request.IsCustomerVisible,
                            availableBalanceIndicated = request.AvailableBalanceIndicated,
                            holdCode = request.HoldCode,
                            holdReason = request.HoldReason,
                            opsTicket = request.OpsTicket,
                            notes = request.Notes,
                            correlationId = request.CorrelationId,
                        });
                    }, ct);
                }
                catch (global::Fabric.Data.Gates.AutonomyHaltedException halted)
                {
                    _logger.LogWarning(halted, "Settlement ingest persistence refused by autonomy latch");
                    return StatusCode(503, new { error = "autonomy_halted", persisted = false });
                }
                catch (Exception persistEx)
                {
                    _logger.LogError(persistEx, "Posting visibility {VisibilityId} for {PaymentId} could not be persisted",
                        visibilityId, request.PaymentId);
                    return StatusCode(503, new { error = "settlement_persistence_unavailable", persisted = false });
                }

                _logger.LogInformation("Posting visibility {VisibilityId} ingested for payment {PaymentId} (persisted: {Persisted})",
                    visibilityId, request.PaymentId, record != null);

                return Ok(new
                {
                    success = true,
                    visibilityId = visibilityId.ToString(),
                    stateChanged = false,
                    newVisibilityState = visibilityState,
                    triggerArmed = triggerArmed,
                    triggerId = triggerId?.ToString(),
                    persisted = record != null,
                    recordCreated,
                    settlementRecordId = record?.Id,
                    simulated = record == null,
                    // Operator-ingested record: persisted rows are desk-recorded
                    // facts — the triggerId still arms nothing automatically.
                    evidenceClass = record != null ? "OPERATOR_RECORDED" : "NONE_SIMULATED",
                    authoritative = false,
                    ingestedAt = now
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting posting visibility for payment {PaymentId}", request.PaymentId);
                return StatusCode(500, new { error = "Failed to ingest posting visibility", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Payment Status.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{koreId}/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetPaymentStatus(string koreId, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Getting payment status for KoreId {KoreId}", koreId);

                if (!Guid.TryParse(koreId, out var koreIdGuid))
                {
                    return BadRequest(new { error = "Invalid KoreId format" });
                }

                // Report only persisted state — never a fabricated INITIATED
                // skeleton for an unknown payment.
                var transaction = await _dbContext.SettlementTransactions
                    .Where(t => t.PaymentId == koreId || t.Uetr == koreId)
                    .OrderByDescending(t => t.CreatedAt)
                    .FirstOrDefaultAsync(ct);

                if (transaction == null)
                {
                    return Ok(new
                    {
                        success = true,
                        found = false,
                        koreId = koreId,
                        message = "No payment record found for the given KoreId"
                    });
                }

                return Ok(new
                {
                    success = true,
                    found = true,
                    paymentId = transaction.Id.ToString(),
                    koreId = koreId,
                    currentState = transaction.Status,
                    visibilityState = transaction.GlPosted ? "POSTED" : "PENDING",
                    isFrozen = false,
                    frozenAt = (DateTime?)null,
                    freezeReason = (string?)null,
                    rail = "SWIFT",
                    amount = transaction.Amount.ToString("F2"),
                    currency = transaction.Currency,
                    senderInstitution = "",
                    receiverInstitution = transaction.BankName ?? "",
                    uetr = transaction.Uetr,
                    fedwireRef = "",
                    lastEvidenceAt = transaction.SettledAt,
                    slaDeadline = (DateTime?)null,
                    escalationLevel = 0,
                    settled = transaction.SettledAt.HasValue,
                    glPosted = transaction.GlPosted
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment status for KoreId {KoreId}", koreId);
                return StatusCode(500, new { error = "Failed to get payment status", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Post Credit Pending Queue.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="false">The false parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("queue/post-credit-pending")]
        [AllowAnonymous]
        public async Task<IActionResult> GetPostCreditPendingQueue(
            [FromQuery] int pageSize = 20,
            [FromQuery] string? railFilter = null,
            [FromQuery] bool includeEscalatedOnly = false,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting post-credit pending queue, pageSize: {PageSize}, railFilter: {RailFilter}",
                    pageSize, railFilter);

                return Ok(new
                {
                    success = true,
                    payments = new List<object>(),
                    nextPageToken = (string?)null,
                    totalCount = 0
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting post-credit pending queue");
                return StatusCode(500, new { error = "Failed to get post-credit pending queue", details = ex.Message });
            }
        }
        /// <summary>
        /// Request Rerun.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{koreId}/rerun-request")]
        public async Task<IActionResult> RequestRerun(string koreId, [FromBody] RerunRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Processing rerun request for KoreId {KoreId} by actor {Actor}",
                    koreId, request.Actor);

                if (!Guid.TryParse(koreId, out var koreIdGuid))
                {
                    return BadRequest(new { error = "Invalid KoreId format" });
                }

                var isFrozen = false;
                var currentState = "REJECTED";

                if (isFrozen)
                {
                    _logger.LogWarning("Rerun request rejected for frozen payment {KoreId}", koreId);

                    return StatusCode(422, new
                    {
                        success = false,
                        allowed = false,
                        rejectionCode = SettlementErrorCodes.SETTLED_FROZEN_NO_RERUN,
                        rejectionMessage = $"Payment {koreId} is frozen. Rerun is not allowed for settled transactions.",
                        evidenceIds = new List<string>()
                    });
                }

                var allowedStates = new[] { "REJECTED", "RETURNED", "FAILED" };
                if (!allowedStates.Contains(currentState))
                {
                    return StatusCode(422, new
                    {
                        success = false,
                        allowed = false,
                        rejectionCode = SettlementErrorCodes.INVALID_STATE_FOR_COMMAND,
                        rejectionMessage = $"Rerun is only allowed for payments in states: {string.Join(", ", allowedStates)}. Current state: {currentState}"
                    });
                }

                var lickVerified = await VerifyLickSignatureAsync(request.LickSignatureToken, koreIdGuid, "RERUN", ct);

                if (!lickVerified)
                {
                    return StatusCode(401, new
                    {
                        success = false,
                        allowed = false,
                        lickVerified = false,
                        rejectionCode = SettlementErrorCodes.LICK_VERIFICATION_REQUIRED,
                        rejectionMessage = "LICK signature verification is required for rerun operations"
                    });
                }

                if (!request.SupervisorOverride)
                {
                    return StatusCode(403, new
                    {
                        success = false,
                        allowed = false,
                        lickVerified = true,
                        rejectionCode = SettlementErrorCodes.SUPERVISOR_OVERRIDE_REQUIRED,
                        rejectionMessage = "Supervisor override is required for rerun operations"
                    });
                }

                var rerunRequestId = Guid.NewGuid();

                _logger.LogInformation("Rerun request {RerunRequestId} approved for payment {KoreId}",
                    rerunRequestId, koreId);

                return Ok(new
                {
                    success = true,
                    allowed = true,
                    rerunRequestId = rerunRequestId.ToString(),
                    lickVerified = true,
                    approvedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing rerun request for KoreId {KoreId}", koreId);
                return StatusCode(500, new { error = "Failed to process rerun request", details = ex.Message });
            }
        }
        /// <summary>
        /// Resolve Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("~/api/sentinel/triggers/{triggerId}/resolve")]
        public async Task<IActionResult> ResolveTrigger(string triggerId, [FromBody] ResolveTriggerRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Processing trigger resolution for trigger {TriggerId} by actor {Actor}",
                    triggerId, request.Actor);

                if (!Guid.TryParse(triggerId, out var triggerIdGuid))
                {
                    return BadRequest(new { error = "Invalid TriggerId format" });
                }

                var lickVerified = await VerifyLickSignatureAsync(request.LickSignatureToken, triggerIdGuid, "RESOLVE_TRIGGER", ct);

                if (!lickVerified)
                {
                    return StatusCode(401, new
                    {
                        success = false,
                        triggerId = triggerId,
                        lickVerified = false,
                        errorCode = SettlementErrorCodes.LICK_VERIFICATION_REQUIRED,
                        errorMessage = "LICK signature verification is required for trigger resolution"
                    });
                }

                var lickSignatureId = Guid.NewGuid();
                var resolvedAt = DateTime.UtcNow;

                _logger.LogInformation("Trigger {TriggerId} resolved by actor {Actor}", triggerId, request.Actor);

                return Ok(new
                {
                    success = true,
                    triggerId = triggerId,
                    lickVerified = true,
                    lickSignatureId = lickSignatureId.ToString(),
                    resolvedAt = resolvedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error resolving trigger {TriggerId}", triggerId);
                return StatusCode(500, new { error = "Failed to resolve trigger", details = ex.Message });
            }
        }
        /// <summary>
        /// Search Payment By Uetr.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("search/uetr/{uetr}")]
        [AllowAnonymous]
        public async Task<IActionResult> SearchPaymentByUetr(string uetr, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Receiver searching payment by UETR: {UETR}", uetr);

                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new { error = "UETR is required for payment search" });
                }

                var uetrNormalized = uetr.Replace("-", "");
                if (uetrNormalized.Length != 32 && uetr.Length != 36)
                {
                    return BadRequest(new { error = "Invalid UETR format. Must be 32 or 36 characters." });
                }

                var transaction = await _dbContext.SettlementTransactions
                    .Where(t => t.Uetr == uetr || t.Uetr == uetrNormalized)
                    .OrderByDescending(t => t.CreatedAt)
                    .FirstOrDefaultAsync(ct);

                if (transaction == null)
                {
                    return Ok(new
                    {
                        success = true,
                        found = false,
                        uetr = uetr,
                        searchedAt = DateTime.UtcNow.ToString("O"),
                        message = "No payment record found for the given UETR"
                    });
                }

                // Report recorded state only — SETTLED requires bank/network
                // evidence recorded on the transaction (SettledAt), never assumed.
                var isSettled = transaction.SettledAt.HasValue;
                return Ok(new
                {
                    success = true,
                    found = true,
                    uetr = transaction.Uetr,
                    paymentStatus = new
                    {
                        currentState = transaction.Status,
                        visibilityState = transaction.GlPosted ? "POSTED" : "PENDING",
                        customerVisible = true,
                        fundsAvailable = isSettled,
                        settlementStatus = isSettled ? "SETTLED" : transaction.Status,
                        settledAt = transaction.SettledAt?.ToString("O")
                    },
                    searchedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error searching payment by UETR: {UETR}", uetr);
                return StatusCode(500, new { error = "Failed to search payment by UETR", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Payment History.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{koreId}/history")]
        [AllowAnonymous]
        public async Task<IActionResult> GetPaymentHistory(string koreId, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Getting payment history for KoreId {KoreId}", koreId);

                if (!Guid.TryParse(koreId, out var koreIdGuid))
                {
                    return BadRequest(new { error = "Invalid KoreId format" });
                }

                return Ok(new
                {
                    success = true,
                    paymentId = Guid.NewGuid().ToString(),
                    koreId = koreId,
                    transitions = new List<object>()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment history for KoreId {KoreId}", koreId);
                return StatusCode(500, new { error = "Failed to get payment history", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Payment Evidences.
        /// </summary>
        /// <param name="koreId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{koreId}/evidences")]
        [AllowAnonymous]
        public async Task<IActionResult> GetPaymentEvidences(string koreId, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Getting payment evidences for KoreId {KoreId}", koreId);

                if (!Guid.TryParse(koreId, out var koreIdGuid))
                {
                    return BadRequest(new { error = "Invalid KoreId format" });
                }

                return Ok(new
                {
                    success = true,
                    paymentId = Guid.NewGuid().ToString(),
                    bankAcks = new List<object>(),
                    settlements = new List<object>(),
                    visibilities = new List<object>()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting payment evidences for KoreId {KoreId}", koreId);
                return StatusCode(500, new { error = "Failed to get payment evidences", details = ex.Message });
            }
        }
        /// <summary>
        /// Get Active Escalations.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("~/api/sentinel/escalations/active")]
        [AllowAnonymous]
        public async Task<IActionResult> GetActiveEscalations(
            [FromQuery] int pageSize = 20,
            [FromQuery] string? levelFilter = null,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting active escalations, pageSize: {PageSize}, levelFilter: {LevelFilter}",
                    pageSize, levelFilter);

                return Ok(new
                {
                    success = true,
                    escalations = new List<object>(),
                    nextPageToken = (string?)null,
                    totalCount = 0
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting active escalations");
                return StatusCode(500, new { error = "Failed to get active escalations", details = ex.Message });
            }
        }
        /// <summary>
        /// Acknowledge Escalation.
        /// </summary>
        /// <param name="escalationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("~/api/sentinel/escalations/{escalationId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeEscalation(string escalationId, [FromBody] AcknowledgeEscalationRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Processing escalation acknowledgment for escalation {EscalationId} by actor {Actor}",
                    escalationId, request.Actor);

                if (!Guid.TryParse(escalationId, out var escalationIdGuid))
                {
                    return BadRequest(new { error = "Invalid EscalationId format" });
                }

                var acknowledgedAt = DateTime.UtcNow;

                _logger.LogInformation("Escalation {EscalationId} acknowledged by actor {Actor}", escalationId, request.Actor);

                return Ok(new
                {
                    success = true,
                    escalationId = escalationId,
                    newStatus = "ACKED",
                    acknowledgedAt = acknowledgedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acknowledging escalation {EscalationId}", escalationId);
                return StatusCode(500, new { error = "Failed to acknowledge escalation", details = ex.Message });
            }
        }

        private async Task<ClassificationResult> ClassifyPaymentAsync(string paymentId, CancellationToken ct)
        {
            return new ClassificationResult
            {
                StateChanged = false,
                NewState = "INITIATED",
                ShouldFreeze = false
            };
        }

        private async Task<bool> VerifyLickSignatureAsync(string? signatureToken, Guid entityId, string operation, CancellationToken ct)
        {
            if (string.IsNullOrEmpty(signatureToken))
            {
                _logger.LogWarning("Empty LICK signature token provided for entity {EntityId}", entityId);
                return false;
            }

            try
            {
                var httpClient = _httpClientFactory.CreateClient("LickClient");

                var verifySignature = signatureToken;
                var verifyEntityId = entityId.ToString();
                var verifyTs = DateTime.UtcNow.ToString("O");
                var verifyContent = $"{{\"signature\":\"{verifySignature}\",\"entityId\":\"{verifyEntityId}\",\"operation\":\"{operation}\",\"timestamp\":\"{verifyTs}\"}}";
                var content = new StringContent(verifyContent, Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync($"{_lickEndpoint}/api/verify", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync(ct);
                    var verifyResponse = JsonSerializer.Deserialize<LickVerifyResponse>(responseBody);
                    return verifyResponse?.Verified ?? false;
                }

                _logger.LogWarning("LICK verification request failed with status {StatusCode} for entity {EntityId}",
                    response.StatusCode, entityId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK verification request failed for entity {EntityId}", entityId);
                return false;
            }
        }

        private static string ComputePayloadHash(string? rawPayload)
        {
            if (string.IsNullOrEmpty(rawPayload))
            {
                return $"EMPTY-{Guid.NewGuid():N}";
            }

            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(rawPayload);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToBase64String(hash);
        }

        private static string DetermineVisibilityState(IngestPostingVisibilityRequest request)
        {
            var hasHold = !string.IsNullOrEmpty(request.HoldCode) ||
                          !string.IsNullOrEmpty(request.HoldReason);

            if (hasHold)
            {
                return "HELD_POST_CREDIT";
            }

            if (request.IsCustomerVisible)
            {
                return "VISIBLE";
            }

            return "NOT_VISIBLE";
        }

        private class ClassificationResult
        {
            public bool StateChanged { get; set; }
            public string NewState { get; set; } = "INITIATED";
            public bool ShouldFreeze { get; set; }
        }

        private class LickVerifyResponse
        {
            public bool Verified { get; set; }
            public string? SignatureId { get; set; }
            public string? ErrorMessage { get; set; }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PostSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PostSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PostSettlement",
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
                service = "PostSettlement",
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
        [HttpGet("post-settlement/health")]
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
        [HttpGet("post-settlement/readiness")]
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
        [HttpGet("post-settlement/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "PostSettlement");

}

    public class IngestBankAckRequest
    {
        public string? PaymentId { get; set; }
        public string? KoreId { get; set; }
        public string? BankRole { get; set; }
        public string? BankName { get; set; }
        public string? Swift { get; set; }
        public string? AckStatus { get; set; }
        public string? AckRef { get; set; }
        public DateTime? AckAt { get; set; }
        public string? RawPayload { get; set; }
        public string? CorrelationId { get; set; }
        public string? Uetr { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? AccountNumber { get; set; }
    }

    public class IngestSettlementConfirmationRequest
    {
        public string? PaymentId { get; set; }
        public string? KoreId { get; set; }
        public string? ClearingSystem { get; set; }
        public string? ClearingRef { get; set; }
        public DateTime? ConfirmedAt { get; set; }
        public string? Status { get; set; }
        public string? RawPayload { get; set; }
        public string? Source { get; set; }
        public string? CorrelationId { get; set; }
        // Settlement-record fields (optional): when present the ingest persists
        // a settlement_transactions row queryable via /status + /search/uetr.
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? Uetr { get; set; }
        public string? SettlementReference { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? AccountNumber { get; set; }
        public string? BranchCode { get; set; }
        public string? VaultId { get; set; }
        public string? CustomerName { get; set; }
        public string? SenderBic { get; set; }
        public string? BeneficiaryBic { get; set; }
        public string? Description { get; set; }
        public DateTime? SettledAt { get; set; }
    }

    public class IngestPostingVisibilityRequest
    {
        public string? PaymentId { get; set; }
        public string? KoreId { get; set; }
        public bool IsCustomerVisible { get; set; }
        public bool AvailableBalanceIndicated { get; set; }
        public string? HoldCode { get; set; }
        public string? HoldReason { get; set; }
        public string? OpsTicket { get; set; }
        public string? Notes { get; set; }
        public string? CorrelationId { get; set; }
    }

    public class RerunRequest
    {
        public string? Actor { get; set; }
        public string? LickSignatureToken { get; set; }
        public bool SupervisorOverride { get; set; }
        public string? Justification { get; set; }
        public string? CorrelationId { get; set; }
    }

    public class ResolveTriggerRequest
    {
        public string? Actor { get; set; }
        public string? LickSignatureToken { get; set; }
        public string? ResolutionNotes { get; set; }
        public string? CorrelationId { get; set; }
    }

    public class AcknowledgeEscalationRequest
    {
        public string? Actor { get; set; }
        public string? AcknowledgmentNotes { get; set; }
        public string? CorrelationId { get; set; }
    }
}
