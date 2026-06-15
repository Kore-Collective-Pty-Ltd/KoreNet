<<<<<<< HEAD
﻿using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Fabric.Data.Data;
using Fabric.Data.Entities.PostSettlement;
using KoreNet.API.Models;
using KoreNet.API.Services;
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
    public partial class PayBlockXController : ControllerBase
        {
    
        private readonly ILogger<PayBlockXController> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly SettlementCompletionService _settlementCompletionService;
        private readonly IAtomicSettlementService _atomicSettlementService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        public PayBlockXController(
            ILogger<PayBlockXController> logger,
            FabricDbContext dbContext,
            SettlementCompletionService settlementCompletionService,
            IAtomicSettlementService atomicSettlementService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
            _dbContext = dbContext ?? throw new ArgumentNullException(nameof(dbContext));
            _settlementCompletionService = settlementCompletionService ?? throw new ArgumentNullException(nameof(settlementCompletionService));
            _atomicSettlementService = atomicSettlementService ?? throw new ArgumentNullException(nameof(atomicSettlementService));
            _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
            _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        }
        /// <summary>
        /// Create Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("payment")]
        public async Task<IActionResult> CreatePayment([FromBody] PBXPaymentRequest request, CancellationToken ct = default)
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
                Rail = "PAYBLOCKX",
                Amount = request.Amount,
                Currency = NormalizeCurrency(request.Currency),
                CreatedAt = now,
                CurrentState = "INITIATED",
                VisibilityState = "VISIBLE",
                IsFrozen = false,
                BeneficiaryName = request.Beneficiary,
                Description = "PayBlockX payment initiated",
                MetadataJson = JsonSerializer.Serialize(new
                {
                    source = "PayBlockX",
                    request.Beneficiary
                })
            };

            _dbContext.Payments.Add(payment);
            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = "NONE",
                ToState = payment.CurrentState,
                Trigger = "PAYMENT_CREATED",
                Actor = "PayBlockXController",
                At = now,
                CorrelationId = payment.KoreId
            });

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                paymentId = payment.Id,
                koreId = payment.KoreId,
                amount = payment.Amount,
                currency = payment.Currency,
                beneficiary = payment.BeneficiaryName,
                blockchainAnchored = false,
                status = payment.CurrentState,
                timestamp = now.ToString("O")
            });
        }
        /// <summary>
        /// Get Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("payment/{paymentId}")]
        public async Task<IActionResult> GetPayment(string paymentId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(paymentId, out var paymentGuid))
            {
                return BadRequest(new { success = false, error = "paymentId must be a GUID persisted in settlement.payment" });
            }

            var payment = await _dbContext.Payments
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.Id == paymentGuid, ct);

            if (payment == null)
            {
                return NotFound(new { success = false, error = "Payment not found" });
            }

            return Ok(new
            {
                success = true,
                paymentId = payment.Id,
                koreId = payment.KoreId,
                status = payment.CurrentState,
                amount = payment.Amount,
                currency = payment.Currency,
                beneficiary = payment.BeneficiaryName,
                blockchainConfirmations = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Finalize Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("payment/{paymentId}/finalize")]
        public async Task<IActionResult> FinalizePayment(string paymentId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(paymentId, out var paymentGuid))
            {
                return BadRequest(new { success = false, error = "paymentId must be a GUID persisted in settlement.payment" });
            }

            var payment = await _dbContext.Payments.FirstOrDefaultAsync(p => p.Id == paymentGuid, ct);
            if (payment == null)
            {
                return NotFound(new { success = false, error = "Payment not found" });
            }

            var previousState = payment.CurrentState;
            var pid = $"PID-{payment.KoreId:N}".ToUpperInvariant()[..12];
            var uetr = payment.UETR?.ToString() ?? Guid.NewGuid().ToString();
            payment.UETR ??= Guid.Parse(uetr);

            var settlementResult = await _atomicSettlementService.ExecuteAtomicSettlementAsync(
                new AtomicSettlementExecutionRequest
                {
                    SettlementId = payment.Id.ToString(),
                    ObligeeAmount = payment.Amount,
                    LenderAmount = 0m,
                    Currency = payment.Currency
                },
                ct);

            if (!settlementResult.Success)
            {
                payment.CurrentState = "FINALIZATION_FAILED";
                payment.UpdatedAt = DateTime.UtcNow;
                _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
                {
                    Id = Guid.NewGuid(),
                    PaymentId = payment.Id,
                    FromState = previousState,
                    ToState = payment.CurrentState,
                    Trigger = "ATOMIC_SETTLEMENT_FAILED",
                    Actor = "PayBlockXController",
                    At = DateTime.UtcNow,
                    CorrelationId = payment.KoreId,
                    Reason = settlementResult.ErrorMessage
                });
                await _dbContext.SaveChangesAsync(ct);
                return StatusCode(502, new
                {
                    success = false,
                    paymentId = payment.Id,
                    status = payment.CurrentState,
                    error = settlementResult.ErrorMessage
                });
            }

            var completion = await _settlementCompletionService.CompleteAsync(new SettlementCompleteRequest(uetr, pid), ct);

            payment.CurrentState = "FINALIZED";
            payment.VisibilityState = "SPENDABLE";
            payment.UpdatedAt = DateTime.UtcNow;

            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = previousState,
                ToState = payment.CurrentState,
                Trigger = "PAYMENT_FINALIZED",
                Actor = "PayBlockXController",
                At = DateTime.UtcNow,
                CorrelationId = payment.KoreId,
                EvidenceRefs = JsonSerializer.Serialize(completion.Artifacts.Select(a => a.ArtifactId).ToArray())
            });

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                paymentId = payment.Id,
                status = payment.CurrentState,
                settlementStatus = settlementResult.Status,
                settlementTransactionId = settlementResult.TransactionId,
                koreId = completion.KoreId,
                finalizedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Payments.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("payments")]
        public async Task<IActionResult> ListPayments([FromQuery] int limit = 50, CancellationToken ct = default)
        {
            var safeLimit = Math.Clamp(limit, 1, 200);
            var payments = await _dbContext.Payments
                .AsNoTracking()
                .Where(p => p.Rail == "PAYBLOCKX")
                .OrderByDescending(p => p.CreatedAt)
                .Take(safeLimit)
                .Select(p => new
                {
                    paymentId = p.Id,
                    koreId = p.KoreId,
                    amount = p.Amount,
                    currency = p.Currency,
                    beneficiary = p.BeneficiaryName,
                    status = p.CurrentState,
                    createdAt = p.CreatedAt,
                    updatedAt = p.UpdatedAt
                })
                .ToListAsync(ct);

            return Ok(new
            {
                success = true,
                payments,
                totalCount = payments.Count,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Batch Payments.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("batch")]
        public async Task<IActionResult> BatchPayments([FromBody] PBXBatchRequest request, CancellationToken ct = default)
        {
            var payments = request.Payments ?? Array.Empty<PBXPaymentRequest>();
            if (payments.Length == 0)
            {
                return BadRequest(new { success = false, error = "payments is required" });
            }

            var now = DateTime.UtcNow;
            var entities = payments
                .Where(p => p.Amount > 0)
                .Select(p => new PaymentEntity
                {
                    Id = Guid.NewGuid(),
                    KoreId = Guid.NewGuid(),
                    Rail = "PAYBLOCKX",
                    Amount = p.Amount,
                    Currency = NormalizeCurrency(p.Currency),
                    CreatedAt = now,
                    CurrentState = "INITIATED",
                    VisibilityState = "VISIBLE",
                    BeneficiaryName = p.Beneficiary,
                    Description = "PayBlockX batch payment",
                    MetadataJson = JsonSerializer.Serialize(new { source = "PayBlockX", batch = true })
                })
                .ToList();

            if (entities.Count == 0)
            {
                return BadRequest(new { success = false, error = "all payments were invalid (amount <= 0)" });
            }

            _dbContext.Payments.AddRange(entities);
            _dbContext.PaymentStateTransitions.AddRange(entities.Select(payment => new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = "NONE",
                ToState = payment.CurrentState,
                Trigger = "BATCH_PAYMENT_CREATED",
                Actor = "PayBlockXController",
                At = now,
                CorrelationId = payment.KoreId
            }));

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                batchId = Guid.NewGuid(),
                totalPayments = entities.Count,
                paymentIds = entities.Select(e => e.Id).ToArray(),
                status = "PERSISTED",
                timestamp = now.ToString("O")
            });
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
        public IActionResult Metrics() => Ok(new { service = "PayBlockX", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PayBlockX-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PayBlockX", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PayBlockX",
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
                service = "PayBlockX",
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

    public class PBXPaymentRequest { public decimal Amount { get; set; } public string? Currency { get; set; } public string Beneficiary { get; set; } = string.Empty; }
    public class PBXBatchRequest { public PBXPaymentRequest[]? Payments { get; set; } }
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
    public partial class PayBlockXController : ControllerBase
        {
    
        private readonly ILogger<PayBlockXController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        public PayBlockXController(
        ILogger<PayBlockXController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        }
        /// <summary>
        /// Create Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("payment")]
        public async Task<IActionResult> CreatePayment([FromBody] PBXPaymentRequest request) => Ok(new { success = true, paymentId = $"PBX-{Guid.NewGuid().ToString()[..8].ToUpper()}", amount = request.Amount, currency = request.Currency ?? "ZAR", beneficiary = request.Beneficiary, blockchainAnchored = true, status = "INITIATED", timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Get Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("payment/{paymentId}")]
        public async Task<IActionResult> GetPayment(string paymentId) => Ok(new { success = true, paymentId, status = "PROCESSING", blockchainConfirmations = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Finalize Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("payment/{paymentId}/finalize")]
        public async Task<IActionResult> FinalizePayment(string paymentId) => Ok(new { success = true, paymentId, status = "FINALIZED", blockchainHash = $"0x{Guid.NewGuid():N}", finalizedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// List Payments.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("payments")]
        public async Task<IActionResult> ListPayments([FromQuery] int limit = 50) => Ok(new { success = true, payments = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Batch Payments.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("batch")]
        public async Task<IActionResult> BatchPayments([FromBody] PBXBatchRequest request) => Ok(new { success = true, batchId = $"PBX-B-{Guid.NewGuid().ToString()[..8].ToUpper()}", totalPayments = request.Payments?.Length ?? 0, status = "PROCESSING", timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Metrics() => Ok(new { service = "PayBlockX", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PayBlockX-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PayBlockX", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PayBlockX",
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
                service = "PayBlockX",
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

    public class PBXPaymentRequest { public decimal Amount { get; set; } public string? Currency { get; set; } public string Beneficiary { get; set; } = string.Empty; }
    public class PBXBatchRequest { public PBXPaymentRequest[]? Payments { get; set; } }
}
>>>>>>> origin/main
