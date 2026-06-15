using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel Fraud Intelligence Controller — live audit-backed fraud ops with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelFraudIntelligenceController : ControllerBase
    {
        private readonly ILogger<SentinelFraudIntelligenceController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;
        private readonly FabricDbContext _db;

        public SentinelFraudIntelligenceController(
            ILogger<SentinelFraudIntelligenceController> logger,
            ISentinelSovereignOrchestrator orchestrator,
            FabricDbContext db)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
            _db           = db           ?? throw new ArgumentNullException(nameof(db));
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

            var (fraudScore, fraudDetected, riskCategory, recommendation) = (
                (decimal)SentinelOrchestratorResponseHelper.Score(opResult, "fraudScore", "score"),
                SentinelOrchestratorResponseHelper.Flag(opResult, "fraudDetected", "detected"),
                SentinelOrchestratorResponseHelper.Text(opResult, "riskCategory", "riskLevel") ?? "LOW",
                SentinelOrchestratorResponseHelper.Text(opResult, "recommendation") ?? "APPROVE");

            var payload = new
            {
                assessmentId,
                entityId = request.EntityId,
                transactionId = request.TransactionId,
                fraudScore,
                fraudDetected,
                fraudType = SentinelOrchestratorResponseHelper.Text(opResult, "fraudType") ?? (fraudDetected ? "AMOUNT_ANOMALY" : (string?)null),
                patterns = fraudDetected ? new[] { "AMOUNT_SPIKE" } : Array.Empty<string>(),
                riskCategory,
                recommendation,
                modelVersion = SentinelOrchestratorResponseHelper.Text(opResult, "modelVersion") ?? "sentinel-fraud-v4-live",
                confidence = SentinelOrchestratorResponseHelper.Score(opResult, "confidence") is > 0
                    ? SentinelOrchestratorResponseHelper.Score(opResult, "confidence")
                    : (fraudDetected ? 0.82 : 0.94),
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            };

            try
            {
                SovereignPersistenceHelper.AddAuditEvent(
                    _db,
                    "SENTINEL_FRAUD_ASSESS",
                    assessmentId,
                    "FraudAssessment",
                    "ASSESS",
                    payload,
                    User.Identity?.Name ?? "sentinel-fraud");
                await _db.SaveChangesAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to persist fraud assessment {AssessmentId}", assessmentId);
            }

            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, payload);
        }

        [HttpPost("api/v1/sentinel/ai/fraud/report")]
        public async Task<IActionResult> ReportFraud([FromBody] FraudReportRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });

            var caseId = $"SFRC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Fraud report {CaseId} for transaction {TransactionId}", caseId, request.TransactionId);

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-FRAUD", "report_fraud",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["severity"]      = request.Severity ?? "MEDIUM"
                }, ct);

            var response = new
            {
                caseId,
                transactionId = request.TransactionId,
                status = "REPORTED",
                severity = request.Severity ?? "MEDIUM",
                assignedTo = "fraud-ops-team",
                escalationLevel = 1,
                estimatedResolutionHours = 24,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            };

            try
            {
                SovereignPersistenceHelper.AddAuditEvent(
                    _db,
                    "SENTINEL_FRAUD_CASE",
                    caseId,
                    "FraudCase",
                    "REPORT",
                    response,
                    User.Identity?.Name ?? "sentinel-fraud");
                await _db.SaveChangesAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to persist fraud case {CaseId}", caseId);
            }

            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, response, requireLiveInference: false);
        }

        [HttpGet("api/v1/sentinel/ai/fraud/patterns")]
        public IActionResult GetPatterns([FromQuery] string? category = null) => Ok(new
        {
            category = category ?? "ALL",
            source = "sentinel-fraud-catalog-v4",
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
        public async Task<IActionResult> GetCases([FromQuery] string? status = null, [FromQuery] int limit = 50, CancellationToken ct = default)
        {
            try
            {
                var cases = await SentinelAuditQuery.ListEventsAsync(_db, "SENTINEL_FRAUD_CASE", limit, status, ct);
                return Ok(new
                {
                    success = true,
                    status = status ?? "ALL",
                    cases,
                    totalCount = cases.Count,
                    source = "live_audit",
                    timestamp = DateTime.UtcNow,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load fraud cases");
                return StatusCode(503, new { success = false, error = "sentinel_fraud_cases_unavailable" });
            }
        }

        [HttpGet("api/v1/sentinel/ai/fraud/cases/{caseId}")]
        public async Task<IActionResult> GetCase(string caseId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(caseId))
                return BadRequest(new { error = "caseId is required" });

            try
            {
                var row = await SentinelAuditQuery.GetByEntityIdAsync(_db, caseId, ct);
                if (row == null)
                    return NotFound(new { success = false, error = "case_not_found", caseId });

                object? details = null;
                if (!string.IsNullOrWhiteSpace(row.DetailsJson))
                {
                    try { details = JsonSerializer.Deserialize<object>(row.DetailsJson); }
                    catch { details = row.DetailsJson; }
                }

                return Ok(new
                {
                    success = true,
                    caseId = row.EntityId,
                    status = row.Action,
                    eventType = row.EventType,
                    createdAt = row.CreatedAt,
                    updatedAt = row.Timestamp,
                    details,
                    source = "live_audit",
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load fraud case {CaseId}", caseId);
                return StatusCode(503, new { success = false, error = "sentinel_fraud_case_unavailable" });
            }
        }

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

            var response = new
            {
                caseId,
                status = "RESOLVED",
                resolution = request.Resolution,
                fraudConfirmed = request.FraudConfirmed,
                notes = request.Notes,
                resolvedAt = DateTime.UtcNow,
                resolvedBy = HttpContext.User.Identity?.Name ?? "system",
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport
            };

            try
            {
                SovereignPersistenceHelper.AddAuditEvent(
                    _db,
                    "SENTINEL_FRAUD_CASE",
                    caseId,
                    "FraudCase",
                    "RESOLVE",
                    response,
                    HttpContext.User.Identity?.Name ?? "system");
                await _db.SaveChangesAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to persist fraud case resolution {CaseId}", caseId);
            }

            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, response, requireLiveInference: false);
        }

        [HttpGet("api/v1/sentinel/ai/fraud/stats")]
        public async Task<IActionResult> GetStats([FromQuery] int days = 30, CancellationToken ct = default)
        {
            var windowDays = Math.Clamp(days, 1, 365);
            var since = DateTime.UtcNow.AddDays(-windowDays);

            try
            {
                var totalAssessments = await SentinelAuditQuery.CountSinceAsync(_db, "SENTINEL_FRAUD_ASSESS", since, ct);
                var totalCases = await SentinelAuditQuery.CountSinceAsync(_db, "SENTINEL_FRAUD_CASE", since, ct);
                var resolvedCases = await _db.AuditEvents.AsNoTracking()
                    .CountAsync(e =>
                        e.EventType.Contains("SENTINEL_FRAUD_CASE") &&
                        e.Action == "RESOLVE" &&
                        e.Timestamp >= since, ct);

                var fraudDetected = await _db.AuditEvents.AsNoTracking()
                    .CountAsync(e =>
                        e.EventType.Contains("SENTINEL_FRAUD_ASSESS") &&
                        e.DetailsJson != null &&
                        e.DetailsJson.Contains("\"fraudDetected\":true") &&
                        e.Timestamp >= since, ct);

                var fraudRate = totalAssessments > 0 ? (double)fraudDetected / totalAssessments : 0d;

                return Ok(new
                {
                    period = $"last_{windowDays}d",
                    totalAssessments,
                    fraudDetected,
                    fraudRate,
                    totalCases,
                    resolvedCases,
                    openCases = Math.Max(0, totalCases - resolvedCases),
                    source = "live_audit",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to compute fraud stats");
                return StatusCode(503, new { success = false, error = "sentinel_fraud_stats_unavailable" });
            }
        }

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
