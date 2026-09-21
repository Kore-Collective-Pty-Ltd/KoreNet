using Fabric.Data.Data;

using Fabric.Data.Data.Models;

using KoreNet.API.Services;

using KoreNet.API.Models;

using Microsoft.AspNetCore.Authorization;

using Microsoft.AspNetCore.Mvc;

using KoreNet.API.Helpers;

using Microsoft.Extensions.DependencyInjection;

using Microsoft.EntityFrameworkCore;

using Microsoft.Extensions.Logging;

using System;

using System.Linq;

using System.Text.Json;

using System.Threading;

using System.Threading.Tasks;

using global::Common.Fabric.Services;



namespace KoreNet.API.Controllers

{

    [ApiController]

    [Route("api/v1/treasury/transfers")]

    [Authorize]

    public partial class TreasuryTransfersController : ControllerBase

    {

        private readonly ILogger<TreasuryTransfersController> _logger;

        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;

        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        private readonly ITreasuryTransferService _transferService;

        private readonly ITreasuryRecipientService _recipientService;

        private readonly ITreasuryReservationService _reservationService;

        private readonly IApprovalWorkflowService _approvalService;

        private readonly IVaultEntitlementStore _entitlements;

        private readonly FabricDbContext _context;



        public TreasuryTransfersController(

            ITreasuryTransferService transferService,

            ITreasuryRecipientService recipientService,

            ITreasuryReservationService reservationService,

            IApprovalWorkflowService approvalService,

            IVaultEntitlementStore entitlements,

            FabricDbContext context,

            global::Common.Fabric.Services.IUniversalLickService lickService,

            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,

            ILogger<TreasuryTransfersController> logger)

        {

            _logger = logger;

            _lickService = lickService;

            _visibilityService = visibilityService;

            _transferService = transferService;

            _recipientService = recipientService;

            _reservationService = reservationService;

            _approvalService = approvalService;

            _entitlements = entitlements;

            _context = context;

        }

        /// <summary>

        /// Get Transfers.

        /// </summary>

        /// <param name="null">The null parameter.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet]

        public async Task<IActionResult> GetTransfers([FromQuery] string from_date = null)

        {

            try

            {

                var query = _context.TreasuryTransfers.AsQueryable();

                

                if (!string.IsNullOrEmpty(from_date) && DateTime.TryParse(from_date, out var fromDate))

                {

                    query = query.Where(t => t.CreatedAt >= fromDate);

                }



                var transfers = await query.ToListAsync();



                var result = transfers.Select(t => new

                {

                    transfer_id = t.TransferId,

                    from_vault_id = t.FromVaultId,

                    to_recipient_code = t.ToRecipientCode,

                    amount = t.Amount,

                    currency = t.Currency,

                    transfer_type = t.TransferType,

                    status = t.Status,

                    provider_reference = t.ProviderReference,

                    created_at = t.CreatedAt,

                    completed_at = t.CompletedAt

                }).ToList();



                return Ok(new { transfers = result });

            }

            catch (Exception ex)

            {

                return StatusCode(500, new { error = ex.Message });

            }

        }

        /// <summary>

        /// Create Transfer.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost]
        public Task<IActionResult> CreateTransfer([FromBody] CreateTransferRequest request)
            => CreateTransferCoreAsync(request, false);

        [HttpPost("~/api/v1/bank/transfer")]
        public Task<IActionResult> CreateBankTransfer([FromBody] CreateTransferRequest request)
            => CreateTransferCoreAsync(request, true);

