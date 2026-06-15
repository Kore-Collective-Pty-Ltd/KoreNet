using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Helpers;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel Pattern Recognition Controller — financial crime pattern mining with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelPatternRecognitionController : ControllerBase
    {
        private readonly ILogger<SentinelPatternRecognitionController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelPatternRecognitionController(
            ILogger<SentinelPatternRecognitionController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/patterns/match")]
        public async Task<IActionResult> Match([FromBody] PatternMatchRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var matchId  = $"SPR-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Pattern match {MatchId} for tx {TransactionId}", matchId, request.TransactionId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-PATTERNS", "match_patterns",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["entityId"]      = request.EntityId    ?? "",
                    ["patternIds"]    = request.PatternIds != null ? string.Join(",", request.PatternIds) : ""
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                matchId,
                transactionId     = request.TransactionId,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/patterns/scan/entity")]
        public async Task<IActionResult> ScanEntity([FromBody] PatternEntityScanRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var scanId   = $"SPRE-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Entity pattern scan {ScanId} for entity {EntityId}", scanId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-PATTERNS", "scan_entity_patterns",
                new Dictionary<string, object>
                {
                    ["entityId"]     = request.EntityId,
                    ["lookbackDays"] = request.LookbackDays ?? 30
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                scanId,
                entityId          = request.EntityId,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/patterns/catalog")]
        public IActionResult GetCatalog([FromQuery] string? category = null) => Ok(new
        {
            category = category ?? "ALL",
            patterns = new[]
            {
                new { id = "SMURFING_V1", name = "Structuring / Smurfing", category = "AML", severity = "HIGH", active = true },
                new { id = "LAYERING_V2", name = "Transaction Layering", category = "AML", severity = "HIGH", active = true },
                new { id = "ROUND_TRIP_V1", name = "Round-Tripping", category = "FRAUD", severity = "MEDIUM", active = true },
                new { id = "VELOCITY_V3", name = "Velocity Anomaly", category = "FRAUD", severity = "MEDIUM", active = true },
                new { id = "SHELL_V2", name = "Shell Entity Routing", category = "AML", severity = "CRITICAL", active = true },
                new { id = "MULE_V1", name = "Money Mule Activity", category = "FRAUD", severity = "HIGH", active = true },
                new { id = "TRADE_V2", name = "Trade-Based Money Laundering", category = "AML", severity = "HIGH", active = true }
            },
            total = 7,
            timestamp = DateTime.UtcNow
        });
        [HttpPost("api/v1/sentinel/ai/patterns/create")]
        public async Task<IActionResult> CreatePattern([FromBody] PatternCreateRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Name))
                return BadRequest(new { error = "Pattern Name is required" });
            var patternId = $"SPRC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Custom pattern {PatternId} created: {Name}", patternId, request.Name);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-PATTERNS", "create_pattern",
                new Dictionary<string, object>
                {
                    ["name"]        = request.Name,
                    ["category"]    = request.Category    ?? "",
                    ["description"] = request.Description ?? ""
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                patternId,
                name              = request.Name,
                status            = SentinelOrchestratorResponseHelper.Text(opResult, "status") ?? "PENDING_VALIDATION",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                createdAt         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpPost("api/v1/sentinel/ai/patterns/network")]
        public async Task<IActionResult> NetworkAnalysis([FromBody] NetworkAnalysisRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var analysisId = $"SPRN-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Network pattern analysis {AnalysisId} for entity {EntityId}", analysisId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-PATTERNS", "network_pattern_analysis",
                new Dictionary<string, object>
                {
                    ["entityId"] = request.EntityId,
                    ["depth"]    = request.Depth    ?? 3,
                    ["maxNodes"] = request.MaxNodes ?? 100
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                analysisId,
                entityId          = request.EntityId,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/patterns/stats")]
        public async Task<IActionResult> GetStats([FromQuery] int days = 30, CancellationToken ct = default)
        {
            var windowDays = Math.Clamp(days, 1, 365);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-PATTERNS", "get_pattern_stats",
                new Dictionary<string, object> { ["days"] = windowDays }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                period = $"last_{windowDays}d",
                stats = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
    }

    public class PatternMatchRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? EntityId { get; set; }
        public List<string>? PatternIds { get; set; }
    }

    public class PatternEntityScanRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public int? LookbackDays { get; set; }
        public List<string>? PatternCategories { get; set; }
    }

    public class PatternCreateRequest
    {
        public string Name { get; set; } = string.Empty;
        public string? Category { get; set; }
        public string? Description { get; set; }
        public Dictionary<string, object>? Rules { get; set; }
    }

    public class NetworkAnalysisRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public int? Depth { get; set; }
        public int? MaxNodes { get; set; }
    }
}
