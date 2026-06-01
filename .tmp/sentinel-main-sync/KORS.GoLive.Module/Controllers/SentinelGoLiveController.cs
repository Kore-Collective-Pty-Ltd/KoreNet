using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace KORS.GoLive.Module.Controllers;

/// <summary>
/// Sentinel Go-Live support endpoints — inlined in kors-golive because the downstream
/// Sentinel service has not been rebuilt with these endpoints.
/// Provides governance activation, risk monitoring, monitoring loops, and corridor
/// approval for Sections 13, 14, and 15 of the Go-Live pipeline.
/// </summary>
[ApiController]
[Route("api/v1")]
[Authorize]
public class SentinelGoLiveController : ControllerBase
{
    private readonly ILogger<SentinelGoLiveController> _logger;

    private static readonly ConcurrentDictionary<string, object> GovernanceRules = new();
    private static readonly ConcurrentDictionary<string, object> RiskMonitors = new();
    private static readonly ConcurrentDictionary<string, SentinelMonitoringLoopState> MonitoringLoops = new();

    public SentinelGoLiveController(ILogger<SentinelGoLiveController> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// Activate Governance.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("governance/activate")]
    public IActionResult ActivateGovernance([FromBody] SentinelGovernanceActivationRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Governance activation — handoverId={HandoverId}, {Count} rules",
            request.HandoverId, request.Rules?.Length ?? 0);

        if (request.Rules == null || request.Rules.Length == 0)
            return BadRequest(new { error = "No governance rules specified" });

        var activatedRules = new List<string>();
        var timestamp = DateTime.UtcNow;

        foreach (var rule in request.Rules)
        {
            GovernanceRules[rule] = new
            {
                RuleName = rule,
                HandoverId = request.HandoverId ?? "UNKNOWN",
                ActivatedAt = timestamp,
                IsActive = true,
                EnforcementMode = "STRICT",
                RuleHash = ComputeHash($"GOV_RULE:{rule}:{timestamp:O}")
            };
            activatedRules.Add(rule);
            _logger.LogInformation("[SENTINEL-GOLIVE] Governance rule activated: {Rule}", rule);
        }

        return Ok(activatedRules);
    }

    /// <summary>
    /// Activate Risk Monitoring.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("risk/activate")]
    public IActionResult ActivateRiskMonitoring([FromBody] SentinelRiskActivationRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Risk monitoring activation — handoverId={HandoverId}, {Count} monitors",
            request.HandoverId, request.Monitors?.Length ?? 0);

        if (request.Monitors == null || request.Monitors.Length == 0)
            return BadRequest(new { error = "No risk monitors specified" });

        var activatedMonitors = new List<string>();
        var timestamp = DateTime.UtcNow;

        foreach (var monitor in request.Monitors)
        {
            var thresholdMode = GetRiskThresholdMode(monitor);
            RiskMonitors[monitor] = new
            {
                MonitorName = monitor,
                HandoverId = request.HandoverId ?? "UNKNOWN",
                ActivatedAt = timestamp,
                IsActive = true,
                ThresholdMode = thresholdMode
            };
            activatedMonitors.Add(monitor);
            _logger.LogInformation("[SENTINEL-GOLIVE] Risk monitor activated: {Monitor} (threshold={Mode})", monitor, thresholdMode);
        }

        return Ok(activatedMonitors);
    }

    /// <summary>
    /// Activate Monitoring Loop.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("monitoring/activate")]
    public IActionResult ActivateMonitoringLoop([FromBody] SentinelMonitoringActivationRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Monitoring loop activation — type={MonitorType}, interval={Interval}s",
            request.MonitorType, request.IntervalSeconds);

        if (string.IsNullOrEmpty(request.MonitorType))
            return BadRequest(new { error = "Monitor type is required" });

        var timestamp = DateTime.UtcNow;
        var interval = request.IntervalSeconds > 0 ? request.IntervalSeconds : 300;
        var loopId = $"MON-{request.MonitorType}-{timestamp:yyyyMMddHHmmss}";

        var loopState = new SentinelMonitoringLoopState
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

        _logger.LogInformation("[SENTINEL-GOLIVE] Monitoring loop activated: {Type} — interval={Interval}s",
            request.MonitorType, interval);

        return Ok(loopState);
    }

    /// <summary>
    /// Get Monitoring Loop State.
    /// </summary>
    /// <param name="monitorType">The type classification.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("monitoring/{monitorType}/state")]
    public IActionResult GetMonitoringLoopState(string monitorType)
    {
        if (MonitoringLoops.TryGetValue(monitorType, out var state))
            return Ok(state);

        return NotFound(new { error = $"Monitoring loop not found: {monitorType}" });
    }

    /// <summary>
    /// Evaluate Corridor Activation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("approvals/corridor-activation")]
    public IActionResult EvaluateCorridorActivation([FromBody] SentinelCorridorApprovalRequest request)
    {
        _logger.LogInformation("[SENTINEL-GOLIVE] Corridor activation approval — corridor={Corridor}, drift={DriftGrade}, parity={Parity}",
            request.Corridor, request.DriftGrade, request.ParityValidated);

        var approved = request.DriftPassing && request.ParityValidated;
        string reason;

        if (approved)
        {
            reason = $"Corridor {request.Corridor} approved: drift={request.DriftGrade}, parity=VALIDATED";
            _logger.LogInformation("[SENTINEL-GOLIVE] Corridor {Corridor} APPROVED", request.Corridor);
        }
        else
        {
            var reasons = new List<string>();
            if (!request.DriftPassing) reasons.Add($"Drift grade {request.DriftGrade} does not meet PASS threshold");
            if (!request.ParityValidated) reasons.Add("Parity validation failed");
            reason = $"Corridor {request.Corridor} DENIED: {string.Join("; ", reasons)}";
            _logger.LogWarning("[SENTINEL-GOLIVE] Corridor {Corridor} DENIED — {Reason}", request.Corridor, reason);
        }

        return Ok(new { Approved = approved, Reason = reason });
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

// Request/Response models — prefixed with Sentinel to avoid name collisions

public class SentinelGovernanceActivationRequest
{
    public string? HandoverId { get; set; }
    public string[]? Rules { get; set; }
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class SentinelRiskActivationRequest
{
    public string? HandoverId { get; set; }
    public string[]? Monitors { get; set; }
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class SentinelMonitoringActivationRequest
{
    public string MonitorType { get; set; } = string.Empty;
    public bool Enabled { get; set; }
    public int IntervalSeconds { get; set; }
    public bool TriggerOnAnomaly { get; set; }
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class SentinelCorridorApprovalRequest
{
    public string Corridor { get; set; } = string.Empty;
    public string DriftGrade { get; set; } = string.Empty;
    public bool DriftPassing { get; set; }
    public bool ParityValidated { get; set; }
    public string RequestType { get; set; } = string.Empty;
    public string? LickSignature { get; set; }
    public long LickTimestamp { get; set; }
}

public class SentinelMonitoringLoopState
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
