using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Security;
using Sentinel.Module.Data;
using Sentinel.Module.Enums;
using System.Security.Cryptography;
using System.Text;
using System.Collections.Concurrent;

namespace Sentinel.Module.Controllers;

/// <summary>
/// Go-Live support endpoints for Sentinel Engine.
/// Consumed by the KORS Go-Live pipeline (Sections 13, 14, 15) for:
/// - Governance rule activation
/// - Risk monitor activation
/// - Monitoring loop activation
/// - Corridor activation approvals
/// </summary>
[ApiController]
[Route("api/v1")]
[Authorize]
public class SentinelGoLiveController : ControllerBase
{
    private readonly SentinelDbContext _dbContext;
    private readonly ILogger<SentinelGoLiveController> _logger;
    private readonly ILickSigner _lickSigner;

    /// <summary>
    /// Active governance rules — persisted in-memory during Go-Live activation window.
    /// Each rule enforces a specific aspect of corridor execution safety.
    /// </summary>
    private static readonly ConcurrentDictionary<string, GovernanceRuleState> GovernanceRules = new();
    private static readonly ConcurrentDictionary<string, RiskMonitorState> RiskMonitors = new();
    private static readonly ConcurrentDictionary<string, MonitoringLoopStateDto> MonitoringLoops = new();

    public SentinelGoLiveController(
        SentinelDbContext dbContext,
        ILogger<SentinelGoLiveController> logger,
        ILickSigner lickSigner)
    {
        _dbContext = dbContext;
        _logger = logger;
        _lickSigner = lickSigner;
    }