        private async Task<IActionResult> CreateTransferCoreAsync(CreateTransferRequest request, bool bankDispatch)
        {
            var idempotencyKey = Request.Headers["Idempotency-Key"].ToString();
            var bankCaller = User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value ?? User.Identity?.Name;
            if (bankDispatch && (User.Identity?.IsAuthenticated != true || string.IsNullOrWhiteSpace(bankCaller)))
                return Unauthorized();
            if (bankDispatch && (string.IsNullOrWhiteSpace(idempotencyKey) || idempotencyKey.Length > 128))
                return BadRequest(new { error = "Idempotency-Key header is required and must not exceed 128 characters" });

            if (request.Amount <= 0 || request.Amount > 9999999999999999.99m
                || decimal.Round(request.Amount, 2) != request.Amount || string.IsNullOrWhiteSpace(request.FromVaultId)
                || string.IsNullOrWhiteSpace(request.ToRecipientCode)
                || request.Currency?.Length != 3 || request.Currency.Any(character => character < 'A' || character > 'Z')
                || string.IsNullOrWhiteSpace(request.TransferType)
                || string.IsNullOrWhiteSpace(request.Destination?.Provider)
                || string.IsNullOrWhiteSpace(request.Destination?.Method))
                return BadRequest(new { error = "Explicit source vault, recipient, positive amount, ISO currency, transfer type, provider and method are required" });

            var recipient = await _recipientService.GetRecipientByCodeAsync(request.ToRecipientCode);

            if (recipient == null)

                return BadRequest(new { error = $"Recipient {request.ToRecipientCode} not found" });

            ApprovalRequest? bankApproval = null;
            if (bankDispatch)
            {
                var (denied, approval) = await VerifyBankApprovalAsync(request, recipient, bankCaller!);
                if (denied != null) return denied;
                bankApproval = approval;
            }


            if (!string.IsNullOrEmpty(request.ReservationId))

            {

                var reservation = await _reservationService.GetReservationAsync(request.ReservationId);

                if (reservation == null || !string.Equals(reservation.Status, "RESERVED", StringComparison.OrdinalIgnoreCase))

                    return BadRequest(new { error = "Invalid or inactive reservation" });

            }



            var initiatedBy = User.Identity?.Name ?? "system";

            var transfer = new TreasuryTransfer

            {

                FromVaultId = request.FromVaultId,

                ToRecipientCode = request.ToRecipientCode,

                ReservationId = request.ReservationId,

                Amount = request.Amount,

                Currency = request.Currency,

                TransferType = request.TransferType,

                Provider = request.Destination?.Provider,

                Method = request.Destination?.Method,

                DestinationDetails = JsonSerializer.Serialize(request.Destination),

                Metadata = JsonSerializer.Serialize(request.Metadata),

                WebhookUrl = request.Webhook?.OnSuccess,

                InitiatedBy = bankDispatch ? bankCaller : initiatedBy

            };



            TreasuryTransfer created;
            try
            {
                created = bankDispatch
                    ? await _transferService.CreateBankTransferAsync(transfer, bankApproval!.RequestId)
                    : await _transferService.CreateTransferAsync(transfer);
            }
            catch (InvalidOperationException error) when (error.Message == "IDEMPOTENCY_CONFLICT")
            {
                return Conflict(new { error = "IDEMPOTENCY_CONFLICT", correlationId = HttpContext.TraceIdentifier });
            }

            if (bankDispatch)
            {
                // The transfer key already binds this approval to one transfer, so a failure here cannot double-spend it.
                await _approvalService.MarkApprovalExecutedAsync(bankApproval!.RequestId);
                return AcceptedAtAction(nameof(GetTransferStatus), new { transferId = created.TransferId }, new
                {
                    transferId = created.TransferId, status = created.MovementStatus,
                    providerReference = created.ProviderReference, uetr = created.Uetr,
                    glPosted = false, correlationId = HttpContext.TraceIdentifier
                });
            }



            // Transfer is now PENDING — Movement Orchestrator will pick it up,

            // dispatch to SWIFT, and update status + providerReference with a real UETR.

            return Ok(created);

        }

