using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using KoreNet.API.Services.Integration;
using KoreNet.API.Services.KoreChain;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class CrossChainController : ControllerBase
    {
        private readonly ILogger<CrossChainController> _logger;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IKoreChainCrossChainOrchestrator _orchestrator;
        private readonly IKoreBridgeCrossChainClient _koreBridge;
        private readonly ICryptoWithdrawalReadinessService _withdrawalReadiness;

        public CrossChainController(
            ILogger<CrossChainController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IKoreChainCrossChainOrchestrator orchestrator,
            IKoreBridgeCrossChainClient koreBridge,
            ICryptoWithdrawalReadinessService withdrawalReadiness)
        {
            _logger = logger;
            _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
            _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
            _koreBridge = koreBridge ?? throw new ArgumentNullException(nameof(koreBridge));
            _withdrawalReadiness = withdrawalReadiness ?? throw new ArgumentNullException(nameof(withdrawalReadiness));
        }

        [HttpPost("transfer")]
        public async Task<IActionResult> Transfer([FromBody] CCTransferRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0)
            {
                return BadRequest(new { success = false, error = "Amount must be positive", timestamp = DateTime.UtcNow.ToString("O") });
            }

            var result = await _orchestrator.ExecuteTransferAsync(request, ct);
            if (!result.Success)
            {
                return BadRequest(new
                {
                    success = false,
                    transferId = result.TransferId,
                    error = result.Error,
                    status = result.Status,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            return Ok(new
            {
                success = true,
                transferId = result.TransferId,
                koreId = result.TransferId,
                transactionHash = result.TransactionHash,
                anchorHash = result.AnchorHash,
                sourceChain = result.SourceChain ?? request.SourceChain,
                targetChain = result.TargetChain ?? request.TargetChain,
                amount = request.Amount,
                asset = request.Asset,
                status = result.Status,
                details = result.Details,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("transfer/{transferId}")]
        public async Task<IActionResult> GetTransfer(string transferId, CancellationToken ct = default)
        {
            var status = await _orchestrator.GetTransferStatusAsync(transferId, ct);
            if (status == null)
            {
                return NotFound(new { success = false, transferId, error = "Transfer not found", timestamp = DateTime.UtcNow.ToString("O") });
            }

            return Ok(new
            {
                success = true,
                transferId = status.TransferId,
                status = status.Status,
                confirmations = status.Confirmations,
                transactionHash = status.TransactionHash,
                monitor = status.Monitor,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("chains")]
        public IActionResult ListChains() => Ok(new
        {
            success = true,
            chains = new[]
            {
                new { name = "Ethereum", chainId = 1, status = "ACTIVE" },
                new { name = "KoreChain", chainId = 7777, status = "ACTIVE" },
                new { name = "BSC", chainId = 56, status = "ACTIVE" },
                new { name = "Polygon", chainId = 137, status = "ACTIVE" }
            },
            timestamp = DateTime.UtcNow.ToString("O")
        });

        [HttpPost("verify")]
        public async Task<IActionResult> VerifyTransfer([FromBody] CCVerifyRequest request, CancellationToken ct = default)
        {
            var result = await _orchestrator.VerifyTransferAsync(
                request.TransferId,
                request.TransactionHash,
                request.Chain,
                ct);

            return Ok(new
            {
                success = result.Verified,
                transferId = request.TransferId,
                verified = result.Verified,
                sourceConfirmed = result.SourceConfirmed,
                targetConfirmed = result.TargetConfirmed,
                validation = result.Validation,
                error = result.Error,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var bridgeHealthy = await _koreBridge.HealthAsync(ct);
            if (!bridgeHealthy)
            {
                return StatusCode(503, new
                {
                    success = false,
                    service = "CrossChain",
                    koreBridge = "unreachable",
                    timestamp = DateTime.UtcNow
                });
            }

            return Ok(new
            {
                success = true,
                service = "CrossChain",
                koreBridge = "healthy",
                koreChainOrchestrator = "wired",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(
            [FromQuery] double requiredKusdv2 = 387600,
            CancellationToken ct = default)
        {
            var bridgeHealthy = await _koreBridge.HealthAsync(ct);
            if (!bridgeHealthy)
            {
                return StatusCode(503, new { success = false, ready = false, reason = "KoreBridge not ready", timestamp = DateTime.UtcNow });
            }

            var corridor = await _withdrawalReadiness.AssessAsync(requiredKusdv2, ct);
            if (!corridor.Ready)
            {
                return StatusCode(503, new
                {
                    success = false,
                    ready = false,
                    reason = corridor.Blocker,
                    checks = corridor.Checks,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            return Ok(new
            {
                success = true,
                ready = true,
                checks = corridor.Checks,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "CrossChain", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });

        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CrossChain-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("CrossChain", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "CrossChain",
                timestamp = DateTime.UtcNow
            });
        }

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
                service = "CrossChain",
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "CrossChain");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new Dictionary<string, object> { ["service"] = "CrossChain", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "CrossChain", timestamp = DateTime.UtcNow });
        }

        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new Dictionary<string, object> { ["targets"] = targets, ["service"] = "CrossChain", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "CrossChain", timestamp = DateTime.UtcNow });
        }

        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CrossChain-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "CrossChain", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "CrossChain", timestamp = DateTime.UtcNow });
        }
    }

    public class CCTransferRequest
    {
        public string SourceChain { get; set; } = string.Empty;
        public string TargetChain { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Asset { get; set; } = string.Empty;
        public string? Currency { get; set; }
        public string? KoreId { get; set; }
        public string? FromAddress { get; set; }
        public string? ToAddress { get; set; }
        public string? CorrelationId { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
        public string? TokenContract { get; set; }
        public int TokenDecimals { get; set; } = 6;
        public bool EnableEscrow { get; set; } = true;
        public bool EnableOracle { get; set; } = true;
        public bool EnableRouter { get; set; } = true;
        public bool EnableKoreNow { get; set; } = true;
        public bool EnableUniversalLick { get; set; } = true;
        public List<string>? PersonaIds { get; set; }
    }

    public class CCVerifyRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public string? TransactionHash { get; set; }
        public string? Chain { get; set; }
    }
}
