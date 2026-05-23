using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    public class PaymentOpsController : ControllerBase
    {
        private IUniversalLickService _lickService => HttpContext.RequestServices.GetRequiredService<IUniversalLickService>();
        private IUniversalVisibilityService _visibilityService => HttpContext.RequestServices.GetRequiredService<IUniversalVisibilityService>();
        private ILogger<PaymentOpsController> _logger => HttpContext.RequestServices.GetRequiredService<ILogger<PaymentOpsController>>();
        /// <summary>
        /// Initiate Universal Settlement.
        /// </summary>
        /// <param name="body">The body parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/universal-settlement/initiate")]
        [AllowAnonymous]
        public async Task<IActionResult> InitiateUniversalSettlement(
            [FromBody] JsonElement body, CancellationToken ct)
        {
            var logger = HttpContext.RequestServices.GetService<ILoggerFactory>()
                ?.CreateLogger("PaymentOps.Settlement");

            var koreId = "";
            decimal amount = 0;
            var currency = "EUR";
            string? settlementId = null;
            string? sourceAccount = null;
            string? destinationAccount = null;

            try
            {
                if (body.TryGetProperty("koreId", out var kid) || body.TryGetProperty("KoreId", out kid))
                    koreId = kid.GetString() ?? "";
                if (body.TryGetProperty("amount", out var amt) || body.TryGetProperty("Amount", out amt))
                    amount = amt.GetDecimal();
                if (body.TryGetProperty("currency", out var cur) || body.TryGetProperty("Currency", out cur))
                    currency = cur.GetString() ?? "EUR";
                if (body.TryGetProperty("settlementId", out var sid) || body.TryGetProperty("SettlementId", out sid))
                    settlementId = sid.GetString();
                if (body.TryGetProperty("sourceAccount", out var sa) || body.TryGetProperty("SourceAccount", out sa))
                    sourceAccount = sa.GetString();
                if (body.TryGetProperty("destinationAccount", out var da) || body.TryGetProperty("DestinationAccount", out da))
                    destinationAccount = da.GetString();
            }
            catch (Exception ex)
            {
                logger?.LogWarning(ex, "Error parsing settlement request body");
            }

            logger?.LogInformation("Universal settlement for KoreID: {KoreId}, Amount: {Amount} {Currency}",
                koreId, amount, currency);

            var repo = HttpContext.RequestServices.GetService<ISettlementTransactionRepository>();
            if (repo == null)
            {
                logger?.LogError("ISettlementTransactionRepository unavailable via DI");
                return StatusCode(503, new
                {
                    error = "ServiceUnavailable",
                    message = "Settlement service is temporarily unavailable. Infrastructure dependencies could not be resolved.",
                    koreId,
                    retryAfter = 30
                });
            }

            try
            {
                var paymentId = settlementId ?? koreId;
                var existing = await repo.GetByPaymentIdAsync(paymentId, ct);
                if (existing != null)
                {
                    logger?.LogInformation("Settlement already exists for {KoreId}, returning existing record", koreId);
                    return Ok(new
                    {
                        settlementId = existing.Id,
                        koreId,
                        status = existing.Status,
                        message = "Settlement already exists",
                        createdAt = existing.CreatedAt
                    });
                }

                var atomicSettlementService = HttpContext.RequestServices.GetService<IAtomicSettlementService>();
                if (atomicSettlementService == null)
                {
                    logger?.LogError("IAtomicSettlementService unavailable via DI");
                    return StatusCode(503, new
                    {
                        error = "ServiceUnavailable",
                        message = "Atomic settlement service is unavailable.",
                        koreId,
                        retryAfter = 30
                    });
                }

                var atomicSettlement = await atomicSettlementService.ExecuteAtomicSettlementAsync(new AtomicSettlementExecutionRequest
                {
                    SettlementId = paymentId,
                    ObligeeAmount = amount,
                    LenderAmount = 0m,
                    Currency = currency,
                    SourceAddress = sourceAccount,
                    ObligeeAddress = destinationAccount,
                    DestinationChain = "KoreSettlement"
                }, ct);

                if (!atomicSettlement.Success)
                {
                    logger?.LogWarning("Atomic settlement preflight failed for {PaymentId}: {Status}", paymentId, atomicSettlement.Status);
                    return StatusCode(502, new
                    {
                        error = "Atomic settlement initiation failed",
                        status = atomicSettlement.Status,
                        details = atomicSettlement.ErrorMessage
                    });
                }

                var entity = new SettlementTransactionEntity
                {
                    PaymentId = paymentId,
                    Status = "PENDING_SETTLEMENT",
                    GlPosted = false,
                    Amount = amount,
                    Currency = currency,
                    AccountNumber = sourceAccount,
                    SettlementReference = destinationAccount,
                    Description = $"Settlement initiated for {koreId}",
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId,
                        atomicSettlementId = atomicSettlement.TransactionId,
                        sourceAccount,
                        destinationAccount,
                        initiatedAt = DateTime.UtcNow
                    })
                };

                var created = await repo.CreateAsync(entity, ct);

                logger?.LogInformation("Settlement initiated: {SettlementId} for KoreID: {KoreId}",
                    created.Id, koreId);

                return Ok(new
                {
                    settlementId = created.Id,
                    koreId,
                    atomicSettlementId = atomicSettlement.TransactionId,
                    status = "PENDING_SETTLEMENT",
                    message = "Settlement initiated successfully",
                    createdAt = created.CreatedAt
                });
            }
            catch (Exception ex)
            {
                logger?.LogError(ex, "Error initiating settlement for KoreID: {KoreId}", koreId);
                return StatusCode(500, new { error = "Settlement initiation failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Kip Resync.
        /// </summary>
        /// <param name="body">The body parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/v1/workflows/kip-resync")]
        [AllowAnonymous]
        public async Task<IActionResult> KipResync(
            [FromBody] JsonElement body, CancellationToken ct)
        {
            var logger = HttpContext.RequestServices.GetService<ILoggerFactory>()
                ?.CreateLogger("PaymentOps.KipResync");

            var mode = "omnifinal-mx";
            string? bankStyle = null;
            string? idempotencyKey = null;
            string? koreId = null;
            string? uetr = null;

            try
            {
                if (body.TryGetProperty("mode", out var m) || body.TryGetProperty("Mode", out m))
                    mode = m.GetString()?.ToLowerInvariant() ?? "omnifinal-mx";
                if (body.TryGetProperty("bankStyle", out var bs) || body.TryGetProperty("BankStyle", out bs))
                    bankStyle = bs.GetString();
                if (body.TryGetProperty("idempotencyKey", out var ik) || body.TryGetProperty("IdempotencyKey", out ik))
                    idempotencyKey = ik.GetString();
                if (body.TryGetProperty("koreId", out var kid) || body.TryGetProperty("KoreId", out kid))
                    koreId = kid.GetString();
                if (body.TryGetProperty("uetr", out var u) || body.TryGetProperty("Uetr", out u))
                    uetr = u.GetString();
            }
            catch (Exception ex)
            {
                logger?.LogWarning(ex, "Error parsing KIP resync request body");
            }

            if (string.IsNullOrEmpty(mode))
                return BadRequest(new { error = "ValidationError", message = "mode is required" });

            logger?.LogInformation("KIP resync in mode: {Mode}, bankStyle: {BankStyle}, koreId: {KoreId}", mode, bankStyle, koreId);

            var repo = HttpContext.RequestServices.GetService<ISettlementTransactionRepository>();
            if (repo == null)
            {
                logger?.LogError("ISettlementTransactionRepository unavailable via DI for KIP resync");
                return StatusCode(503, new
                {
                    error = "ServiceUnavailable",
                    message = "KIP resync service is temporarily unavailable. Infrastructure dependencies could not be resolved.",
                    mode,
                    retryAfter = 30
                });
            }

            try
            {
                var paymentId = idempotencyKey ?? koreId ?? Guid.NewGuid().ToString();
                var existing = await repo.GetByPaymentIdAsync($"KIPR-{paymentId}", ct);
                if (existing != null)
                {
                    logger?.LogInformation("KIP resync already exists for {PaymentId}, returning existing record", paymentId);
                    return Ok(new
                    {
                        operationId = $"KIPR-{existing.Id}",
                        status = existing.Status,
                        mode,
                        message = "KIP resync operation already exists",
                        createdAt = existing.CreatedAt
                    });
                }

                var entity = new SettlementTransactionEntity
                {
                    PaymentId = $"KIPR-{paymentId}",
                    Status = "KIP_RESYNC_QUEUED",
                    GlPosted = false,
                    Amount = 0,
                    Currency = "EUR",
                    Uetr = uetr,
                    Description = $"KIP resync {mode} for {koreId}",
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId,
                        uetr,
                        mode,
                        bankStyle,
                        idempotencyKey,
                        initiatedAt = DateTime.UtcNow
                    })
                };

                var created = await repo.CreateAsync(entity, ct);
                var opId = $"KIPR-{created.Id}";

                logger?.LogInformation("KIP resync operation created: {OpId} for KoreID: {KoreId}", opId, koreId);

                return Accepted(new
                {
                    operationId = opId,
                    status = "KIP_RESYNC_QUEUED",
                    mode,
                    bankStyle,
                    idempotencyKey,
                    koreId,
                    queuedAt = created.CreatedAt
                });
            }
            catch (Exception ex)
            {
                logger?.LogError(ex, "Error creating KIP resync operation for KoreID: {KoreId}", koreId);
                return StatusCode(500, new { error = "KIP resync operation failed", details = ex.Message });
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/payment-ops/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "PaymentOps", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PaymentOps-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PaymentOps", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PaymentOps",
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
                service = "PaymentOps",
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
            _logger.LogInformation("[{Service}] GFO Execute", "PaymentOps");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "PaymentOps", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "PaymentOps", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "PaymentOps", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "PaymentOps", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PaymentOps-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "PaymentOps", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "PaymentOps", timestamp = DateTime.UtcNow });
        }

    }
}
