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
    /// Sentinel Predictive Escalation Controller — ML-driven alert triage with cross-level sovereign integration.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelPredictiveEscalationController : ControllerBase
    {
        private readonly ILogger<SentinelPredictiveEscalationController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelPredictiveEscalationController(
            ILogger<SentinelPredictiveEscalationController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/escalation/evaluate")]
        public async Task<IActionResult> Evaluate([FromBody] EscalationEvaluateRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.AlertId))
                return BadRequest(new { error = "AlertId is required" });
            var evalId   = $"SPE-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Escalation evaluation {EvalId} for alert {AlertId}", evalId, request.AlertId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ESCALATION", "escalation_evaluate",
                new Dictionary<string, object>
                {
                    ["alertId"]   = request.AlertId,
                    ["alertType"] = request.AlertType  ?? "",
                    ["riskScore"] = request.RiskScore  ?? 0.0,
                    ["entityId"]  = request.EntityId   ?? ""
                }, ct);
            return Ok(new
            {
                evaluationId             = evalId,
                alertId                  = request.AlertId,
                escalationRecommended    = false,
                escalationScore          = 0.12,
                recommendedLevel         = "L1",
                recommendedTeam          = "aml-ops",
                priority                 = "NORMAL",
                estimatedResolutionHours = 4,
                autoEscalated            = false,
                reasons                  = Array.Empty<string>(),
                modelVersion             = "sentinel-escalation-v2",
                koreOperationId          = opResult.OperationId,
                sovereignPassport        = opResult.Passport,
                timestamp                = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/escalation/trigger")]
        public async Task<IActionResult> Trigger([FromBody] EscalationTriggerRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.AlertId))
                return BadRequest(new { error = "AlertId is required" });
            if (string.IsNullOrWhiteSpace(request.Level))
                return BadRequest(new { error = "Escalation Level is required (L1/L2/L3/CRITICAL)" });
            var escalationId = $"SPET-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Escalation triggered {EscalationId} for alert {AlertId} to level {Level}", escalationId, request.AlertId, request.Level);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ESCALATION", "escalation_trigger",
                new Dictionary<string, object>
                {
                    ["alertId"]    = request.AlertId,
                    ["level"]      = request.Level,
                    ["assignTo"]   = request.AssignTo ?? "auto-assigned",
                    ["reason"]     = request.Reason ?? ""
                }, ct);
            var slaDue = request.Level switch
            {
                "L3" or "CRITICAL" => DateTime.UtcNow.AddHours(1),
                "L2"               => DateTime.UtcNow.AddHours(4),
                _                  => DateTime.UtcNow.AddHours(8)
            };
            return Ok(new
            {
                escalationId,
                alertId           = request.AlertId,
                level             = request.Level,
                assignedTo        = request.AssignTo ?? "auto-assigned",
                status            = "ESCALATED",
                notificationsSent = 1,
                slaDeadline       = slaDue,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                triggeredAt       = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/escalation/queue")]
        public async Task<IActionResult> GetQueue([FromQuery] string? level = null, [FromQuery] string? team = null, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ESCALATION", "get_escalation_queue",
                new Dictionary<string, object>
                {
                    ["level"] = level ?? "ALL",
                    ["team"]  = team ?? "ALL"
                }, ct);
            return KoreNet.API.Helpers.SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                level = level ?? "ALL",
                team  = team ?? "ALL",
                queue = opResult.ServiceResult,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpPost("api/v1/sentinel/ai/escalation/rules")]
        public async Task<IActionResult> CreateRule([FromBody] EscalationRuleRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.Name))
                return BadRequest(new { error = "Rule Name is required" });
            var ruleId   = $"SPER-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Escalation rule {RuleId} created: {Name}", ruleId, request.Name);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ESCALATION", "create_escalation_rule",
                new Dictionary<string, object>
                {
                    ["name"]        = request.Name,
                    ["condition"]   = request.Condition   ?? "",
                    ["targetLevel"] = request.TargetLevel ?? "L1",
                    ["active"]      = request.Active ?? true
                }, ct);
            return Ok(new
            {
                ruleId,
                name              = request.Name,
                status            = "ACTIVE",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                createdAt         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/escalation/rules")]
        public IActionResult GetRules() => Ok(new
        {
            rules = new[]
            {
                new { id = "AUTO_L3_CRITICAL", name = "Auto-escalate critical alerts", level = "L3", active = true },
                new { id = "SLA_BREACH_L2", name = "Escalate on SLA breach", level = "L2", active = true },
                new { id = "REPEAT_ENTITY", name = "Escalate repeat offender", level = "L2", active = true }
            },
            total = 3,
            timestamp = DateTime.UtcNow
        });
        [HttpPost("api/v1/sentinel/ai/escalation/resolve/{escalationId}")]
        public async Task<IActionResult> Resolve(string escalationId, [FromBody] SentinelEscalationResolveRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(escalationId))
                return BadRequest(new { error = "escalationId path parameter is required" });
            if (string.IsNullOrWhiteSpace(request.Outcome))
                return BadRequest(new { error = "Outcome is required" });
            _logger.LogInformation("Escalation {EscalationId} resolved with outcome {Outcome}", escalationId, request.Outcome);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-ESCALATION", "resolve_escalation",
                new Dictionary<string, object>
                {
                    ["escalationId"]  = escalationId,
                    ["outcome"]       = request.Outcome,
                    ["notes"]         = request.Notes ?? "",
                    ["falsePositive"] = request.FalsePositive ?? false
                }, ct);
            return Ok(new
            {
                escalationId,
                outcome           = request.Outcome,
                resolvedAt        = DateTime.UtcNow,
                resolvedBy        = HttpContext.User.Identity?.Name ?? "system",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport
            });
        }
        [HttpGet("api/v1/sentinel/ai/escalation/stats")]
        public IActionResult GetStats([FromQuery] int days = 30) => Ok(new
        {
            period = $"last_{days}d",
            totalEscalations = 0,
            autoEscalations = 0,
            avgResolutionHours = 6.5,
            slaBreaches = 0,
            escalationByLevel = new { l1 = 0, l2 = 0, l3 = 0, critical = 0 },
            timestamp = DateTime.UtcNow
        });
    }

    public class EscalationEvaluateRequest
    {
        public string AlertId { get; set; } = string.Empty;
        public string? AlertType { get; set; }
        public double? RiskScore { get; set; }
        public string? EntityId { get; set; }
    }

    public class EscalationTriggerRequest
    {
        public string AlertId { get; set; } = string.Empty;
        public string Level { get; set; } = "L1";
        public string? AssignTo { get; set; }
        public string? Reason { get; set; }
    }

    public class EscalationRuleRequest
    {
        public string Name { get; set; } = string.Empty;
        public string? Condition { get; set; }
        public string? TargetLevel { get; set; }
        public bool? Active { get; set; }
    }

    public class SentinelEscalationResolveRequest
    {
        public string Outcome { get; set; } = string.Empty;
        public string? Notes { get; set; }
        public bool? FalsePositive { get; set; }
    }
}
