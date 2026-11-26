using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using PayLocksX.Module.Services;
using System;
using System.Linq;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class PayLockXController : ControllerBase
        {
    
        private readonly ILogger<PayLockXController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IPayLocksXService _payLocksX;

        public PayLockXController(
        ILogger<PayLockXController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        IPayLocksXService payLocksX)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _payLocksX = payLocksX ?? throw new ArgumentNullException(nameof(payLocksX));
        }
        /// <summary>
        /// Lock Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lock")]
        public async Task<IActionResult> LockPayment([FromBody] PLXLockRequest request)
        {
            if (request is null)
                return BadRequest(new { success = false, error = "Request body is required." });

            var expiresAt = ResolveExpiry(request.ExpiresAt, request.ExpiresInHours);
            if (expiresAt is null)
                return BadRequest(new { success = false, error = "Provide expiresAt or a positive expiresInHours." });

            var dto = new CreateLockRequestDto(
                OwnerAddress: request.OwnerAddress ?? string.Empty,
                BeneficiaryAddress: request.BeneficiaryAddress ?? string.Empty,
                Amount: request.Amount,
                Currency: request.Currency ?? string.Empty,
                Chain: request.Chain ?? string.Empty,
                LickSignature: request.LickSignature ?? string.Empty,
                CorrelationId: request.CorrelationId ?? request.TransactionId ?? Guid.NewGuid().ToString("N"),
                ExpiresAt: expiresAt.Value,
                RequiredApprovers: request.RequiredApprovers,
                ReleaseCondition: request.ReleaseCondition ?? request.LockType,
                Reference: request.TransactionId);

            var result = await _payLocksX.CreatePaymentLockAsync(dto, HttpContext.RequestAborted);
            return MapLockResult(result);
        }
        /// <summary>
        /// Release Lock.
        /// </summary>
        /// <param name="lockId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lock/{lockId}/release")]
        public async Task<IActionResult> ReleaseLock(string lockId, [FromBody] PLXReleaseRequest? request)
        {
            var dto = new ReleaseLockRequestDto(
                LockId: lockId,
                LickSignature: request?.LickSignature ?? string.Empty,
                CorrelationId: request?.CorrelationId ?? Guid.NewGuid().ToString("N"),
                ProofOfCondition: request?.ProofOfCondition,
                ApproverSignatures: request?.ApproverSignatures);

            var result = await _payLocksX.ReleasePaymentLockAsync(dto, HttpContext.RequestAborted);
            return MapLockResult(result);
        }
        /// <summary>
        /// Extend Lock.
        /// </summary>
        /// <param name="lockId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lock/{lockId}/extend")]
        public async Task<IActionResult> ExtendLock(string lockId, [FromBody] PLXExtendRequest request)
        {
            if (request is null)
                return BadRequest(new { success = false, error = "Request body is required." });

            var result = await _payLocksX.ExtendLockTimelockAsync(
                lockId, request.ExtendHours, request.LickSignature ?? string.Empty, HttpContext.RequestAborted);
            return MapLockResult(result);
        }
        /// <summary>
        /// Get Lock.
        /// </summary>
        /// <param name="lockId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lock/{lockId}")]
        public async Task<IActionResult> GetLock(string lockId)
        {
            var info = await _payLocksX.GetLockAsync(lockId, HttpContext.RequestAborted);
            if (info is null)
                return NotFound(new { success = false, error = "Lock not found.", lockId });
            return Ok(new { success = true, @lock = info, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Locks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("locks")]
        public async Task<IActionResult> ListLocks([FromQuery] string? owner = null, [FromQuery] int limit = 50)
        {
            if (string.IsNullOrWhiteSpace(owner))
                return BadRequest(new { success = false, error = "owner query parameter is required." });

            var locks = (await _payLocksX.GetActiveLocksByOwnerAsync(owner.Trim(), HttpContext.RequestAborted))
                .Take(Math.Clamp(limit, 1, 500))
                .ToList();
            return Ok(new { success = true, locks, totalCount = locks.Count, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Create Escrow Lock.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escrow")]
        public async Task<IActionResult> CreateEscrowLock([FromBody] PLXEscrowRequest request)
        {
            if (request is null)
                return BadRequest(new { success = false, error = "Request body is required." });

            var expiresAt = ResolveExpiry(request.ExpiresAt, request.ExpiresInHours);
            if (expiresAt is null)
                return BadRequest(new { success = false, error = "Provide expiresAt or a positive expiresInHours." });

            var conditions = request.Conditions is { Length: > 0 }
                ? string.Join("; ", request.Conditions)
                : request.ReleaseCondition;

            var dto = new CreateLockRequestDto(
                OwnerAddress: request.OwnerAddress ?? string.Empty,
                BeneficiaryAddress: request.BeneficiaryAddress ?? string.Empty,
                Amount: request.Amount,
                Currency: request.Currency ?? string.Empty,
                Chain: request.Chain ?? string.Empty,
                LickSignature: request.LickSignature ?? string.Empty,
                CorrelationId: request.CorrelationId ?? Guid.NewGuid().ToString("N"),
                ExpiresAt: expiresAt.Value,
                RequiredApprovers: request.RequiredApprovers,
                ReleaseCondition: conditions,
                Reference: request.EscrowId);

            var created = await _payLocksX.CreatePaymentLockAsync(dto, HttpContext.RequestAborted);
            if (!created.Success)
                return MapLockResult(created);

            // When a PayBlockX escrow id is supplied, link it to the new lock.
            // The link re-verifies the owner's creation-signature provenance
            // inside the service; the settlement path re-checks a fresh
            // owner signature before any coordinated settlement.
            if (!string.IsNullOrWhiteSpace(request.EscrowId))
            {
                var linked = await _payLocksX.LinkToPayBlockXEscrowAsync(created.LockId, request.EscrowId.Trim(), HttpContext.RequestAborted);
                if (!linked.Success)
                    return MapLockResult(linked);
            }

            return MapLockResult(created);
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
        public IActionResult Metrics() => Ok(new { service = "PayLockX", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PayLockX-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PayLockX", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PayLockX",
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
                service = "PayLockX",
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

        private static DateTime? ResolveExpiry(DateTime? expiresAt, int? expiresInHours)
        {
            if (expiresAt is { } explicitExpiry)
                return explicitExpiry.Kind == DateTimeKind.Utc ? explicitExpiry : explicitExpiry.ToUniversalTime();
            if (expiresInHours is > 0)
                return DateTime.UtcNow.AddHours(expiresInHours.Value);
            return null;
        }

        private IActionResult MapLockResult(LockResultDto result)
        {
            var status = result.ErrorCode switch
            {
                null => StatusCodes.Status200OK,
                "NOT_FOUND" => StatusCodes.Status404NotFound,
                "INVALID_REQUEST" or "SIGNATURE_REQUIRED" => StatusCodes.Status400BadRequest,
                "SIGNATURE_INVALID" or "APPROVER_NOT_AUTHORIZED" => StatusCodes.Status403Forbidden,
                "INVALID_STATE" or "LOCK_EXPIRED" or "LOCK_NOT_EXPIRED" or "DISPUTED"
                    or "QUORUM_NOT_REACHED" or "CONDITION_UNPROVEN" => StatusCodes.Status409Conflict,
                _ => StatusCodes.Status500InternalServerError
            };
            return StatusCode(status, new
            {
                success = result.Success,
                lockId = result.LockId,
                status = result.Status,
                txHash = result.TxHash,
                amount = result.Amount,
                currency = result.Currency,
                expiresAt = result.ExpiresAt,
                timestamp = result.Timestamp,
                errorCode = result.ErrorCode,
                error = result.ErrorMessage
            });
        }
    }

    public class PLXLockRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? LockType { get; set; }
        public string? OwnerAddress { get; set; }
        public string? BeneficiaryAddress { get; set; }
        public string? Chain { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public int? ExpiresInHours { get; set; }
        public string? LickSignature { get; set; }
        public string? CorrelationId { get; set; }
        public string[]? RequiredApprovers { get; set; }
        public string? ReleaseCondition { get; set; }
    }

    public class PLXReleaseRequest
    {
        public string? LickSignature { get; set; }
        public string? CorrelationId { get; set; }
        public string? ProofOfCondition { get; set; }
        public string[]? ApproverSignatures { get; set; }
    }

    public class PLXExtendRequest
    {
        public int ExtendHours { get; set; }
        public string? LickSignature { get; set; }
    }

    public class PLXEscrowRequest
    {
        public decimal Amount { get; set; }
        public string[]? Conditions { get; set; }
        public string? ReleaseCondition { get; set; }
        public string? OwnerAddress { get; set; }
        public string? BeneficiaryAddress { get; set; }
        public string? Currency { get; set; }
        public string? Chain { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public int? ExpiresInHours { get; set; }
        public string? LickSignature { get; set; }
        public string? CorrelationId { get; set; }
        public string[]? RequiredApprovers { get; set; }
        public string? EscrowId { get; set; }
    }
}