        private async Task<(IActionResult? Denied, ApprovalRequest? Approval)> VerifyBankApprovalAsync(
            CreateTransferRequest request, TreasuryRecipient recipient, string caller)
        {
            if (string.IsNullOrWhiteSpace(request.ApprovalRequestId))
                return (StatusCode(403, new { error = "An approved approvalRequestId is required for bank dispatch" }), null);

            var tenantId = User.FindFirst("tenant")?.Value ?? User.FindFirst("tenantId")?.Value;
            if (string.IsNullOrWhiteSpace(tenantId))
                return (StatusCode(403, new { error = "A tenant-bound identity is required for bank dispatch" }), null);
            if (!await _entitlements.IsEntitledAsync(
                    tenantId, caller, request.FromVaultId, request.Amount, request.Currency, HttpContext.RequestAborted))
                return (StatusCode(403, new { error = "Caller is not entitled to draw on this vault" }), null);
            if (!await _entitlements.IsBeneficiaryAllowedAsync(
                    tenantId, request.FromVaultId, recipient.AccountIdentifier ?? string.Empty, request.Currency,
                    HttpContext.RequestAborted))
                return (StatusCode(403, new { error = "This vault is not permitted to pay the requested destination" }), null);

            ApprovalRequest approval;
            try { approval = await _approvalService.GetApprovalRequestAsync(request.ApprovalRequestId); }
            catch (KeyNotFoundException) { return (StatusCode(403, new { error = "Approval not found" }), null); }

            // The maker who obtained the approval must be the caller, so an approval cannot be replayed by a third party.
            if (approval.Status != ApprovalStatus.Approved
                || !string.Equals(approval.InitiatedBy, caller, StringComparison.OrdinalIgnoreCase)
                || approval.RequiredApprovalCount <= 0
                || (approval.ExpiresAt.HasValue && DateTime.UtcNow > approval.ExpiresAt.Value)
                || approval.Amount != request.Amount
                || !string.Equals(approval.Currency, request.Currency, StringComparison.Ordinal)
                || !string.Equals(approval.FromVaultId, request.FromVaultId, StringComparison.Ordinal)
                || !string.Equals(approval.ToAddress, recipient.AccountIdentifier, StringComparison.Ordinal))
                return (StatusCode(403, new { error = "Approval does not authorize this exact instruction" }), null);

            return (null, approval);
        }

        /// <summary>

        /// Get Transfer.

        /// </summary>

        /// <param name="transferId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("{transferId}")]

        public async Task<IActionResult> GetTransfer(string transferId)

        {

            var transfer = await _transferService.GetTransferAsync(transferId);

            if (transfer == null)

                return NotFound(new { error = "Transfer not found" });



            return Ok(transfer);

        }

        /// <summary>

        /// Get Transfer Status.

        /// </summary>

        /// <param name="transferId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("{transferId}/status")]

        public async Task<IActionResult> GetTransferStatus(string transferId)

        {

            var transfer = await _transferService.GetTransferAsync(transferId);

            if (transfer == null)

                return NotFound(new { error = "Transfer not found" });



            return Ok(new

            {

                transfer_id = transfer.TransferId,

                status = transfer.Status,

                amount = transfer.Amount,

                currency = transfer.Currency,

                provider_reference = transfer.ProviderReference,

                created_at = transfer.CreatedAt,

                completed_at = transfer.CompletedAt

            });

        }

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

        /// Movement Orchestrator health — returns DB backlog counts and oldest pending transfer age.

        /// </summary>

        [HttpGet("health/movement-orchestrator")]

        [AllowAnonymous]

        public async Task<IActionResult> MovementOrchestratorHealth()

        {

            try

            {

                var backlog = await _transferService.GetPendingBacklogCountAsync();

                var oldestAt = await _transferService.GetOldestPendingTransferCreatedAtAsync();

                var oldestAgeSeconds = oldestAt.HasValue

                    ? (int)(DateTime.UtcNow - oldestAt.Value).TotalSeconds

                    : (int?)null;



                return Ok(new

                {

                    status = backlog == 0 ? "IDLE" : "ACTIVE",

                    pendingBacklog = backlog,

                    oldestPendingAgeSeconds = oldestAgeSeconds,

                    checkedAt = DateTime.UtcNow.ToString("O")

                });

            }

            catch (Exception ex)

            {

                return StatusCode(500, new { status = "DEGRADED", error = ex.Message });

            }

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

                service = "TreasuryTransfers",

                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,

                requestCount = 0,

                errorCount = 0,

                version = "7.7.7",

                timestamp = DateTime.UtcNow.ToString("O")

            });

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

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryTransfers-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryTransfers", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "TreasuryTransfers",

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

                service = "TreasuryTransfers",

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



    public class CreateTransferRequest

    {

        public string? ApprovalRequestId { get; set; }

        public string FromVaultId { get; set; } = string.Empty;

        public string ToRecipientCode { get; set; } = string.Empty;

        public string? ReservationId { get; set; }

        public decimal Amount { get; set; }

        public string Currency { get; set; } = string.Empty;

        public string TransferType { get; set; } = string.Empty;

        public TransferDestination? Destination { get; set; }

        public object? Metadata { get; set; }

        public WebhookConfig? Webhook { get; set; }

    }



    public class TransferDestination

    {

        public string? Provider { get; set; }

        public string? Method { get; set; }

        public object? Details { get; set; }

    }



    public class WebhookConfig

    {

        public string? OnSuccess { get; set; }

        public string? OnFailure { get; set; }



        }

}

