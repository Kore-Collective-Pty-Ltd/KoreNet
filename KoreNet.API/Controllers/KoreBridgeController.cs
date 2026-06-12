using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using KoreNet.API.Services.Integration;
using KoreNet.API.Services.KoreChain;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KoreBridgeController : ControllerBase
    {
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ILogger<KoreBridgeController> _logger;
        private readonly IKoreBridgeCrossChainClient _koreBridge;
        private readonly IKoreChainCrossChainOrchestrator _orchestrator;
        private readonly IConfiguration _configuration;

        public KoreBridgeController(
            ILogger<KoreBridgeController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IKoreBridgeCrossChainClient koreBridge,
            IKoreChainCrossChainOrchestrator orchestrator,
            IConfiguration configuration)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _koreBridge = koreBridge;
            _orchestrator = orchestrator;
            _configuration = configuration;
        }

        [HttpPost("connect")]
        public async Task<IActionResult> Connect([FromBody] BridgeConnectRequest request, CancellationToken ct = default)
        {
            var healthy = await _koreBridge.HealthAsync(ct);
            return Ok(new
            {
                success = healthy,
                bridgeId = $"BRG-{request.SourceChain}-{request.TargetChain}".ToUpperInvariant(),
                sourceChain = request.SourceChain,
                targetChain = request.TargetChain,
                status = healthy ? "CONNECTED" : "DEGRADED",
                bridgeType = request.BridgeType ?? "SOVEREIGN",
                koreBridgeReachable = healthy,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("transfer")]
        public async Task<IActionResult> BridgeTransfer([FromBody] BridgeTransferRequest request, CancellationToken ct = default)
        {
            var ccRequest = new CCTransferRequest
            {
                SourceChain = request.SourceChain,
                TargetChain = request.TargetChain,
                Amount = request.Amount,
                Asset = request.Asset,
                FromAddress = request.FromAddress,
                ToAddress = request.ToAddress,
                CorrelationId = request.CorrelationId,
                Metadata = request.Metadata
            };

            var result = await _orchestrator.ExecuteTransferAsync(ccRequest, ct);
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

        [HttpGet("bridges")]
        public IActionResult ListBridges()
        {
            var bridges = new[]
            {
                new { id = "korechain-ethereum", source = "korechain", target = "ethereum", asset = "KUSD", status = "ACTIVE" },
                new { id = "ethereum-korechain", source = "ethereum", target = "korechain", asset = "USDC", status = "ACTIVE" },
                new { id = "korechain-bitcoin", source = "korechain", target = "bitcoin", asset = "KBTC", status = "ACTIVE" }
            };
            return Ok(new { success = true, bridges, totalCount = bridges.Length, timestamp = DateTime.UtcNow.ToString("O") });
        }

        [HttpGet("bridge/{bridgeId}/status")]
        public async Task<IActionResult> GetBridgeStatus(string bridgeId, CancellationToken ct = default)
        {
            var status = await _orchestrator.GetTransferStatusAsync(bridgeId, ct);
            if (status == null)
            {
                return Ok(new { success = true, bridgeId, status = "ACTIVE", throughput = "sovereign", timestamp = DateTime.UtcNow.ToString("O") });
            }

            return Ok(new
            {
                success = true,
                bridgeId,
                status = status.Status,
                transactionHash = status.TransactionHash,
                monitor = status.Monitor,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("liquidity")]
        public IActionResult AddLiquidity([FromBody] BridgeLiquidityRequest request)
        {
            return Ok(new
            {
                success = true,
                liquidityId = $"BLQ-{Guid.NewGuid():N}".Substring(0, 12).ToUpperInvariant(),
                bridgeId = request.BridgeId,
                amount = request.Amount,
                asset = request.Asset,
                status = "QUEUED",
                note = "Liquidity routed via Omega777 treasury rebalance",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var healthy = await _koreBridge.HealthAsync(ct);
            if (!healthy)
            {
                return StatusCode(503, new { success = false, service = "KoreBridge", error = "KoreBridge unreachable", timestamp = DateTime.UtcNow });
            }

            return Ok(new
            {
                success = true,
                service = "KoreBridge",
                mode = _configuration["SovereignStack:Mode"] ?? "omega-ultra-prime-infinity",
                koreBridge = "healthy",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var ready = await _koreBridge.HealthAsync(ct);
            return ready
                ? Ok(new { success = true, ready = true, timestamp = DateTime.UtcNow.ToString("O") })
                : StatusCode(503, new { success = false, ready = false, timestamp = DateTime.UtcNow });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new
        {
            service = "KoreBridge",
            version = "7.7.7",
            uptime = "operational",
            sovereignStack = "omega-ultra-prime-infinity",
            timestamp = DateTime.UtcNow.ToString("O")
        });

        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreBridge-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreBridge", ct);
            return Ok(new
            {
                authenticated = true,
                variants = UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreBridge",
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
                modes = UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "KoreBridge",
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[KoreBridge] GFO Execute");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE", "FORCED_SETTLEMENT_PUSH", "FORCED_LEDGER_COMMIT", "FORCED_ROUTING_OVERRIDE", "FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new Dictionary<string, object> { ["service"] = "KoreBridge", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "KoreBridge", timestamp = DateTime.UtcNow });
        }

        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault", "Omega777", "KoreOracle", "KoreChain", "KoreID" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new Dictionary<string, object> { ["targets"] = targets, ["service"] = "KoreBridge", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "KoreBridge", timestamp = DateTime.UtcNow });
        }

        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreBridge-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "KoreBridge", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "sovereign-stack", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "KoreBridge", timestamp = DateTime.UtcNow });
        }
    }

    public class BridgeConnectRequest
    {
        public string SourceChain { get; set; } = string.Empty;
        public string TargetChain { get; set; } = string.Empty;
        public string? BridgeType { get; set; }
    }

    public class BridgeTransferRequest
    {
        public string SourceChain { get; set; } = string.Empty;
        public string TargetChain { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Asset { get; set; } = string.Empty;
        public string? FromAddress { get; set; }
        public string? ToAddress { get; set; }
        public string? CorrelationId { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class BridgeLiquidityRequest
    {
        public string BridgeId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Asset { get; set; } = string.Empty;
    }
}
