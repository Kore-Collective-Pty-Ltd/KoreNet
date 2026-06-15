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
    /// Sentinel ML Risk Scoring Controller — real-time multi-dimensional risk scoring with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelRiskScoringController : ControllerBase
    {
        private readonly ILogger<SentinelRiskScoringController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelRiskScoringController(
            ILogger<SentinelRiskScoringController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/risk/score")]
        public async Task<IActionResult> Score([FromBody] RiskScoreRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var scoreId   = $"SRS-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Risk scoring {ScoreId} for entity {EntityId}", scoreId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-RISK", "score_risk_entity",
                new Dictionary<string, object>
                {
                    ["entityId"]   = request.EntityId,
                    ["entityType"] = request.EntityType ?? ""
                }, ct);
            var overallScore = SentinelOrchestratorResponseHelper.Score(opResult, "overallScore", "riskScore", "score");
            var riskLevel = SentinelOrchestratorResponseHelper.Text(opResult, "riskLevel", "level") ?? (overallScore >= 0.7 ? "HIGH" : overallScore >= 0.4 ? "MEDIUM" : "LOW");
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                scoreId,
                entityId     = request.EntityId,
                overallScore,
                riskLevel,
                dimensions   = new
                {
                    creditRisk        = SentinelOrchestratorResponseHelper.Score(opResult, "creditRisk"),
                    operationalRisk   = SentinelOrchestratorResponseHelper.Score(opResult, "operationalRisk"),
                    marketRisk        = SentinelOrchestratorResponseHelper.Score(opResult, "marketRisk"),
                    complianceRisk    = SentinelOrchestratorResponseHelper.Score(opResult, "complianceRisk"),
                    reputationalRisk  = SentinelOrchestratorResponseHelper.Score(opResult, "reputationalRisk"),
                    liquidityRisk     = SentinelOrchestratorResponseHelper.Score(opResult, "liquidityRisk"),
                    counterpartyRisk  = SentinelOrchestratorResponseHelper.Score(opResult, "counterpartyRisk")
                },
                recommendation    = SentinelOrchestratorResponseHelper.Text(opResult, "recommendation") ?? "PROCEED",
                requiredActions   = Array.Empty<string>(),
                modelVersion      = SentinelOrchestratorResponseHelper.Text(opResult, "modelVersion") ?? "sentinel-risk-v5-live",
                validUntil        = DateTime.UtcNow.AddMinutes(15),
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/risk/score/transaction")]
        public async Task<IActionResult> ScoreTransaction([FromBody] TransactionRiskRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var scoreId  = $"SRST-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Transaction risk scoring {ScoreId} for tx {TransactionId}", scoreId, request.TransactionId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-RISK", "score_risk_transaction",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["senderId"]      = request.SenderId   ?? "",
                    ["receiverId"]    = request.ReceiverId ?? "",
                    ["amount"]        = (object?)request.Amount   ?? DBNull.Value,
                    ["currency"]      = request.Currency ?? ""
                }, ct);
            var riskScore = SentinelOrchestratorResponseHelper.Score(opResult, "riskScore", "overallScore", "score");
            var riskLevel = SentinelOrchestratorResponseHelper.Text(opResult, "riskLevel", "level") ?? (riskScore >= 0.7 ? "HIGH" : riskScore >= 0.4 ? "MEDIUM" : "LOW");
            var proceed = !SentinelOrchestratorResponseHelper.Flag(opResult, "sanctionRisk", "amlRisk", "fraudRisk") && riskScore < 0.7;
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                scoreId,
                transactionId     = request.TransactionId,
                riskScore,
                riskLevel,
                sanctionRisk      = SentinelOrchestratorResponseHelper.Flag(opResult, "sanctionRisk"),
                amlRisk           = SentinelOrchestratorResponseHelper.Flag(opResult, "amlRisk"),
                fraudRisk         = SentinelOrchestratorResponseHelper.Flag(opResult, "fraudRisk"),
                proceed,
                requiresReview    = !proceed,
                modelVersion      = SentinelOrchestratorResponseHelper.Text(opResult, "modelVersion") ?? "sentinel-risk-v5-live",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/risk/score/batch")]
        public async Task<IActionResult> BatchScore([FromBody] RiskBatchRequest request, CancellationToken ct)
        {
            if (request.EntityIds == null || request.EntityIds.Count == 0)
                return BadRequest(new { error = "EntityIds list is required and must not be empty" });
            var batchId  = $"SRSB-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Batch risk scoring {BatchId} for {Count} entities", batchId, request.EntityIds.Count);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-RISK", "score_risk_batch",
                new Dictionary<string, object>
                {
                    ["entityIds"]  = string.Join(",", request.EntityIds),
                    ["count"]      = request.EntityIds.Count,
                    ["entityType"] = request.EntityType ?? ""
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                batchId,
                processed         = request.EntityIds.Count,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/risk/profile/{entityId}")]
        public async Task<IActionResult> GetProfile(string entityId, CancellationToken ct)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-RISK", "get_risk_profile",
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
        [HttpPost("api/v1/sentinel/ai/risk/override")]
        public async Task<IActionResult> Override([FromBody] RiskOverrideRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            if (string.IsNullOrWhiteSpace(request.Reason))
                return BadRequest(new { error = "Reason is required for risk override" });
            var overrideId = $"SRSO-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Risk override {OverrideId} for entity {EntityId} by {User}", overrideId, request.EntityId, HttpContext.User.Identity?.Name);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-RISK", "risk_override",
                new Dictionary<string, object>
                {
                    ["entityId"]  = request.EntityId,
                    ["newScore"]  = request.NewScore,
                    ["reason"]    = request.Reason,
                    ["duration"]  = request.DurationHours ?? 24,
                    ["overridBy"] = HttpContext.User.Identity?.Name ?? "system"
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                overrideId,
                entityId          = request.EntityId,
                overriddenScore   = request.NewScore,
                reason            = request.Reason,
                approvedBy        = HttpContext.User.Identity?.Name,
                expiresAt         = DateTime.UtcNow.AddHours(request.DurationHours ?? 24),
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/risk/calibration")]
        public async Task<IActionResult> GetCalibration(CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-RISK", "get_risk_calibration",
                new Dictionary<string, object>(), ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                calibration = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
    }

    public class RiskScoreRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string? EntityType { get; set; }
        public Dictionary<string, object>? Context { get; set; }
    }

    public class TransactionRiskRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? SenderId { get; set; }
        public string? ReceiverId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class RiskBatchRequest
    {
        public List<string>? EntityIds { get; set; }
        public string? EntityType { get; set; }
    }

    public class RiskOverrideRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public double NewScore { get; set; }
        public string Reason { get; set; } = string.Empty;
        public int? DurationHours { get; set; }
    }
}
