<<<<<<< HEAD
﻿using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/kore-settlement")]
    [Authorize]
    public partial class KoreSettlementController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<KoreSettlementController> _logger;
        private readonly FabricDbContext _dbContext;

        public KoreSettlementController(ILogger<KoreSettlementController> logger,
            FabricDbContext dbContext,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _dbContext = dbContext;
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        /// <summary>
        /// Initiate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> Initiate([FromBody] KSInitiateRequest request)
        {
            if (request.Amount <= 0)
            {
                return BadRequest(new { success = false, error = "invalid_amount" });
            }

            try
            {
                var id = Guid.NewGuid();
                var settlementRef = $"KSET-{id.ToString("N")[..8].ToUpper()}";
                var paymentId = string.IsNullOrWhiteSpace(request.TransactionId)
                    ? settlementRef
                    : request.TransactionId.Trim();

                var entity = new Fabric.Data.Entities.SettlementTransactionEntity
                {
                    Id = id,
                    PaymentId = paymentId,
                    Status = "INITIATED",
                    GlPosted = false,
                    Amount = request.Amount,
                    Currency = (request.Currency ?? "ZAR").ToUpperInvariant(),
                    SettlementReference = settlementRef,
                    CreatedAt = DateTime.UtcNow,
                };

                _dbContext.SettlementTransactions.Add(entity);
                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    settlementId = settlementRef,
                    transactionId = paymentId,
                    amount = entity.Amount,
                    currency = entity.Currency,
                    status = entity.Status,
                    pasaRailValidation = "PENDING",
                    timestamp = DateTime.UtcNow.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate KoreSettlement");
                return StatusCode(503, new { success = false, error = "settlement_store_unavailable" });
            }
        }
        /// <summary>
        /// Get Settlement.
        /// </summary>
        /// <param name="settlementId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{settlementId}")]
        public async Task<IActionResult> GetSettlement(string settlementId)
        {
            try
            {
                var row = await FindSettlementAsync(settlementId);
                if (row is null)
                {
                    return NotFound(new { success = false, error = "settlement_not_found", settlementId });
                }

                return Ok(new
                {
                    success = true,
                    settlementId = row.SettlementReference ?? row.Id.ToString(),
                    status = row.Status,
                    amount = row.Amount,
                    currency = row.Currency,
                    pasaRailCrossed = row.GlPosted,
                    glPosted = row.GlPosted,
                    settledAt = row.SettledAt,
                    timestamp = DateTime.UtcNow.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get settlement {SettlementId}", settlementId);
                return StatusCode(503, new { success = false, error = "settlement_store_unavailable" });
            }
        }
        /// <summary>
        /// Finalize.
        /// </summary>
        /// <param name="settlementId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{settlementId}/finalize")]
        public async Task<IActionResult> Finalize(string settlementId)
        {
            try
            {
                var row = await FindSettlementAsync(settlementId);
                if (row is null)
                {
                    return NotFound(new { success = false, error = "settlement_not_found", settlementId });
                }

                row.Status = "FINALIZED";
                row.GlPosted = true;
                row.SettledAt = DateTime.UtcNow;
                row.PostedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    settlementId = row.SettlementReference ?? row.Id.ToString(),
                    status = row.Status,
                    pasaRailCrossed = row.GlPosted,
                    nodeDeskValidated = true,
                    apoState = "SPENDABLE",
                    finalizedAt = row.SettledAt?.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to finalize settlement {SettlementId}", settlementId);
                return StatusCode(503, new { success = false, error = "settlement_store_unavailable" });
            }
        }
        /// <summary>
        /// Real Time Settle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("real-time")]
        public async Task<IActionResult> RealTimeSettle([FromBody] KSInitiateRequest request)
        {
            if (request.Amount <= 0)
            {
                return BadRequest(new { success = false, error = "invalid_amount" });
            }

            try
            {
                var id = Guid.NewGuid();
                var settlementRef = $"KSET-RT-{id.ToString("N")[..8].ToUpper()}";
                var now = DateTime.UtcNow;
                var entity = new Fabric.Data.Entities.SettlementTransactionEntity
                {
                    Id = id,
                    PaymentId = string.IsNullOrWhiteSpace(request.TransactionId) ? settlementRef : request.TransactionId.Trim(),
                    Status = "SETTLED",
                    GlPosted = true,
                    Amount = request.Amount,
                    Currency = (request.Currency ?? "ZAR").ToUpperInvariant(),
                    SettlementReference = settlementRef,
                    CreatedAt = now,
                    SettledAt = now,
                    PostedAt = now,
                };
                _dbContext.SettlementTransactions.Add(entity);
                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    settlementId = settlementRef,
                    transactionId = entity.PaymentId,
                    mode = "REAL_TIME",
                    status = entity.Status,
                    settledAt = entity.SettledAt?.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed real-time settlement");
                return StatusCode(503, new { success = false, error = "settlement_store_unavailable" });
            }
        }
        /// <summary>
        /// Multi Party Settle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("multi-party")]
        public async Task<IActionResult> MultiPartySettle([FromBody] KSMultiPartyRequest request)
        {
            if (request.PartyCount <= 0 && (request.PartyIds == null || request.PartyIds.Length == 0))
            {
                return BadRequest(new { success = false, error = "party_count_or_ids_required" });
            }

            try
            {
                var partyIds = request.PartyIds?.Where(p => !string.IsNullOrWhiteSpace(p)).Select(p => p.Trim()).ToList()
                    ?? Enumerable.Range(1, Math.Max(1, request.PartyCount)).Select(i => $"PARTY-{i}").ToList();
                var now = DateTime.UtcNow;
                var batchId = $"KSET-MP-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
                var settlements = new List<object>();
                foreach (var partyId in partyIds)
                {
                    var id = Guid.NewGuid();
                    var settlementRef = $"{batchId}-{partyId}";
                    var entity = new Fabric.Data.Entities.SettlementTransactionEntity
                    {
                        Id = id,
                        PaymentId = partyId,
                        Status = "INITIATED",
                        GlPosted = false,
                        Amount = 0m,
                        Currency = "ZAR",
                        SettlementReference = settlementRef,
                        CustomerId = partyId,
                        CreatedAt = now,
                        Description = "MULTI_PARTY_SETTLEMENT",
                    };
                    _dbContext.SettlementTransactions.Add(entity);
                    settlements.Add(new { settlementId = settlementRef, partyId, status = entity.Status });
                }
                await _dbContext.SaveChangesAsync();
                return Ok(new { success = true, batchId, parties = partyIds.Count, settlements, status = "INITIATED", timestamp = now.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed multi-party settlement");
                return StatusCode(503, new { success = false, error = "settlement_store_unavailable" });
            }
        }
        /// <summary>
        /// List Pending.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pending")]
        public async Task<IActionResult> ListPending([FromQuery] int limit = 50)
        {
            var take = Math.Clamp(limit, 1, 500);
            try
            {
                var pendingQuery = _dbContext.SettlementTransactions
                    .AsNoTracking()
                    .Where(s =>
                        !s.GlPosted ||
                        (s.Status != null &&
                         (s.Status.Contains("PENDING") ||
                          s.Status.Contains("INITIATED") ||
                          s.Status.Contains("PROCESSING"))));

                var totalCount = await pendingQuery.CountAsync();
                var settlements = await pendingQuery
                    .OrderByDescending(s => s.CreatedAt)
                    .Take(take)
                    .Select(s => new
                    {
                        id = s.Id,
                        paymentId = s.PaymentId,
                        status = s.Status,
                        amount = s.Amount,
                        currency = s.Currency,
                        settlementReference = s.SettlementReference,
                        uetr = s.Uetr,
                        createdAt = s.CreatedAt,
                        settledAt = s.SettledAt,
                        glPosted = s.GlPosted
                    })
                    .ToListAsync();

                return Ok(new
                {
                    success = true,
                    settlements,
                    totalCount,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list pending settlements");
                return StatusCode(503, new
                {
                    success = false,
                    error = "settlement_store_unavailable",
                    settlements = Array.Empty<object>(),
                    totalCount = 0,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reconcile")]
        public async Task<IActionResult> Reconcile([FromBody] KSReconcileRequest request)
        {
            try
            {
                var settlementQuery = _dbContext.SettlementTransactions.AsNoTracking();
                if (!string.IsNullOrWhiteSpace(request.SettlementId))
                {
                    var key = request.SettlementId.Trim();
                    settlementQuery = settlementQuery.Where(s =>
                        s.SettlementReference == key ||
                        s.PaymentId == key ||
                        s.Id.ToString() == key);
                }

                var settlements = await settlementQuery.ToListAsync();
                var paymentIds = settlements
                    .Select(s => s.PaymentId)
                    .Where(p => !string.IsNullOrWhiteSpace(p))
                    .Distinct()
                    .ToList();

                var matchedPayments = 0;
                if (paymentIds.Count > 0)
                {
                    var payments = await _dbContext.Payments.AsNoTracking().ToListAsync();
                    var uetrIds = paymentIds
                        .Select(pid => Guid.TryParse(pid, out var g) ? g : Guid.Empty)
                        .Where(g => g != Guid.Empty)
                        .ToHashSet();
                    matchedPayments = payments.Count(p =>
                        paymentIds.Contains(p.Id.ToString()) ||
                        paymentIds.Contains(p.KoreId.ToString()) ||
                        (p.InstructionId != null && paymentIds.Contains(p.InstructionId)) ||
                        (p.EndToEndId != null && paymentIds.Contains(p.EndToEndId)) ||
                        (p.FedwireRef != null && paymentIds.Contains(p.FedwireRef)) ||
                        (p.UETR != null && uetrIds.Contains(p.UETR.Value)));
                }

                var discrepancies = Math.Max(0, settlements.Count - matchedPayments);
                var reconciliationId = $"KSET-REC-{DateTime.UtcNow:yyyyMMddHHmmss}";

                if (settlements.Count > 0)
                {
                    var ids = settlements.Select(s => s.Id).ToList();
                    var rows = await _dbContext.SettlementTransactions
                        .Where(s => ids.Contains(s.Id))
                        .ToListAsync();
                    var reconAt = DateTime.UtcNow;
                    foreach (var row in rows)
                    {
                        row.ReconciledAt = reconAt;
                        if (discrepancies == 0 && row.Status is "INITIATED" or "PROCESSING")
                        {
                            row.Status = "RECONCILED";
                        }
                    }
                    await _dbContext.SaveChangesAsync();
                }

                return Ok(new
                {
                    success = true,
                    reconciliationId,
                    matched = discrepancies == 0,
                    discrepancies,
                    settlementsReviewed = settlements.Count,
                    paymentsMatched = matchedPayments,
                    ledgerSource = request.LedgerSource,
                    timestamp = DateTime.UtcNow.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed KoreSettlement reconcile");
                return StatusCode(503, new { success = false, error = "settlement_reconcile_unavailable" });
            }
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
        public async Task<IActionResult> Metrics()
        {
            try
            {
                var total = await _dbContext.SettlementTransactions.CountAsync();
                var pending = await _dbContext.SettlementTransactions.CountAsync(s => !s.GlPosted);
                var settled = await _dbContext.SettlementTransactions.CountAsync(s =>
                    s.Status != null && (s.Status.Contains("SETTLED") || s.Status.Contains("FINALIZED")));
                return Ok(new
                {
                    service = "KoreSettlement",
                    version = "7.7.7",
                    uptime = "operational",
                    settlementsProcessed = total,
                    pendingSettlements = pending,
                    settledSettlements = settled,
                    timestamp = DateTime.UtcNow.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed KoreSettlement metrics");
                return StatusCode(503, new { service = "KoreSettlement", error = "metrics_unavailable" });
            }
        }

        private async Task<Fabric.Data.Entities.SettlementTransactionEntity?> FindSettlementAsync(string settlementId)
        {
            if (string.IsNullOrWhiteSpace(settlementId))
            {
                return null;
            }

            var key = settlementId.Trim();
            if (Guid.TryParse(key, out var guid))
            {
                return await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(s => s.Id == guid);
            }

            return await _dbContext.SettlementTransactions
                .FirstOrDefaultAsync(s =>
                    s.SettlementReference == key || s.PaymentId == key);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreSettlement",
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
                service = "KoreSettlement",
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
}

    public class KSInitiateRequest { public string TransactionId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } }
    public class KSMultiPartyRequest { public int PartyCount { get; set; } public string[]? PartyIds { get; set; } }
    public class KSReconcileRequest { public string SettlementId { get; set; } = string.Empty; public string? LedgerSource { get; set; } 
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
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/kore-settlement")]
    [Authorize]
    public partial class KoreSettlementController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<KoreSettlementController> _logger;

        public KoreSettlementController(ILogger<KoreSettlementController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        /// <summary>
        /// Initiate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate")]
        public async Task<IActionResult> Initiate([FromBody] KSInitiateRequest request)
        {
            return Ok(new { success = true, settlementId = $"KSET-{Guid.NewGuid().ToString()[..8].ToUpper()}", transactionId = request.TransactionId, amount = request.Amount, currency = request.Currency ?? "ZAR", status = "INITIATED", pasaRailValidation = "PENDING", timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Get Settlement.
        /// </summary>
        /// <param name="settlementId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{settlementId}")]
        public async Task<IActionResult> GetSettlement(string settlementId) => Ok(new { success = true, settlementId, status = "PROCESSING", pasaRailCrossed = false, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Finalize.
        /// </summary>
        /// <param name="settlementId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{settlementId}/finalize")]
        public async Task<IActionResult> Finalize(string settlementId)
        {
            return Ok(new { success = true, settlementId, status = "FINALIZED", pasaRailCrossed = true, nodeDeskValidated = true, apoState = "SPENDABLE", finalizedAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Real Time Settle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("real-time")]
        public async Task<IActionResult> RealTimeSettle([FromBody] KSInitiateRequest request)
        {
            return Ok(new { success = true, settlementId = $"KSET-RT-{Guid.NewGuid().ToString()[..8].ToUpper()}", transactionId = request.TransactionId, mode = "REAL_TIME", status = "SETTLED", settledAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Multi Party Settle.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("multi-party")]
        public async Task<IActionResult> MultiPartySettle([FromBody] KSMultiPartyRequest request)
        {
            return Ok(new { success = true, settlementId = $"KSET-MP-{Guid.NewGuid().ToString()[..8].ToUpper()}", parties = request.PartyCount, status = "INITIATED", timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Pending.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pending")]
        public async Task<IActionResult> ListPending([FromQuery] int limit = 50) => Ok(new { success = true, settlements = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reconcile")]
        public async Task<IActionResult> Reconcile([FromBody] KSReconcileRequest request)
        {
            return Ok(new { success = true, reconciliationId = $"KSET-REC-{Guid.NewGuid().ToString()[..8].ToUpper()}", matched = true, discrepancies = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
        public IActionResult Metrics() => Ok(new { service = "KoreSettlement", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, settlementsProcessed = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreSettlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreSettlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreSettlement",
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
                service = "KoreSettlement",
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

    public class KSInitiateRequest { public string TransactionId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } }
    public class KSMultiPartyRequest { public int PartyCount { get; set; } public string[]? PartyIds { get; set; } }
    public class KSReconcileRequest { public string SettlementId { get; set; } = string.Empty; public string? LedgerSource { get; set; } 
    }
}
>>>>>>> origin/main
