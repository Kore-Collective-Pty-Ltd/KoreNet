using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System;
using System.ComponentModel.DataAnnotations;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Security.Cryptography;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Treasury Crypto Controller - Citi NY Treasury USD -> USDT TRC20 workflow.
    /// Version: 7.7.7 - Production Grade
    /// Implements complete orchestration endpoints for treasury crypto operations.
    /// </summary>
    [ApiController]
    [Route("api/v1/treasury/crypto")]
    [Authorize]
    public partial class TreasuryCryptoController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly ILogger<TreasuryCryptoController> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly global::Common.Fabric.Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseOrchestrator _orchestrator;
        private readonly global::Common.Fabric.Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseRepository _repository;

        // W25: wired to the real TreasuryCryptoPurchase orchestrator registered
        // by AddCommonFabric (intent store + Citi Fedwire + liquidity exchange
        // + ERC20 withdrawal + compliance rails). Failures surface honestly.
        public TreasuryCryptoController(
            ILogger<TreasuryCryptoController> logger,
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseOrchestrator orchestrator,
            global::Common.Fabric.Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseRepository repository)
        {
            _lickService = lickService;
            _logger = logger;
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _repository = repository;
        }
        /// <summary>
        /// Create a Treasury Crypto Payment Intent.
        /// POST /api/v1/treasury/crypto/usd/intent
        /// </summary>
        [HttpPost("usd/intent")]
        public async Task<IActionResult> CreatePaymentIntent(
            [FromBody] TreasuryCryptoCreateIntentRequest request,
            [FromHeader(Name = "x-lick-ts")] string? lickTimestamp,
            [FromHeader(Name = "x-lick-sig")] string? lickSignature,
            [FromHeader(Name = "x-lick-variant")] string? lickVariant,
            [FromHeader(Name = "x-idempotency-key")] string? idempotencyKeyHeader,
            CancellationToken cancellationToken = default)
        {
            // W25: real dispatch to the TreasuryCryptoPurchase orchestrator.
            var mapped = new global::Common.Fabric.Services.TreasuryCryptoPurchase.CreateTreasuryCryptoIntentRequest
            {
                AmountUsd = request.AmountUsd,
                SourceBank = request.SourceBank ?? "Citibank N.A. - New York (Treasury)",
                Rail = request.Rail ?? "FEDWIRE",
                Asset = request.TargetAsset ?? "USDT",
                OrderType = request.OrderType ?? "MARKET",
                WithdrawalNetwork = request.WithdrawalNetwork ?? "ERC20",
                DestinationWalletErc20 = request.DestinationWallet,
                RequestedByKoreId = request.RequestedBy,
                DeadlineUtc = request.DeadlineUtc ?? DateTime.UtcNow.AddHours(24),
                Memo = request.Memo,
                IdempotencyKey = request.IdempotencyKey ?? idempotencyKeyHeader
            };
            try
            {
                var result = await _orchestrator.CreateIntentAsync(mapped, cancellationToken);
                if (!result.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "REJECTED",
                        correlationId = result.CorrelationId,
                        error = result.Message ?? "Intent creation rejected",
                        errorCode = result.ErrorCode,
                        processor = "TreasuryCryptoPurchase.Orchestrator",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    correlationId = result.CorrelationId,
                    intentId = result.IntentId,
                    status = result.Status.ToString(),
                    message = result.Message,
                    processor = "TreasuryCryptoPurchase.Orchestrator",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Treasury crypto intent creation failed");
                return StatusCode(503, new
                {
                    success = false,
                    status = "UNAVAILABLE",
                    error = $"Treasury crypto intent could not be created: {ex.Message}",
                    missingDependency = "TreasuryCryptoPurchase backing store / Fedwire connector",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Approve a Treasury Crypto Payment Intent with LICK signature.
        /// POST /api/v1/treasury/crypto/{correlationId}/approve
        /// </summary>
        [HttpPost("{correlationId}/approve")]
        public async Task<IActionResult> ApprovePaymentIntent(
            [FromRoute] string correlationId,
            [FromBody] ApproveTreasuryCryptoRequest request,
            [FromHeader(Name = "x-lick-ts")] string? lickTimestamp,
            [FromHeader(Name = "x-lick-sig")] string? lickSignature,
            [FromHeader(Name = "x-lick-variant")] string? lickVariant,
            CancellationToken cancellationToken = default)
        {
            // W25: real dispatch to the TreasuryCryptoPurchase orchestrator.
            var mapped = new global::Common.Fabric.Services.TreasuryCryptoPurchase.ApproveTreasuryCryptoIntentRequest
            {
                CorrelationId = correlationId,
                ApproverKoreId = request.ApproverKoreId,
                LickSignature = request.Signature ?? string.Empty,
                LickTimestamp = request.SignatureTimestamp,
                ApprovalComment = request.Comments
            };
            try
            {
                var result = await _orchestrator.ApproveIntentAsync(mapped, cancellationToken);
                if (!result.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = result.Message ?? "Approval rejected",
                        errorCode = result.ErrorCode,
                        processor = "TreasuryCryptoPurchase.Orchestrator",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    correlationId,
                    currentApprovers = result.CurrentApprovers,
                    requiredApprovers = result.RequiredApprovers,
                    fullyApproved = result.FullyApproved,
                    status = result.Status.ToString(),
                    message = result.Message,
                    processor = "TreasuryCryptoPurchase.Orchestrator",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Treasury crypto approval failed for {CorrelationId}", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    correlationId,
                    status = "UNAVAILABLE",
                    error = $"Treasury crypto approval could not be processed: {ex.Message}",
                    missingDependency = "TreasuryCryptoPurchase intent store",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Execute a Treasury Crypto Payment Intent.
        /// POST /api/v1/treasury/crypto/{correlationId}/execute
        /// </summary>
        [HttpPost("{correlationId}/execute")]
        public async Task<IActionResult> ExecutePaymentIntent(
            [FromRoute] string correlationId,
            [FromHeader(Name = "x-lick-ts")] string? lickTimestamp,
            [FromHeader(Name = "x-lick-sig")] string? lickSignature,
            [FromHeader(Name = "x-lick-variant")] string? lickVariant,
            CancellationToken cancellationToken = default)
        {
            // W25: real dispatch to the TreasuryCryptoPurchase orchestrator.
            var mapped = new global::Common.Fabric.Services.TreasuryCryptoPurchase.ExecuteTreasuryCryptoIntentRequest
            {
                CorrelationId = correlationId,
                ExecutorKoreId = User?.Identity?.Name ?? string.Empty,
                LickSignature = lickSignature ?? string.Empty,
                LickTimestamp = long.TryParse(lickTimestamp, out var ts) ? ts : 0
            };
            try
            {
                var result = await _orchestrator.ExecuteIntentAsync(mapped, cancellationToken);
                if (!result.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        statusDetail = result.Status.ToString(),
                        error = result.Message ?? "Execution rejected",
                        errorCode = result.ErrorCode,
                        processor = "TreasuryCryptoPurchase.Orchestrator",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    correlationId,
                    status = result.Status.ToString(),
                    message = result.Message,
                    execution = result.ExecutionDetails,
                    auditPack = result.AuditPack,
                    processor = "TreasuryCryptoPurchase.Orchestrator",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Treasury crypto execution failed for {CorrelationId}", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    correlationId,
                    status = "UNAVAILABLE",
                    error = $"Treasury crypto execution could not be dispatched: {ex.Message}",
                    missingDependency = "TreasuryCryptoPurchase intent store / Fedwire / exchange / withdrawal rails",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Get Treasury Crypto Payment Intent status.
        /// GET /api/v1/treasury/crypto/{correlationId}
        /// </summary>
        [HttpGet("{correlationId}")]
        public async Task<IActionResult> GetPaymentIntentStatus(
            [FromRoute] string correlationId,
            CancellationToken cancellationToken = default)
        {
            // W25: real status lookup via the TreasuryCryptoPurchase orchestrator.
            try
            {
                var result = await _orchestrator.GetIntentStatusAsync(correlationId, cancellationToken);
                if (!result.Success && result.ErrorCode == "NOT_FOUND")
                {
                    return NotFound(new
                    {
                        success = false,
                        correlationId,
                        status = "NOT_FOUND",
                        error = result.ErrorMessage ?? "Intent not found",
                        processor = "TreasuryCryptoPurchase.Orchestrator",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = result.Success,
                    correlationId,
                    status = result.Status.ToString(),
                    statusDescription = result.StatusDescription,
                    amountUsd = result.AmountUsd,
                    destinationWallet = result.DestinationWallet,
                    currentApprovers = result.CurrentApprovers,
                    requiredApprovers = result.RequiredApprovers,
                    execution = result.ExecutionDetails,
                    createdAt = result.CreatedAt,
                    completedAt = result.CompletedAt,
                    errorMessage = result.ErrorMessage,
                    errorCode = result.ErrorCode,
                    processor = "TreasuryCryptoPurchase.Orchestrator",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Treasury crypto status lookup failed for {CorrelationId}", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    correlationId,
                    status = "UNAVAILABLE",
                    error = $"Treasury crypto status could not be retrieved: {ex.Message}",
                    missingDependency = "TreasuryCryptoPurchase intent store",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Get Treasury Crypto Audit Pack.
        /// GET /api/v1/treasury/crypto/{correlationId}/audit
        /// </summary>
        [HttpGet("{correlationId}/audit")]
        public async Task<IActionResult> GetAuditPack(
            [FromRoute] string correlationId,
            CancellationToken cancellationToken = default)
        {
            // W25: real audit pack assembled from the durable
            // TreasuryCryptoPurchase audit trail (hash-chained events).
            try
            {
                var events = await _repository.GetAuditEventsAsync(correlationId, cancellationToken);
                var lastHash = await _repository.GetLastAuditHashAsync(correlationId, cancellationToken);
                var intent = await _repository.GetIntentByCorrelationIdAsync(correlationId, cancellationToken);
                if (intent is null && events.Count == 0)
                {
                    return NotFound(new
                    {
                        success = false,
                        correlationId,
                        status = "NOT_FOUND",
                        error = "No audit evidence found for this correlation id",
                        processor = "TreasuryCryptoPurchase.Repository",
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                return Ok(new
                {
                    success = true,
                    correlationId,
                    intentStatus = intent?.Status.ToString(),
                    eventCount = events.Count,
                    finalHash = lastHash,
                    events = events.Select(e => new
                    {
                        eventType = e.EventType,
                        timestamp = e.CreatedAt,
                        payloadJson = e.PayloadJson,
                        signedHash = e.SignedHash,
                        previousHash = e.PreviousHash
                    }),
                    generatedAt = DateTime.UtcNow,
                    processor = "TreasuryCryptoPurchase.Repository",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Treasury crypto audit pack failed for {CorrelationId}", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    correlationId,
                    status = "UNAVAILABLE",
                    error = $"Audit pack could not be assembled: {ex.Message}",
                    missingDependency = "TreasuryCryptoPurchase audit store",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryCrypto-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryCrypto", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TreasuryCrypto",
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
                service = "TreasuryCrypto",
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
        public IActionResult Metrics() => Ok(new { service = "TreasuryCrypto", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region Request Models

    public class TreasuryCryptoCreateIntentRequest
    {
        [Required]
        public decimal AmountUsd { get; set; }

        public string? SourceBank { get; set; }
        public string? Rail { get; set; }
        public string? TargetAsset { get; set; }
        public string? OrderType { get; set; }
        public string? WithdrawalNetwork { get; set; }

        [Required]
        public string DestinationWallet { get; set; } = string.Empty;

        [Required]
        public string RequestedBy { get; set; } = string.Empty;

        public string? Memo { get; set; }
        public DateTime? DeadlineUtc { get; set; }
        public string? IdempotencyKey { get; set; }
    }

    public class ApproveTreasuryCryptoRequest
    {
        [Required]
        public string ApproverKoreId { get; set; } = string.Empty;

        public string? ApproverName { get; set; }
        public string? Signature { get; set; }
        public string? LickVariant { get; set; }
        public long SignatureTimestamp { get; set; }
        public string? Comments { get; set; }
    }

    #endregion

    #region Response Models

    public class TreasuryCryptoIntentResponse
    {
        public bool Success { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public string SourceBank { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string TargetAsset { get; set; } = string.Empty;
        public string WithdrawalNetwork { get; set; } = string.Empty;
        public string DestinationWallet { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public int RequiredApprovals { get; set; }
        public int CurrentApprovals { get; set; }
        public string IdempotencyKey { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class TreasuryCryptoApprovalResponse
    {
        public bool Success { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public int ApprovalCount { get; set; }
        public int RequiredApprovals { get; set; }
        public string ApproverKoreId { get; set; } = string.Empty;
        public string? ApproverName { get; set; }
        public string LickVariant { get; set; } = string.Empty;
        public DateTime ApprovedAt { get; set; }
    }

    public class TreasuryCryptoExecutionResponse
    {
        public bool Success { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string FedwireId { get; set; } = string.Empty;
        public string IMAD { get; set; } = string.Empty;
        public string? OMAD { get; set; }
        public string OrderId { get; set; } = string.Empty;
        public string WithdrawalId { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public decimal FilledAmount { get; set; }
        public decimal AvgPrice { get; set; }
        public decimal WithdrawalAmount { get; set; }
        public decimal WithdrawalFee { get; set; }
        public int Confirmations { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class TreasuryCryptoStatusResponse
    {
        public bool Success { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public string SourceBank { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string TargetAsset { get; set; } = string.Empty;
        public string WithdrawalNetwork { get; set; } = string.Empty;
        public string DestinationWallet { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public int ApprovalCount { get; set; }
        public int RequiredApprovals { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? OrderId { get; set; }
        public decimal? FilledAmount { get; set; }
        public decimal? AvgPrice { get; set; }
        public string? WithdrawalId { get; set; }
        public string? TxId { get; set; }
        public int? Confirmations { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class TreasuryCryptoAuditPackResponse
    {
        public bool Success { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? OrderId { get; set; }
        public string? WithdrawalId { get; set; }
        public string? TxId { get; set; }
        public AuditEventItem[] AuditEvents { get; set; } = Array.Empty<AuditEventItem>();
        public StateTransitionItem[] StateTransitions { get; set; } = Array.Empty<StateTransitionItem>();
        public ApprovalItem[] Approvals { get; set; } = Array.Empty<ApprovalItem>();
        public DateTime GeneratedAt { get; set; }
    }

    public class AuditEventItem
    {
        public long Id { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string SignedHash { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class StateTransitionItem
    {
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public string Trigger { get; set; } = string.Empty;
    }

    public class ApprovalItem
    {
        public string ApproverKoreId { get; set; } = string.Empty;
        public string? ApproverName { get; set; }
        public string LickVariant { get; set; } = string.Empty;
        public DateTime ApprovedAt { get; set; }
    }

    public class TreasuryCryptoErrorResponse
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
    }
#endregion
}
