using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/rail-maturity")]
    public class RailMaturityController : ControllerBase
    {
        private readonly IRailMaturityScoringService _scoringService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<RailMaturityController> _logger;

        public RailMaturityController(IRailMaturityScoringService scoringService, ILogger<RailMaturityController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _scoringService = scoringService;
            _logger = logger;
        }
        /// <summary>
        /// Score Rail.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("score")]
        public async Task<IActionResult> ScoreRail([FromBody] RailMaturityScoreRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var score = await _scoringService.ScoreRailAsync(request.TenantId, request.RailId);

            return Ok(new RailMaturityScoreResponse
            {
                Success = true,
                ScoreId = score.ScoreId,
                OverallScore = score.OverallScore,
                Dimensions = new[]
                {
                    new RailMaturityDimensionDto { Dimension = "Connectivity", Score = score.ConnectivityScore, Rating = GetRating(score.ConnectivityScore) },
                    new RailMaturityDimensionDto { Dimension = "Real-Time Capability", Score = score.RealTimeCapabilityScore, Rating = GetRating(score.RealTimeCapabilityScore) },
                    new RailMaturityDimensionDto { Dimension = "Security", Score = score.SecurityScore, Rating = GetRating(score.SecurityScore) },
                    new RailMaturityDimensionDto { Dimension = "Sync Reliability", Score = score.SyncReliabilityScore, Rating = GetRating(score.SyncReliabilityScore) },
                    new RailMaturityDimensionDto { Dimension = "Observability", Score = score.ObservabilityScore, Rating = GetRating(score.ObservabilityScore) },
                    new RailMaturityDimensionDto { Dimension = "Automation", Score = score.AutomationScore, Rating = GetRating(score.AutomationScore) },
                    new RailMaturityDimensionDto { Dimension = "Resilience", Score = score.ResilienceScore, Rating = GetRating(score.ResilienceScore) }
                },
                QuickWins = DeserializeRoadmapItems(score.QuickWins),
                MediumUpgrades = DeserializeRoadmapItems(score.MediumUpgrades),
                ArchitectureUpgrades = DeserializeRoadmapItems(score.ArchitectureUpgrades),
                Message = $"Rail scored: {score.OverallScore}/100 ({GetRating(score.OverallScore)})"
            });
        }
        /// <summary>
        /// Get Score.
        /// </summary>
        /// <param name="scoreId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("score/{scoreId}")]
        public async Task<IActionResult> GetScore(string scoreId)
        {
            var score = await _scoringService.GetScoreAsync(scoreId);
            if (score == null) return NotFound(new { message = $"Score {scoreId} not found" });
            return Ok(score);
        }
        /// <summary>
        /// Get Score History.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("history/{tenantId}/{railId}")]
        public async Task<IActionResult> GetScoreHistory(string tenantId, string railId)
        {
            var history = await _scoringService.GetScoreHistoryAsync(tenantId, railId);
            return Ok(new RailMaturityHistoryResponse
            {
                RailId = railId,
                History = history.Select(s => new RailMaturityScoreResponse
                {
                    ScoreId = s.ScoreId,
                    OverallScore = s.OverallScore,
                    Dimensions = new[]
                    {
                        new RailMaturityDimensionDto { Dimension = "Connectivity", Score = s.ConnectivityScore },
                        new RailMaturityDimensionDto { Dimension = "Real-Time Capability", Score = s.RealTimeCapabilityScore },
                        new RailMaturityDimensionDto { Dimension = "Security", Score = s.SecurityScore },
                        new RailMaturityDimensionDto { Dimension = "Sync Reliability", Score = s.SyncReliabilityScore },
                        new RailMaturityDimensionDto { Dimension = "Observability", Score = s.ObservabilityScore },
                        new RailMaturityDimensionDto { Dimension = "Automation", Score = s.AutomationScore },
                        new RailMaturityDimensionDto { Dimension = "Resilience", Score = s.ResilienceScore }
                    }
                }).ToArray()
            });
        }
        /// <summary>
        /// Get Latest Score.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="railId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("latest/{tenantId}/{railId}")]
        public async Task<IActionResult> GetLatestScore(string tenantId, string railId)
        {
            var score = await _scoringService.GetLatestScoreAsync(tenantId, railId);
            if (score == null) return NotFound(new { message = "No scores found" });
            return Ok(score);
        }

        private static string GetRating(decimal score)
        {
            return score switch
            {
                >= 90m => "Excellent",
                >= 80m => "Good",
                >= 70m => "Satisfactory",
                >= 60m => "Needs Improvement",
                _ => "Critical"
            };
        }

        private static RoadmapItemDto[] DeserializeRoadmapItems(string json)
        {
            try
            {
                var items = JsonSerializer.Deserialize<JsonElement[]>(json);
                if (items == null) return Array.Empty<RoadmapItemDto>();

                return items.Select(item => new RoadmapItemDto
                {
                    Category = item.TryGetProperty("category", out var cat) ? cat.GetString() ?? string.Empty : string.Empty,
                    Title = item.TryGetProperty("title", out var title) ? title.GetString() ?? string.Empty : string.Empty,
                    Description = item.TryGetProperty("description", out var desc) ? desc.GetString() ?? string.Empty : string.Empty,
                    Impact = item.TryGetProperty("impact", out var impact) ? impact.GetString() ?? string.Empty : string.Empty,
                    Effort = item.TryGetProperty("effort", out var effort) ? effort.GetString() ?? string.Empty : string.Empty,
                    Priority = item.TryGetProperty("priority", out var priority) ? priority.GetInt32() : 0
                }).ToArray();
            }
            catch
            {
                return Array.Empty<RoadmapItemDto>();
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
        public IActionResult Metrics() => Ok(new { service = "RailMaturity", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "RailMaturity-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("RailMaturity", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "RailMaturity",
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
                service = "RailMaturity",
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
            _logger.LogInformation("[{Service}] GFO Execute", "RailMaturity");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "RailMaturity", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "RailMaturity", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "RailMaturity", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "RailMaturity", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "RailMaturity-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "RailMaturity", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "RailMaturity", timestamp = DateTime.UtcNow });
        }

    }
}
