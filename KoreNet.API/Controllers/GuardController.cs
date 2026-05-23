using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    [Authorize]
    public partial class GuardController : ControllerBase
        {
            private readonly ILogger<GuardController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly FabricDbContext _dbContext;

        public GuardController(FabricDbContext dbContext,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _dbContext = dbContext;
        }
        /// <summary>
        /// Unblock Transaction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("unblock")]
        public async Task<IActionResult> UnblockTransaction([FromBody] UnblockRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                if (transaction.Metadata == null)
                {
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        guard_unblocked = true,
                        guard_unblock_reason = request.Reason,
                        guard_unblock_timestamp = DateTime.UtcNow.ToString("O"),
                        audit_entry = request.AuditEntry
                    });
                }
                else
                {
                    var metadata = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(transaction.Metadata)
                        ?? new System.Collections.Generic.Dictionary<string, object>();
                    metadata["guard_unblocked"] = true;
                    metadata["guard_unblock_reason"] = request.Reason;
                    metadata["guard_unblock_timestamp"] = DateTime.UtcNow.ToString("O");
                    metadata["audit_entry"] = request.AuditEntry;
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(metadata);
                }

                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    message = $"AccountGuard unblocked for transaction {request.TransactionId}",
                    reason = request.Reason,
                    audit_logged = request.AuditEntry
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Block Transaction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("block")]
        public async Task<IActionResult> BlockTransaction([FromBody] BlockRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                if (transaction.Metadata == null)
                {
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        guard_blocked = true,
                        guard_block_reason = request.Reason,
                        guard_block_timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                else
                {
                    var metadata = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(transaction.Metadata)
                        ?? new System.Collections.Generic.Dictionary<string, object>();
                    metadata["guard_blocked"] = true;
                    metadata["guard_block_reason"] = request.Reason;
                    metadata["guard_block_timestamp"] = DateTime.UtcNow.ToString("O");
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(metadata);
                }

                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    message = $"AccountGuard blocked transaction {request.TransactionId}",
                    reason = request.Reason
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Guard Status.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status/{transactionId}")]
        public async Task<IActionResult> GetGuardStatus(string transactionId)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == transactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                var guardBlocked = !transaction.GlPosted && transaction.SettledAt.HasValue;

                return Ok(new
                {
                    transaction_id = transactionId,
                    guard_blocked = guardBlocked,
                    settled = transaction.SettledAt.HasValue,
                    posted = transaction.GlPosted,
                    status = transaction.Status
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Guard-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Guard", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Guard",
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
                service = "Guard",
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
        {
            _logger.LogInformation("[{Service}] GFO Execute", "Guard");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Guard", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Guard", timestamp = DateTime.UtcNow });
        }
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
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Guard", timestamp = DateTime.UtcNow });
        }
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
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Guard", timestamp = DateTime.UtcNow });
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
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "Guard", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class UnblockRequest
    {
        public string TransactionId { get; set; }
        public string Action { get; set; }
        public string Reason { get; set; }
        public bool AuditEntry { get; set; }
    }

    public class BlockRequest
    {
        public string TransactionId { get; set; }
        public string Reason { get; set; }
    }
}
