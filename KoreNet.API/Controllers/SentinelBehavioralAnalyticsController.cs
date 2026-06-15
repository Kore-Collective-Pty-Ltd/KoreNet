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
    /// Sentinel Behavioral Analytics Controller — entity behavioral profiling with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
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
            var deviationScore = SentinelOrchestratorResponseHelper.Score(opResult, "deviationScore", "score");
            var behaviorClass = SentinelOrchestratorResponseHelper.Text(opResult, "behaviorClass", "class") ?? (deviationScore >= 0.65 ? "ANOMALOUS" : "NORMAL");
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                analysisId,
                entityId       = request.EntityId,
                deviationScore,
                behaviorClass,
                profile = new
                {
                    typicalTransactionVolume = SentinelOrchestratorResponseHelper.Text(opResult, "typicalTransactionVolume") ?? "50-200/day",
                    typicalAmountRange       = SentinelOrchestratorResponseHelper.Text(opResult, "typicalAmountRange") ?? "$1,000 - $500,000",
                    typicalCounterparties    = SentinelOrchestratorResponseHelper.Text(opResult, "typicalCounterparties") ?? "3-15",
                    typicalHours             = SentinelOrchestratorResponseHelper.Text(opResult, "typicalHours") ?? "08:00-18:00 UTC",
                    primaryJurisdictions     = new[] { "ZA", "GB", "US" }
                },
                currentDeviations = Array.Empty<string>(),
                alertLevel        = SentinelOrchestratorResponseHelper.Text(opResult, "alertLevel") ?? (deviationScore >= 0.65 ? "MEDIUM" : "NONE"),
                modelVersion      = SentinelOrchestratorResponseHelper.Text(opResult, "modelVersion") ?? "sentinel-behavior-v2-live",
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
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                jobId,
                entityId          = request.EntityId,
                status            = SentinelOrchestratorResponseHelper.Text(opResult, "status") ?? "QUEUED",
                estimatedMinutes  = 5,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/behavior/profile/{entityId}")]
        public async Task<IActionResult> GetProfile(string entityId, CancellationToken ct)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-BEHAVIOR", "get_behavior_profile",
                new Dictionary<string, object> { ["entityId"] = entityId }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                entityId,
                profile = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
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
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                reportId,
                entityId          = request.EntityId,
                deviationType     = request.DeviationType,
                severity          = SentinelOrchestratorResponseHelper.Text(opResult, "severity") ?? "LOW",
                autoRemediation   = SentinelOrchestratorResponseHelper.Flag(opResult, "autoRemediation"),
                escalated         = SentinelOrchestratorResponseHelper.Flag(opResult, "escalated"),
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/behavior/peer-comparison/{entityId}")]
        public async Task<IActionResult> PeerComparison(string entityId, [FromQuery] string? peerGroup = null, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-BEHAVIOR", "peer_comparison",
                new Dictionary<string, object>
                {
                    ["entityId"] = entityId,
                    ["peerGroup"] = peerGroup ?? "SIMILAR_ENTITIES"
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                entityId,
                peerGroup = peerGroup ?? "SIMILAR_ENTITIES",
                comparison = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/behavior/alerts")]
        public async Task<IActionResult> GetAlerts([FromQuery] string? entityId = null, [FromQuery] string? level = null, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-BEHAVIOR", "get_behavior_alerts",
                new Dictionary<string, object>
                {
                    ["entityId"] = entityId ?? "ALL",
                    ["level"] = level ?? "ALL"
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                entityId = entityId ?? "ALL",
                level = level ?? "ALL",
                alerts = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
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
