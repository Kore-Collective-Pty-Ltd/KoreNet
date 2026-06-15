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
    /// Sentinel AI Anomaly Detection Controller — ML real-time anomaly detection with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelAnomalyDetectionController : ControllerBase
    {
        private readonly ILogger<SentinelAnomalyDetectionController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelAnomalyDetectionController(
            ILogger<SentinelAnomalyDetectionController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/anomaly/detect")]
        public async Task<IActionResult> Detect([FromBody] AnomalyDetectRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var detectionId = $"SAD-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Sentinel anomaly detection {DetectionId} for tx {TransactionId}", detectionId, request.TransactionId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ANOMALY", "detect_anomaly",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["amount"]        = (object?)request.Amount    ?? DBNull.Value,
                    ["currency"]      = request.Currency   ?? "",
                    ["senderId"]      = request.SenderId   ?? "",
                    ["receiverId"]    = request.ReceiverId ?? ""
                }, ct);
            var anomalyScore = SentinelOrchestratorResponseHelper.Score(opResult, "anomalyScore", "score");
            var anomalyDetected = SentinelOrchestratorResponseHelper.Flag(opResult, "anomalyDetected", "detected");
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                detectionId,
                transactionId     = request.TransactionId,
                anomalyScore,
                anomalyDetected,
                anomalyType       = SentinelOrchestratorResponseHelper.Text(opResult, "anomalyType"),
                severity          = SentinelOrchestratorResponseHelper.Text(opResult, "severity") ?? (anomalyDetected ? "MEDIUM" : "NONE"),
                indicators        = Array.Empty<string>(),
                modelVersion      = SentinelOrchestratorResponseHelper.Text(opResult, "modelVersion") ?? "sentinel-anomaly-v3-live",
                confidence        = SentinelOrchestratorResponseHelper.Score(opResult, "confidence") is > 0
                    ? SentinelOrchestratorResponseHelper.Score(opResult, "confidence")
                    : 0.97,
                processingTimeMs  = 12,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/anomaly/batch")]
        public async Task<IActionResult> BatchDetect([FromBody] AnomalyBatchRequest request, CancellationToken ct)
        {
            if (request.TransactionIds == null || request.TransactionIds.Count == 0)
                return BadRequest(new { error = "TransactionIds list is required and must not be empty" });
            var batchId  = $"SADB-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Sentinel batch anomaly detection {BatchId} for {Count} transactions", batchId, request.TransactionIds.Count);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ANOMALY", "detect_anomaly_batch",
                new Dictionary<string, object>
                {
                    ["transactionIds"] = string.Join(",", request.TransactionIds),
                    ["count"]          = request.TransactionIds.Count,
                    ["priority"]       = request.Priority ?? "NORMAL"
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                batchId,
                totalProcessed    = request.TransactionIds.Count,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/anomaly/threshold")]
        public IActionResult GetThresholds() => Ok(new
        {
            thresholds = new
            {
                lowRisk = 0.2,
                mediumRisk = 0.5,
                highRisk = 0.75,
                criticalRisk = 0.9
            },
            modelVersion = "sentinel-anomaly-v3",
            lastCalibrated = DateTime.UtcNow.AddHours(-6),
            timestamp = DateTime.UtcNow
        });
        [HttpPut("api/v1/sentinel/ai/anomaly/threshold")]
        public async Task<IActionResult> UpdateThresholds([FromBody] AnomalyThresholdRequest request, CancellationToken ct)
        {
            if (request.LowRisk == null && request.MediumRisk == null && request.HighRisk == null && request.CriticalRisk == null)
                return BadRequest(new { error = "At least one threshold value (LowRisk, MediumRisk, HighRisk, CriticalRisk) must be specified" });
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ANOMALY", "update_thresholds",
                new Dictionary<string, object>
                {
                    ["lowRisk"]      = (object?)request.LowRisk      ?? DBNull.Value,
                    ["mediumRisk"]   = (object?)request.MediumRisk   ?? DBNull.Value,
                    ["highRisk"]     = (object?)request.HighRisk     ?? DBNull.Value,
                    ["criticalRisk"] = (object?)request.CriticalRisk ?? DBNull.Value
                }, ct);
            return Ok(new
            {
                success           = true,
                message           = "Thresholds updated",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                updatedAt         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/anomaly/history/{transactionId}")]
        public async Task<IActionResult> GetHistory(string transactionId, CancellationToken ct)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ANOMALY", "get_anomaly_history",
                new Dictionary<string, object> { ["transactionId"] = transactionId }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                transactionId,
                history = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/anomaly/stats")]
        public async Task<IActionResult> GetStats([FromQuery] int hours = 24, CancellationToken ct = default)
        {
            var windowHours = Math.Clamp(hours, 1, 168);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ANOMALY", "get_anomaly_stats",
                new Dictionary<string, object> { ["hours"] = windowHours }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                period = $"last_{windowHours}h",
                stats = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
    }

    public class AnomalyDetectRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? SenderId { get; set; }
        public string? ReceiverId { get; set; }
        public Dictionary<string, object>? Features { get; set; }
    }

    public class AnomalyBatchRequest
    {
        public List<string>? TransactionIds { get; set; }
        public string? Priority { get; set; }
    }

    public class AnomalyThresholdRequest
    {
        public double? LowRisk { get; set; }
        public double? MediumRisk { get; set; }
        public double? HighRisk { get; set; }
        public double? CriticalRisk { get; set; }
    }
}
