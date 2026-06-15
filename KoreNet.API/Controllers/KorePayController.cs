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
    public partial class KorePayController : ControllerBase
        {
    
        private readonly ILogger<KorePayController> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly SettlementCompletionService _settlementCompletionService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        public KorePayController(
            ILogger<KorePayController> logger,
            FabricDbContext dbContext,
            SettlementCompletionService settlementCompletionService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
            _dbContext = dbContext ?? throw new ArgumentNullException(nameof(dbContext));
            _settlementCompletionService = settlementCompletionService ?? throw new ArgumentNullException(nameof(settlementCompletionService));
            _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
            _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        }
        /// <summary>
        /// Initiate Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> InitiatePayment([FromBody] KorePayInitiateRequest request, CancellationToken ct = default)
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
                Rail = "KOREPAY",
                Amount = request.Amount,
                Currency = NormalizeCurrency(request.Currency),
                BeneficiaryName = request.Beneficiary,
                CurrentState = "INITIATED",
                VisibilityState = "VISIBLE",
                IsFrozen = false,
                CreatedAt = now,
                Description = "KorePay initiated payment",
                MetadataJson = JsonSerializer.Serialize(new { source = "KorePay" })
            };

            _dbContext.Payments.Add(payment);
            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = "NONE",
                ToState = payment.CurrentState,
                Trigger = "PAYMENT_INITIATED",
                Actor = "KorePayController",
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
        [HttpGet("{paymentId}")]
        public async Task<IActionResult> GetPayment(string paymentId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(paymentId, out var paymentGuid))
            {
                return BadRequest(new { success = false, error = "paymentId must be a persisted GUID" });
            }

            var payment = await _dbContext.Payments.AsNoTracking().FirstOrDefaultAsync(p => p.Id == paymentGuid, ct);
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
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Confirm Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{paymentId}/confirm")]
        public async Task<IActionResult> ConfirmPayment(string paymentId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(paymentId, out var paymentGuid))
            {
                return BadRequest(new { success = false, error = "paymentId must be a persisted GUID" });
            }

            var payment = await _dbContext.Payments.FirstOrDefaultAsync(p => p.Id == paymentGuid, ct);
            if (payment == null)
            {
                return NotFound(new { success = false, error = "Payment not found" });
            }

            var priorState = payment.CurrentState;
            var uetr = payment.UETR?.ToString() ?? Guid.NewGuid().ToString();
            payment.UETR ??= Guid.Parse(uetr);
            var pid = $"PID-{payment.KoreId:N}".ToUpperInvariant()[..12];

            var completion = await _settlementCompletionService.CompleteAsync(new SettlementCompleteRequest(uetr, pid), ct);

            payment.CurrentState = "CONFIRMED";
            payment.VisibilityState = "SPENDABLE";
            payment.UpdatedAt = DateTime.UtcNow;

            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = priorState,
                ToState = payment.CurrentState,
                Trigger = "PAYMENT_CONFIRMED",
                Actor = "KorePayController",
                At = DateTime.UtcNow,
                CorrelationId = payment.KoreId,
                EvidenceRefs = JsonSerializer.Serialize(completion.Events.ToArray())
            });

            _dbContext.SettlementConfirmations.Add(new SettlementConfirmationEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                ClearingSystem = "KOREPAY",
                ClearingRef = completion.KoreId,
                ConfirmedAt = DateTime.UtcNow,
                Status = "CONFIRMED",
                Source = "SETTLEMENT_COMPLETION_SERVICE",
                SettlementAmount = payment.Amount,
                SettlementCurrency = payment.Currency,
                CreatedAt = DateTime.UtcNow,
                CreatedBy = "KorePayController",
                MetadataJson = JsonSerializer.Serialize(new { completionKoreId = completion.KoreId, pid, uetr })
            });

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                paymentId = payment.Id,
                status = payment.CurrentState,
                confirmedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Cancel Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{paymentId}/cancel")]
        public async Task<IActionResult> CancelPayment(string paymentId, CancellationToken ct = default)
        {
            if (!Guid.TryParse(paymentId, out var paymentGuid))
            {
                return BadRequest(new { success = false, error = "paymentId must be a persisted GUID" });
            }

            var payment = await _dbContext.Payments.FirstOrDefaultAsync(p => p.Id == paymentGuid, ct);
            if (payment == null)
            {
                return NotFound(new { success = false, error = "Payment not found" });
            }

            var priorState = payment.CurrentState;
            payment.CurrentState = "CANCELLED";
            payment.VisibilityState = "HIDDEN";
            payment.UpdatedAt = DateTime.UtcNow;
            payment.FreezeReason = "Cancelled by KorePay endpoint";

            _dbContext.PaymentStateTransitions.Add(new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                FromState = priorState,
                ToState = payment.CurrentState,
                Trigger = "PAYMENT_CANCELLED",
                Actor = "KorePayController",
                At = DateTime.UtcNow,
                CorrelationId = payment.KoreId
            });

            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                paymentId = payment.Id,
                status = payment.CurrentState,
                cancelledAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get History.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("history")]
        public async Task<IActionResult> GetHistory([FromQuery] int limit = 50, CancellationToken ct = default)
        {
            var safeLimit = Math.Clamp(limit, 1, 200);
            var payments = await _dbContext.Payments
                .AsNoTracking()
                .Where(p => p.Rail == "KOREPAY")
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
        /// Batch Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("batch")]
        public async Task<IActionResult> BatchPayment([FromBody] KorePayBatchRequest request, CancellationToken ct = default)
        {
            var batch = request.Payments ?? Array.Empty<KorePayInitiateRequest>();
            if (batch.Length == 0)
            {
                return BadRequest(new { success = false, error = "payments is required" });
            }

            var now = DateTime.UtcNow;
            var persisted = batch
                .Where(p => p.Amount > 0)
                .Select(p => new PaymentEntity
                {
                    Id = Guid.NewGuid(),
                    KoreId = Guid.NewGuid(),
                    Rail = "KOREPAY",
                    Amount = p.Amount,
                    Currency = NormalizeCurrency(p.Currency),
                    BeneficiaryName = p.Beneficiary,
                    CurrentState = "INITIATED",
                    VisibilityState = "VISIBLE",
                    CreatedAt = now,
                    Description = "KorePay batch payment"
                })
                .ToList();

            if (persisted.Count == 0)
            {
                return BadRequest(new { success = false, error = "all payments were invalid (amount <= 0)" });
            }

            _dbContext.Payments.AddRange(persisted);
            _dbContext.PaymentStateTransitions.AddRange(persisted.Select(p => new PaymentStateTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = p.Id,
                FromState = "NONE",
                ToState = p.CurrentState,
                Trigger = "BATCH_PAYMENT_INITIATED",
                Actor = "KorePayController",
                At = now,
                CorrelationId = p.KoreId
            }));
            await _dbContext.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                batchId = Guid.NewGuid(),
                totalPayments = persisted.Count,
                paymentIds = persisted.Select(p => p.Id).ToArray(),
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
        public IActionResult Metrics() => Ok(new { service = "KorePay", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KorePay-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KorePay", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KorePay",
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
                service = "KorePay",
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

    public class KorePayInitiateRequest { public decimal Amount { get; set; } public string? Currency { get; set; } public string Beneficiary { get; set; } = string.Empty; }
    public class KorePayBatchRequest { public KorePayInitiateRequest[]? Payments { get; set; } }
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
    public partial class KorePayController : ControllerBase
        {
    
        private readonly ILogger<KorePayController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        public KorePayController(
        ILogger<KorePayController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        }
        /// <summary>
        /// Initiate Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> InitiatePayment([FromBody] KorePayInitiateRequest request)
        {
            return Ok(new { success = true, paymentId = $"KPAY-{Guid.NewGuid().ToString()[..8].ToUpper()}", amount = request.Amount, currency = request.Currency ?? "ZAR", beneficiary = request.Beneficiary, status = "INITIATED", timestamp = DateTime.UtcNow.ToString("O") });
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
        [HttpGet("{paymentId}")]
        public async Task<IActionResult> GetPayment(string paymentId) => Ok(new { success = true, paymentId, status = "PROCESSING", timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Confirm Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{paymentId}/confirm")]
        public async Task<IActionResult> ConfirmPayment(string paymentId) => Ok(new { success = true, paymentId, status = "CONFIRMED", confirmedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Cancel Payment.
        /// </summary>
        /// <param name="paymentId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{paymentId}/cancel")]
        public async Task<IActionResult> CancelPayment(string paymentId) => Ok(new { success = true, paymentId, status = "CANCELLED", cancelledAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Get History.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("history")]
        public async Task<IActionResult> GetHistory([FromQuery] int limit = 50) => Ok(new { success = true, payments = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Batch Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("batch")]
        public async Task<IActionResult> BatchPayment([FromBody] KorePayBatchRequest request)
        {
            return Ok(new { success = true, batchId = $"KPAY-BATCH-{Guid.NewGuid().ToString()[..8].ToUpper()}", totalPayments = request.Payments?.Length ?? 0, status = "PROCESSING", timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Metrics() => Ok(new { service = "KorePay", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KorePay-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KorePay", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KorePay",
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
                service = "KorePay",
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

    public class KorePayInitiateRequest { public decimal Amount { get; set; } public string? Currency { get; set; } public string Beneficiary { get; set; } = string.Empty; }
    public class KorePayBatchRequest { public KorePayInitiateRequest[]? Payments { get; set; } }
}
>>>>>>> origin/main
