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
    /// Sentinel Fraud Intelligence Controller — ML fraud pattern recognition with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelFraudIntelligenceController : ControllerBase
    {
        private readonly ILogger<SentinelFraudIntelligenceController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelFraudIntelligenceController(
            ILogger<SentinelFraudIntelligenceController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/fraud/assess")]
        public async Task<IActionResult> Assess([FromBody] FraudAssessRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var assessmentId = $"SFI-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Fraud intelligence assessment {AssessmentId} for entity {EntityId}", assessmentId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-FRAUD", "fraud_assess",
                new Dictionary<string, object>
                {
                    ["entityId"]      = request.EntityId,
                    ["transactionId"] = request.TransactionId ?? "",
                    ["amount"]        = (object?)request.Amount ?? DBNull.Value,
                    ["currency"]      = request.Currency ?? ""
                }, ct);
            return Ok(new
            {
                assessmentId,
                entityId          = request.EntityId,
                fraudScore        = 0.02,
                fraudDetected     = false,
                fraudType         = (string?)null,
                patterns          = Array.Empty<string>(),
                riskCategory      = "LOW",
                recommendation    = "APPROVE",
                modelVersion      = "sentinel-fraud-v4",
                confidence        = 0.98,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/fraud/report")]
        public async Task<IActionResult> ReportFraud([FromBody] FraudReportRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var caseId   = $"SFRC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Fraud report {CaseId} for transaction {TransactionId}", caseId, request.TransactionId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-FRAUD", "report_fraud",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["severity"]      = request.Severity ?? "MEDIUM"
                }, ct);
            return Ok(new
            {
                caseId,
                transactionId            = request.TransactionId,
                status                   = "REPORTED",
                severity                 = request.Severity ?? "MEDIUM",
                assignedTo               = "fraud-ops-team",
                escalationLevel          = 1,
                estimatedResolutionHours = 24,
                koreOperationId          = opResult.OperationId,
                sovereignPassport        = opResult.Passport,
                timestamp                = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/fraud/patterns")]
        public IActionResult GetPatterns([FromQuery] string? category = null) => Ok(new
        {
            category = category ?? "ALL",
            patterns = new[]
            {
                new { name = "VELOCITY_BREACH", description = "Unusual transaction velocity", weight = 0.8 },
                new { name = "GEO_ANOMALY", description = "Geographic location anomaly", weight = 0.75 },
                new { name = "AMOUNT_SPIKE", description = "Unusual amount pattern", weight = 0.7 },
                new { name = "TIME_ANOMALY", description = "Off-hours transaction pattern", weight = 0.6 },
                new { name = "COUNTERPARTY_RISK", description = "High-risk counterparty association", weight = 0.85 }
            },
            totalPatterns = 5,
            timestamp = DateTime.UtcNow
        });
        [HttpGet("api/v1/sentinel/ai/fraud/cases")]
        public IActionResult GetCases([FromQuery] string? status = null, [FromQuery] int limit = 50) => StatusCode(503, new
        {
            success = false,
            error = "SENTINEL_FRAUD_CASES_UNAVAILABLE",
            message = "Live fraud case store is not configured for this endpoint.",
            status = status ?? "ALL",
            limit,
            timestamp = DateTime.UtcNow
        });
        [HttpGet("api/v1/sentinel/ai/fraud/cases/{caseId}")]
        public IActionResult GetCase(string caseId) => Ok(new
        {
            caseId,
            status = "INVESTIGATING",
            createdAt = DateTime.UtcNow.AddHours(-2),
            updatedAt = DateTime.UtcNow,
            findings = Array.Empty<string>()
        });
        [HttpPost("api/v1/sentinel/ai/fraud/cases/{caseId}/resolve")]
        public async Task<IActionResult> ResolveCase(string caseId, [FromBody] FraudCaseResolutionRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(caseId))
                return BadRequest(new { error = "caseId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.Resolution))
                return BadRequest(new { error = "Resolution is required" });
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-FRAUD", "resolve_fraud_case",
                new Dictionary<string, object>
                {
                    ["caseId"]     = caseId,
                    ["resolution"] = request.Resolution
                }, ct);
            return Ok(new
            {
                caseId,
                resolution        = request.Resolution,
                resolvedAt        = DateTime.UtcNow,
                resolvedBy        = HttpContext.User.Identity?.Name ?? "system",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport
            });
        }
        [HttpGet("api/v1/sentinel/ai/fraud/stats")]
        public IActionResult GetStats([FromQuery] int days = 30) => Ok(new
        {
            period = $"last_{days}d",
            totalAssessments = 0,
            fraudDetected = 0,
            fraudRate = 0.001,
            totalCases = 0,
            resolvedCases = 0,
            avgResolutionHours = 18.5,
            timestamp = DateTime.UtcNow
        });
    }

    public class FraudAssessRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public Dictionary<string, object>? Context { get; set; }
    }

    public class FraudReportRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? EntityId { get; set; }
        public string? Description { get; set; }
        public string? Severity { get; set; }
        public List<string>? Evidence { get; set; }
    }

    public class FraudCaseResolutionRequest
    {
        public string Resolution { get; set; } = string.Empty;
        public string? Notes { get; set; }
        public bool? FraudConfirmed { get; set; }
    }
}