    /// <summary>
    /// POST /api/v1/governance/activate — Activates corridor governance rules.
    /// Consumed by AutonomousControlHandoverService (Section 15).
    /// Returns the list of activated governance rule names.
    /// </summary>
    [HttpPost("governance/activate")]
    [ProducesResponseType(typeof(List<string>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> ActivateGovernance([FromBody] GovernanceActivationRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Governance activation requested — handoverId={HandoverId}, {Count} rules",
            request.HandoverId, request.Rules?.Length ?? 0);

        if (request.Rules == null || request.Rules.Length == 0)
        {
            return BadRequest(new { error = "No governance rules specified" });
        }

        if (!ValidateLickSignature(request.LickSignature, request.LickTimestamp, $"GOVERNANCE_ACTIVATE:{request.HandoverId}"))
        {
            return Unauthorized(new { error = "Invalid or missing LICK signature" });
        }

        var activatedRules = new List<string>();
        var timestamp = DateTime.UtcNow;

        foreach (var rule in request.Rules)
        {
            var ruleState = new GovernanceRuleState
            {
                RuleName = rule,
                HandoverId = request.HandoverId ?? "UNKNOWN",
                ActivatedAt = timestamp,
                IsActive = true,
                EnforcementMode = "STRICT",
                RuleHash = ComputeHash($"GOV_RULE:{rule}:{timestamp:O}")
            };

            GovernanceRules[rule] = ruleState;
            activatedRules.Add(rule);

            _logger.LogInformation("[SENTINEL-GOLIVE] Governance rule activated: {Rule} (enforcement=STRICT)", rule);
        }

        // Persist activation event to Sentinel database
        try
        {
            var auditEvent = new Entities.SentinelEvent
            {
                Id = Guid.NewGuid(),
                EventType = SentinelEventType.STATE_CHANGED,
                Severity = Severity.INFO,
                Description = $"Governance activation: {activatedRules.Count} rules activated for handover {request.HandoverId}",
                OccurredAt = timestamp,
                Actor = "KORS-GOLIVE",
                CorrelationId = Guid.TryParse(request.HandoverId?.Replace("HND-", ""), out var cid) ? cid : Guid.NewGuid(),
                KoreId = $"GOV-{request.HandoverId}",
                EventHash = ComputeHash($"GOV_ACTIVATE:{request.HandoverId}:{timestamp:O}"),
                CreatedAt = timestamp
            };
            _dbContext.SentinelEvents.Add(auditEvent);
            await _dbContext.SaveChangesAsync();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[SENTINEL-GOLIVE] Failed to persist governance activation audit — continuing (non-fatal)");
        }

        _logger.LogInformation("[SENTINEL-GOLIVE] Governance activation complete — {Count} rules active", activatedRules.Count);
        return Ok(activatedRules);
    }

    /// <summary>
    /// POST /api/v1/risk/activate — Activates risk monitoring subsystems.
    /// Consumed by AutonomousControlHandoverService (Section 15).
    /// Returns the list of activated risk monitor names.
    /// </summary>
    [HttpPost("risk/activate")]
    [ProducesResponseType(typeof(List<string>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> ActivateRiskMonitoring([FromBody] RiskActivationRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Risk monitoring activation requested — handoverId={HandoverId}, {Count} monitors",
            request.HandoverId, request.Monitors?.Length ?? 0);

        if (request.Monitors == null || request.Monitors.Length == 0)
        {
            return BadRequest(new { error = "No risk monitors specified" });
        }

        if (!ValidateLickSignature(request.LickSignature, request.LickTimestamp, $"RISK_ACTIVATE:{request.HandoverId}"))
        {
            return Unauthorized(new { error = "Invalid or missing LICK signature" });
        }

        var activatedMonitors = new List<string>();
        var timestamp = DateTime.UtcNow;

        foreach (var monitor in request.Monitors)
        {
            var monitorState = new RiskMonitorState
            {
                MonitorName = monitor,
                HandoverId = request.HandoverId ?? "UNKNOWN",
                ActivatedAt = timestamp,
                IsActive = true,
                ThresholdMode = GetRiskThresholdMode(monitor),
                MonitorHash = ComputeHash($"RISK_MON:{monitor}:{timestamp:O}")
            };

            RiskMonitors[monitor] = monitorState;
            activatedMonitors.Add(monitor);

            _logger.LogInformation("[SENTINEL-GOLIVE] Risk monitor activated: {Monitor} (threshold={Mode})",
                monitor, monitorState.ThresholdMode);
        }

        // Persist activation event
        try
        {
            var auditEvent = new Entities.SentinelEvent
            {
                Id = Guid.NewGuid(),
                EventType = SentinelEventType.STATE_CHANGED,
                Severity = Severity.INFO,
                Description = $"Risk monitoring activation: {activatedMonitors.Count} monitors activated for handover {request.HandoverId}",
                OccurredAt = timestamp,
                Actor = "KORS-GOLIVE",
                CorrelationId = Guid.NewGuid(),
                KoreId = $"RISK-{request.HandoverId}",
                EventHash = ComputeHash($"RISK_ACTIVATE:{request.HandoverId}:{timestamp:O}"),
                CreatedAt = timestamp
            };
            _dbContext.SentinelEvents.Add(auditEvent);
            await _dbContext.SaveChangesAsync();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[SENTINEL-GOLIVE] Failed to persist risk activation audit — continuing (non-fatal)");
        }

        _logger.LogInformation("[SENTINEL-GOLIVE] Risk monitoring activation complete — {Count} monitors active", activatedMonitors.Count);
        return Ok(activatedMonitors);
    }

    /// <summary>
    /// POST /api/v1/monitoring/activate — Activates a permanent monitoring loop.
    /// Consumed by PermanentMonitoringService (Section 14).
    /// Returns the MonitoringLoopState for the activated loop.
    /// </summary>
    [HttpPost("monitoring/activate")]
    [ProducesResponseType(typeof(MonitoringLoopStateDto), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    public IActionResult ActivateMonitoringLoop([FromBody] MonitoringActivationRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Monitoring loop activation requested — type={MonitorType}, interval={Interval}s",
            request.MonitorType, request.IntervalSeconds);

        if (string.IsNullOrEmpty(request.MonitorType))
        {
            return BadRequest(new { error = "Monitor type is required" });
        }

        if (!ValidateLickSignature(request.LickSignature, request.LickTimestamp, $"MONITOR_ACTIVATE:{request.MonitorType}"))
        {
            return Unauthorized(new { error = "Invalid or missing LICK signature" });
        }

        var timestamp = DateTime.UtcNow;
        var loopId = $"MON-{request.MonitorType}-{timestamp:yyyyMMddHHmmss}";
        var interval = request.IntervalSeconds > 0 ? request.IntervalSeconds : 300;

        var loopState = new MonitoringLoopStateDto
        {
            LoopId = loopId,
            MonitorType = request.MonitorType,
            IsActive = true,
            LastExecutionAt = timestamp,
            NextExecutionAt = timestamp.AddSeconds(interval),
            ConsecutiveCleanRuns = 0,
            TotalIncidentsDetected = 0
        };

        MonitoringLoops[request.MonitorType] = loopState;

        _logger.LogInformation("[SENTINEL-GOLIVE] Monitoring loop activated: {Type} — interval={Interval}s, triggerOnAnomaly={Trigger}",
            request.MonitorType, interval, request.TriggerOnAnomaly);

        return Ok(loopState);
    }

    /// <summary>
    /// GET /api/v1/monitoring/{monitorType}/state — Returns current state of a monitoring loop.
    /// Consumed by PermanentMonitoringService for loop state queries.
    /// </summary>
    [HttpGet("monitoring/{monitorType}/state")]
    [ProducesResponseType(typeof(MonitoringLoopStateDto), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public IActionResult GetMonitoringLoopState(string monitorType)
    {
        if (MonitoringLoops.TryGetValue(monitorType, out var state))
        {
            return Ok(state);
        }

        return NotFound(new { error = $"Monitoring loop not found: {monitorType}" });
    }

    /// <summary>
    /// POST /api/v1/approvals/corridor-activation — Evaluates corridor activation request.
    /// Consumed by CorridorActivationService (Section 13).
    /// Approves if drift is PASS and parity is validated.
    /// </summary>
    [HttpPost("approvals/corridor-activation")]
    [ProducesResponseType(typeof(SentinelApprovalResponseDto), StatusCodes.Status200OK)]
    public async Task<IActionResult> EvaluateCorridorActivation([FromBody] CorridorApprovalRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Corridor activation approval requested — corridor={Corridor}, drift={DriftGrade}, parity={Parity}",
            request.Corridor, request.DriftGrade, request.ParityValidated);

        if (string.IsNullOrEmpty(request.Corridor))
        {
            return BadRequest(new { error = "Corridor is required" });
        }

        if (!ValidateLickSignature(request.LickSignature, request.LickTimestamp, $"SENTINEL_APPROVAL:{request.Corridor}"))
        {
            return Unauthorized(new { error = "Invalid or missing LICK signature" });
        }

        var approved = false;
        string? reason = null;

        // Sentinel approval logic: drift must be PASS and parity must be validated
        if (request.DriftPassing && request.ParityValidated)
        {
            approved = true;
            reason = $"Corridor {request.Corridor} approved: drift={request.DriftGrade}, parity=VALIDATED";
            _logger.LogInformation("[SENTINEL-GOLIVE] Corridor {Corridor} APPROVED for activation", request.Corridor);
        }
        else
        {
            var reasons = new List<string>();
            if (!request.DriftPassing)
                reasons.Add($"Drift grade {request.DriftGrade} does not meet PASS threshold");
            if (!request.ParityValidated)
                reasons.Add("Parity validation failed");

            reason = $"Corridor {request.Corridor} DENIED: {string.Join("; ", reasons)}";
            _logger.LogWarning("[SENTINEL-GOLIVE] Corridor {Corridor} DENIED — {Reason}", request.Corridor, reason);
        }

        // Persist approval decision
        var timestamp = DateTime.UtcNow;
        try
        {
            var auditEvent = new Entities.SentinelEvent
            {
                Id = Guid.NewGuid(),
                EventType = SentinelEventType.MANUAL_INTERVENTION,
                Severity = approved ? Severity.INFO : Severity.HIGH,
                Description = reason,
                OccurredAt = timestamp,
                Actor = "SENTINEL-APPROVAL-ENGINE",
                CorrelationId = Guid.NewGuid(),
                KoreId = $"APPROVAL-{request.Corridor}",
                EventHash = ComputeHash($"APPROVAL:{request.Corridor}:{approved}:{timestamp:O}"),
                CreatedAt = timestamp
            };
            _dbContext.SentinelEvents.Add(auditEvent);
            await _dbContext.SaveChangesAsync();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[SENTINEL-GOLIVE] Failed to persist approval decision audit — continuing (non-fatal)");
        }

        return Ok(new SentinelApprovalResponseDto
        {
            Approved = approved,
            Reason = reason
        });
    }

    /// <summary>
    /// Validates the LICK HMAC-SHA256 signature using the shared key.
    /// The caller computes the signature via ILickSigner.Sign(body, ts) and sends
    /// both lickSignature and lickTimestamp in the request. The receiver reconstructs
    /// the signed body from known request fields and verifies via ILickSigner.Verify().
    /// </summary>
    private bool ValidateLickSignature(string? lickSignature, long lickTimestamp, string signedBody)
    {
        if (string.IsNullOrEmpty(lickSignature))
        {
            _logger.LogWarning("[SENTINEL-GOLIVE] Missing LickSignature — body={Body}", signedBody);
            return false;
        }

        if (lickTimestamp <= 0)
        {
            _logger.LogWarning("[SENTINEL-GOLIVE] Missing or invalid LickTimestamp — body={Body}", signedBody);
            return false;
        }

        var verified = _lickSigner.Verify(signedBody, lickTimestamp, lickSignature);
        if (!verified)
        {
            _logger.LogWarning("[SENTINEL-GOLIVE] LICK HMAC verification failed — body={Body}", signedBody);
        }
        return verified;
    }

    private static string GetRiskThresholdMode(string monitor) => monitor switch
    {
        "COUNTERPARTY_RISK" => "CONSERVATIVE",
        "LIQUIDITY_RISK" => "DYNAMIC",
        "SETTLEMENT_RISK" => "STRICT",
        "OPERATIONAL_RISK" => "ADAPTIVE",
        "CONCENTRATION_RISK" => "LIMIT_BASED",
        "FX_EXPOSURE_RISK" => "VAR_99",
        _ => "STANDARD"
    };

    private static string ComputeHash(string data)
    {
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}

// Request/Response models

public class GovernanceActivationRequest
{
    public string? HandoverId { get; set; }
    public string[]? Rules { get; set; }
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class RiskActivationRequest
{
    public string? HandoverId { get; set; }
    public string[]? Monitors { get; set; }
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class MonitoringActivationRequest
{
    public string MonitorType { get; set; } = string.Empty;
    public bool Enabled { get; set; }
    public int IntervalSeconds { get; set; }
    public bool TriggerOnAnomaly { get; set; }
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class CorridorApprovalRequest
{
    public string Corridor { get; set; } = string.Empty;
    public string DriftGrade { get; set; } = string.Empty;
    public bool DriftPassing { get; set; }
    public bool ParityValidated { get; set; }
    public string RequestType { get; set; } = string.Empty;
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class SentinelApprovalResponseDto
{
    public bool Approved { get; set; }
    public string? Reason { get; set; }
}

public class GovernanceRuleState
{
    public string RuleName { get; set; } = string.Empty;
    public string HandoverId { get; set; } = string.Empty;
    public DateTime ActivatedAt { get; set; }
    public bool IsActive { get; set; }
    public string EnforcementMode { get; set; } = string.Empty;
    public string RuleHash { get; set; } = string.Empty;
}

public class RiskMonitorState
{
    public string MonitorName { get; set; } = string.Empty;
    public string HandoverId { get; set; } = string.Empty;
    public DateTime ActivatedAt { get; set; }
    public bool IsActive { get; set; }
    public string ThresholdMode { get; set; } = string.Empty;
    public string MonitorHash { get; set; } = string.Empty;
}

public class MonitoringLoopStateDto
{
    public string LoopId { get; set; } = string.Empty;
    public string MonitorType { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime LastExecutionAt { get; set; }
    public DateTime NextExecutionAt { get; set; }
    public int ConsecutiveCleanRuns { get; set; }
    public int TotalIncidentsDetected { get; set; }
    public string? LastIncidentId { get; set; }
}
