using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel Behavioral Analytics Controller — entity behavioral profiling with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [Authorize(Policy = "MachineOrUser")]
    public class SentinelBehavioralAnalyticsController : ControllerBase
    {
        private readonly ILogger<SentinelBehavioralAnalyticsController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelBehavioralAnalyticsController(
            ILogger<SentinelBehavioralAnalyticsController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/behavior/analyze")]
        public async Task<IActionResult> Analyze([FromBody] BehaviorAnalyzeRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var analysisId = $"SBA-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Behavioral analysis {AnalysisId} for entity {EntityId}", analysisId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-BEHAVIOR", "analyze_behavior",
                new Dictionary<string, object>
                {
                    ["entityId"]      = request.EntityId,
                    ["transactionId"] = request.TransactionId ?? "",
                    ["eventType"]     = request.EventType     ?? ""
                }, ct);
            return Ok(new
            {
                analysisId,
                entityId       = request.EntityId,
                deviationScore = 0.05,
                behaviorClass  = "NORMAL",
                profile = new
                {
                    typicalTransactionVolume = "50-200/day",
                    typicalAmountRange       = "$1,000 - $500,000",
                    typicalCounterparties    = "3-15",
                    typicalHours             = "08:00-18:00 UTC",
                    primaryJurisdictions     = new[] { "ZA", "GB", "US" }
                },
                currentDeviations = Array.Empty<string>(),
                alertLevel        = "NONE",
                modelVersion      = "sentinel-behavior-v2",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/behavior/profile/build")]
        public async Task<IActionResult> BuildProfile([FromBody] BehaviorProfileBuildRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var jobId    = $"SBAP-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Building behavioral profile {JobId} for entity {EntityId}", jobId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-BEHAVIOR", "build_behavior_profile",
                new Dictionary<string, object> { ["entityId"] = request.EntityId }, ct);
            return Ok(new
            {
                jobId,
                entityId          = request.EntityId,
                status            = "QUEUED",
                estimatedMinutes  = 5,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/behavior/profile/{entityId}")]
        public IActionResult GetProfile(string entityId) => Ok(new
        {
            entityId,
            profileExists = true,
            maturityScore = 0.85,
            baselinePeriodDays = 90,
            lastUpdated = DateTime.UtcNow.AddHours(-1),
            currentBehaviorClass = "NORMAL",
            deviationHistory = Array.Empty<object>(),
            features = new
            {
                avgDailyTransactions = 75,
                avgDailyVolume = 125000,
                preferredCounterparties = Array.Empty<string>(),
                activeHours = new[] { 8, 9, 10, 11, 12, 13, 14, 15, 16, 17 }
            },
            timestamp = DateTime.UtcNow
        });
        [HttpPost("api/v1/sentinel/ai/behavior/deviation/report")]
        public async Task<IActionResult> ReportDeviation([FromBody] BehaviorDeviationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            if (string.IsNullOrWhiteSpace(request.DeviationType))
                return BadRequest(new { error = "DeviationType is required" });
            var reportId = $"SBAD-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Behavior deviation report {ReportId} for entity {EntityId}", reportId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-BEHAVIOR", "report_deviation",
                new Dictionary<string, object>
                {
                    ["entityId"]      = request.EntityId,
                    ["deviationType"] = request.DeviationType
                }, ct);
            return Ok(new
            {
                reportId,
                entityId          = request.EntityId,
                deviationType     = request.DeviationType,
                severity          = "LOW",
                autoRemediation   = false,
                escalated         = false,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/behavior/peer-comparison/{entityId}")]
        public IActionResult PeerComparison(string entityId, [FromQuery] string? peerGroup = null) => Ok(new
        {
            entityId,
            peerGroup = peerGroup ?? "SIMILAR_ENTITIES",
            peerCount = 42,
            percentile = 65,
            deviationFromPeer = 0.08,
            riskRelativeToPeer = "BELOW_AVERAGE",
            timestamp = DateTime.UtcNow
        });
        [HttpGet("api/v1/sentinel/ai/behavior/alerts")]
        public IActionResult GetAlerts([FromQuery] string? entityId = null, [FromQuery] string? level = null) => Ok(new
        {
            alerts = Array.Empty<object>(),
            total = 0,
            entityId = entityId ?? "ALL",
            level = level ?? "ALL",
            timestamp = DateTime.UtcNow
        });
    }

    public class BehaviorAnalyzeRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public string? EventType { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
    }

    public class BehaviorProfileBuildRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public int? LookbackDays { get; set; }
    }

    public class BehaviorDeviationRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string DeviationType { get; set; } = string.Empty;
        public string? Description { get; set; }
        public string? TransactionId { get; set; }
    }
}
