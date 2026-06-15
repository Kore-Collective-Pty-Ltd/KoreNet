<<<<<<< HEAD
﻿using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Fabric.Data.Data;
using Fabric.Data.Entities.PostSettlement;
using Microsoft.EntityFrameworkCore;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class PayLockXController : ControllerBase
        {
    
        private readonly ILogger<PayLockXController> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        public PayLockXController(
            ILogger<PayLockXController> logger,
            FabricDbContext dbContext,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
            _dbContext = dbContext ?? throw new ArgumentNullException(nameof(dbContext));
            _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
            _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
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
        public async Task<IActionResult> LockPayment([FromBody] PLXLockRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0)
            {
                return BadRequest(new { success = false, error = "Amount must be greater than zero" });
            }

            var now = DateTime.UtcNow;
            var expiresAt = now.AddHours(24);
            var payment = new PaymentEntity
            {
                Id = Guid.NewGuid(),
                KoreId = Guid.NewGuid(),
                Rail = "PAYLOCKX",
                Amount = request.Amount,
                Currency = NormalizeCurrency(request.Currency),
                CreatedAt = now,
                CurrentState = "LOCKED",
                VisibilityState = "DEPENDABLE",
                IsFrozen = true,
                FrozenAt = now,
                FreezeReason = $"Lock type {request.LockType ?? "STANDARD"}",
                InstructionId = request.TransactionId,
                Description = "PayLockX payment lock",
                MetadataJson = JsonSerializer.Serialize(new
                {
                    lockType = request.LockType ?? "STANDARD",
                    expiresAt
                })
            };

            _dbContext.Payments.Add(payment);
            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = "NONE",
                ToState = payment.CurrentState,
                Trigger = "LOCK_CREATED",
                Actor = "PayLockXController",
                At = now,
                CorrelationId = payment.KoreId,
                Reason = payment.FreezeReason
            });
            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                lockId = payment.Id,
                transactionId = request.TransactionId,
                amount = payment.Amount,
                currency = payment.Currency,
                lockType = request.LockType ?? "STANDARD",
                expiresAt = expiresAt.ToString("O"),
                status = payment.CurrentState,
                timestamp = now.ToString("O")
            });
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
        public async Task<IActionResult> ReleaseLock(string lockId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(lockId, out var lockGuid))
            {
                return BadRequest(new { success = false, error = "lockId must be a persisted GUID" });
            }

            var payment = await _dbContext.Payments.FirstOrDefaultAsync(p => p.Id == lockGuid && p.Rail == "PAYLOCKX", ct);
            if (payment == null)
            {
                return NotFound(new { success = false, error = "Lock not found" });
            }

            var previous = payment.CurrentState;
            payment.IsFrozen = false;
            payment.FrozenAt = null;
            payment.FreezeReason = null;
            payment.CurrentState = "RELEASED";
            payment.VisibilityState = "VISIBLE";
            payment.UpdatedAt = DateTime.UtcNow;

            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = previous,
                ToState = payment.CurrentState,
                Trigger = "LOCK_RELEASED",
                Actor = "PayLockXController",
                At = DateTime.UtcNow,
                CorrelationId = payment.KoreId
            });

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new { success = true, lockId = payment.Id, status = payment.CurrentState, releasedAt = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> ExtendLock(string lockId, [FromBody] PLXExtendRequest request, CancellationToken ct = default)
        {
            if (!Guid.TryParse(lockId, out var lockGuid))
            {
                return BadRequest(new { success = false, error = "lockId must be a persisted GUID" });
            }

            var payment = await _dbContext.Payments.FirstOrDefaultAsync(p => p.Id == lockGuid && p.Rail == "PAYLOCKX", ct);
            if (payment == null)
            {
                return NotFound(new { success = false, error = "Lock not found" });
            }

            var extensionHours = request.ExtendHours > 0 ? request.ExtendHours : 24;
            var newExpiry = DateTime.UtcNow.AddHours(extensionHours);
            var metadata = JsonSerializer.Serialize(new
            {
                extensionHours,
                expiresAt = newExpiry
            });

            var previous = payment.CurrentState;
            payment.IsFrozen = true;
            payment.CurrentState = "EXTENDED";
            payment.VisibilityState = "DEPENDABLE";
            payment.UpdatedAt = DateTime.UtcNow;
            payment.FreezeReason = $"Extended by {extensionHours}h";
            payment.MetadataJson = metadata;

            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = previous,
                ToState = payment.CurrentState,
                Trigger = "LOCK_EXTENDED",
                Actor = "PayLockXController",
                At = DateTime.UtcNow,
                CorrelationId = payment.KoreId,
                MetadataJson = metadata
            });

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new { success = true, lockId = payment.Id, newExpiry = newExpiry.ToString("O"), status = payment.CurrentState, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> GetLock(string lockId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(lockId, out var lockGuid))
            {
                return BadRequest(new { success = false, error = "lockId must be a persisted GUID" });
            }

            var payment = await _dbContext.Payments.AsNoTracking().FirstOrDefaultAsync(p => p.Id == lockGuid && p.Rail == "PAYLOCKX", ct);
            if (payment == null)
            {
                return NotFound(new { success = false, error = "Lock not found" });
            }

            return Ok(new
            {
                success = true,
                lockId = payment.Id,
                transactionId = payment.InstructionId,
                status = payment.CurrentState,
                isFrozen = payment.IsFrozen,
                frozenAt = payment.FrozenAt,
                reason = payment.FreezeReason,
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public async Task<IActionResult> ListLocks([FromQuery] int limit = 50, CancellationToken ct = default)
        {
            var safeLimit = Math.Clamp(limit, 1, 200);
            var locks = await _dbContext.Payments
                .AsNoTracking()
                .Where(p => p.Rail == "PAYLOCKX")
                .OrderByDescending(p => p.CreatedAt)
                .Take(safeLimit)
                .Select(p => new
                {
                    lockId = p.Id,
                    transactionId = p.InstructionId,
                    amount = p.Amount,
                    currency = p.Currency,
                    state = p.CurrentState,
                    isFrozen = p.IsFrozen,
                    frozenAt = p.FrozenAt,
                    reason = p.FreezeReason
                })
                .ToListAsync(ct);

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
        public async Task<IActionResult> CreateEscrowLock([FromBody] PLXEscrowRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0)
            {
                return BadRequest(new { success = false, error = "Amount must be greater than zero" });
            }

            var now = DateTime.UtcNow;
            var payment = new PaymentEntity
            {
                Id = Guid.NewGuid(),
                KoreId = Guid.NewGuid(),
                Rail = "PAYLOCKX_ESCROW",
                Amount = request.Amount,
                Currency = "ZAR",
                CreatedAt = now,
                CurrentState = "ESCROWED",
                VisibilityState = "DEPENDABLE",
                IsFrozen = true,
                FrozenAt = now,
                FreezeReason = "Escrow lock active",
                MetadataJson = JsonSerializer.Serialize(new { conditions = request.Conditions ?? Array.Empty<string>() })
            };

            _dbContext.Payments.Add(payment);
            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = "NONE",
                ToState = payment.CurrentState,
                Trigger = "ESCROW_LOCK_CREATED",
                Actor = "PayLockXController",
                At = now,
                CorrelationId = payment.KoreId,
                EvidenceRefs = JsonSerializer.Serialize(request.Conditions ?? Array.Empty<string>())
            });
            await _dbContext.SaveChangesAsync(ct);

            return Ok(new { success = true, escrowLockId = payment.Id, amount = payment.Amount, conditions = request.Conditions, status = payment.CurrentState, timestamp = now.ToString("O") });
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
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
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
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

        private static string NormalizeCurrency(string? currency)
        {
            return string.IsNullOrWhiteSpace(currency) ? "ZAR" : currency.Trim().ToUpperInvariant();
        }
}

    public class PLXLockRequest { public string TransactionId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } public string? LockType { get; set; } }
    public class PLXExtendRequest { public int ExtendHours { get; set; } }
    public class PLXEscrowRequest { public decimal Amount { get; set; } public string[]? Conditions { get; set; } 
    }
}
=======
﻿using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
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

        public PayLockXController(
        ILogger<PayLockXController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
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
        public async Task<IActionResult> LockPayment([FromBody] PLXLockRequest request) => Ok(new { success = true, lockId = $"PLX-{Guid.NewGuid().ToString()[..8].ToUpper()}", transactionId = request.TransactionId, amount = request.Amount, currency = request.Currency ?? "ZAR", lockType = request.LockType ?? "STANDARD", expiresAt = DateTime.UtcNow.AddHours(24).ToString("O"), status = "LOCKED", timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> ReleaseLock(string lockId) => Ok(new { success = true, lockId, status = "RELEASED", releasedAt = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> ExtendLock(string lockId, [FromBody] PLXExtendRequest request) => Ok(new { success = true, lockId, newExpiry = DateTime.UtcNow.AddHours(request.ExtendHours > 0 ? request.ExtendHours : 24).ToString("O"), status = "EXTENDED", timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> GetLock(string lockId) => Ok(new { success = true, lockId, status = "LOCKED", timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// List Locks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("locks")]
        public async Task<IActionResult> ListLocks([FromQuery] int limit = 50) => Ok(new { success = true, locks = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> CreateEscrowLock([FromBody] PLXEscrowRequest request) => Ok(new { success = true, escrowLockId = $"PLX-ESC-{Guid.NewGuid().ToString()[..8].ToUpper()}", amount = request.Amount, conditions = request.Conditions, status = "ESCROWED", timestamp = DateTime.UtcNow.ToString("O") });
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
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class PLXLockRequest { public string TransactionId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } public string? LockType { get; set; } }
    public class PLXExtendRequest { public int ExtendHours { get; set; } }
    public class PLXEscrowRequest { public decimal Amount { get; set; } public string[]? Conditions { get; set; } 
    }
}
>>>>>>> origin/main
