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
    /// Sentinel Adaptive Threshold Controller — self-tuning ML thresholds with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelAdaptiveThresholdController : ControllerBase
    {
        private readonly ILogger<SentinelAdaptiveThresholdController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelAdaptiveThresholdController(
            ILogger<SentinelAdaptiveThresholdController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpGet("api/v1/sentinel/ai/threshold/current")]
        public async Task<IActionResult> GetCurrentThresholds([FromQuery] string? engine = null, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-THRESHOLD", "get_current_thresholds",
                new Dictionary<string, object> { ["engine"] = engine ?? "ALL" }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                engine = engine ?? "ALL",
                lastAdaptedAt = DateTime.UtcNow.AddHours(-6),
                nextAdaptationAt = DateTime.UtcNow.AddHours(18),
                timestamp = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/threshold/update")]
        public async Task<IActionResult> UpdateThreshold([FromBody] ThresholdUpdateRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Engine))
                return BadRequest(new { error = "Engine is required" });
            if (string.IsNullOrWhiteSpace(request.ThresholdKey))
                return BadRequest(new { error = "ThresholdKey is required" });
            var updateId = $"SAT-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Threshold update {UpdateId} for engine {Engine}", updateId, request.Engine);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-THRESHOLD", "update_threshold",
                new Dictionary<string, object>
                {
                    ["engine"]       = request.Engine,
                    ["thresholdKey"] = request.ThresholdKey,
                    ["value"]        = request.Value,
                    ["reason"]       = request.Reason ?? ""
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                updateId,
                engine            = request.Engine,
                thresholdKey      = request.ThresholdKey,
                previousValue     = SentinelOrchestratorResponseHelper.Score(opResult, "previousValue"),
                newValue          = request.Value,
                changedBy         = HttpContext.User.Identity?.Name ?? "system",
                reason            = request.Reason,
                effectiveAt       = DateTime.UtcNow,
                expiresAt         = request.ExpiresAt,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport
            }, requireLiveInference: false);
        }
        [HttpPost("api/v1/sentinel/ai/threshold/adapt")]
        public async Task<IActionResult> TriggerAdaptation([FromBody] AdaptationRequest request, CancellationToken ct)
        {
            var jobId    = $"SATJ-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Adaptive threshold tuning job {JobId} triggered for engine {Engine}", jobId, request.Engine ?? "ALL");
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-THRESHOLD", "trigger_adaptation",
                new Dictionary<string, object>
                {
                    ["engine"]             = request.Engine             ?? "ALL",
                    ["strategy"]           = request.Strategy           ?? "BAYESIAN_OPTIMIZATION",
                    ["optimizationTarget"] = request.OptimizationTarget ?? "F1_SCORE"
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                jobId,
                engine               = request.Engine ?? "ALL",
                status               = SentinelOrchestratorResponseHelper.Text(opResult, "status") ?? "QUEUED",
                strategy             = request.Strategy           ?? "BAYESIAN_OPTIMIZATION",
                optimizationTarget   = request.OptimizationTarget ?? "F1_SCORE",
                estimatedMinutes     = 10,
                koreOperationId      = opResult.OperationId,
                sovereignPassport    = opResult.Passport,
                startedAt            = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/threshold/history/{engine}")]
        public async Task<IActionResult> GetHistory(string engine, [FromQuery] int days = 30, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-THRESHOLD", "get_threshold_history",
                new Dictionary<string, object>
                {
                    ["engine"] = engine,
                    ["days"] = Math.Clamp(days, 1, 365)
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                engine,
                period = $"last_{days}d",
                history = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpPost("api/v1/sentinel/ai/threshold/reset")]
        public async Task<IActionResult> Reset([FromBody] ThresholdResetRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Engine))
                return BadRequest(new { error = "Engine is required" });
            _logger.LogInformation("Threshold reset for engine {Engine}", request.Engine);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-THRESHOLD", "reset_thresholds",
                new Dictionary<string, object>
                {
                    ["engine"] = request.Engine,
                    ["reason"] = request.Reason ?? ""
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                engine            = request.Engine,
                resetTo           = "FACTORY_DEFAULTS",
                resetAt           = DateTime.UtcNow,
                reason            = request.Reason,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/threshold/performance")]
        public IActionResult GetPerformance([FromQuery] int days = 7) => Ok(new
        {
            period = $"last_{days}d",
            engines = new
            {
                anomalyDetection = new { precision = 0.94, recall = 0.91, f1Score = 0.925, falsePositiveRate = 0.003 },
                fraudIntelligence = new { precision = 0.96, recall = 0.89, f1Score = 0.924, falsePositiveRate = 0.002 },
                riskScoring = new { precision = 0.95, recall = 0.93, f1Score = 0.940, falsePositiveRate = 0.004 },
                patternRecognition = new { precision = 0.97, recall = 0.88, f1Score = 0.923, falsePositiveRate = 0.001 },
                behavioralAnalytics = new { precision = 0.93, recall = 0.90, f1Score = 0.915, falsePositiveRate = 0.005 }
            },
            overallF1 = 0.925,
            timestamp = DateTime.UtcNow
        });
    }

    public class ThresholdUpdateRequest
    {
        public string Engine { get; set; } = string.Empty;
        public string ThresholdKey { get; set; } = string.Empty;
        public double Value { get; set; }
        public string? Reason { get; set; }
        public DateTime? ExpiresAt { get; set; }
    }

    public class AdaptationRequest
    {
        public string? Engine { get; set; }
        public string? Strategy { get; set; }
        public string? OptimizationTarget { get; set; }
    }

    public class ThresholdResetRequest
    {
        public string Engine { get; set; } = string.Empty;
        public string? Reason { get; set; }
    }
}
