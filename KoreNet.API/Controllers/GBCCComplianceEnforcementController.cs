using global::Common.Fabric.GBCC;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// GBCC Compliance Enforcement Controller — Full 7-phase Authority Control Plane enforcement.
/// Phases: Decision Registry, Sentinel Command Channel, Bank Accountability Ledger,
///         Automated Withdrawal Orchestration, Regulator Auto-Dispatch,
///         Corridor Self-Healing, Emergency Safety Valve.
/// </summary>
[ApiController]
[Route("api/v1/gbcc/compliance")]
[Authorize]
public class GBCCComplianceEnforcementController : ControllerBase
{
    private readonly IGBCCAuthorityControlPlaneService _controlPlane;
    private readonly ILogger<GBCCComplianceEnforcementController> _logger;

    public GBCCComplianceEnforcementController(
        IGBCCAuthorityControlPlaneService controlPlane,
        ILogger<GBCCComplianceEnforcementController> logger)
    {
        _controlPlane = controlPlane;
        _logger = logger;
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 1 — DECISION REGISTRY
    // ══════════════════════════════════════════════════════════
    /// <summary>Register a LICK-signed GBCC compliance decision.</summary>
    [HttpPost("decisions/register")]
    public async Task<IActionResult> RegisterDecision([FromBody] GBCCDecisionRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "decision request is required" });
        _logger.LogInformation("[GBCC-COMPLIANCE] Register decision - scope={Scope}", request.Scope);
        try
        {
            var result = await _controlPlane.RegisterDecisionAsync(request, ct);
            return result.Success ? Ok(result) : BadRequest(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Register decision failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get a specific GBCC decision by ID.</summary>
    [HttpGet("decisions/{decisionId}")]
    public async Task<IActionResult> GetDecision(string decisionId, CancellationToken ct)
    {
        var decision = await _controlPlane.GetDecisionAsync(decisionId, ct);
        return decision == null ? NotFound(new { error = $"Decision {decisionId} not found" }) : Ok(decision);
    }
    /// <summary>Get all active GBCC decisions, optionally filtered by scope.</summary>
    [HttpGet("decisions/active")]
    public async Task<IActionResult> GetActiveDecisions([FromQuery] GBCCDecisionScope? scope, CancellationToken ct)
    {
        var decisions = await _controlPlane.GetActiveDecisionsAsync(scope, ct);
        return Ok(decisions);
    }
    /// <summary>Validate the LICK signature on a GBCC decision.</summary>
    [HttpPost("decisions/{decisionId}/validate")]
    public async Task<IActionResult> ValidateDecision(string decisionId, CancellationToken ct)
    {
        _logger.LogInformation("[GBCC-COMPLIANCE] Validate decision {DecisionId}", decisionId);
        var valid = await _controlPlane.ValidateDecisionAsync(decisionId, ct);
        return Ok(new { decisionId, valid, timestamp = DateTime.UtcNow });
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 2 — SENTINEL COMMAND CHANNEL
    // ══════════════════════════════════════════════════════════
    /// <summary>Issue a GBCC-authorised Sentinel compliance command.</summary>
    [HttpPost("sentinel/command")]
    public async Task<IActionResult> IssueSentinelCommand([FromBody] GBCCSentinelCommand command, CancellationToken ct)
    {
        if (command == null)
            return BadRequest(new { error = "command is required" });
        _logger.LogInformation("[GBCC-COMPLIANCE] Issue Sentinel command - type={CommandType}", command.CommandType);
        try
        {
            var result = await _controlPlane.IssueSentinelCommandAsync(command, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Sentinel command failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get Sentinel command history for an entity.</summary>
    [HttpGet("sentinel/commands/history")]
    public async Task<IActionResult> GetCommandHistory([FromQuery] string? koreId, [FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var history = await _controlPlane.GetCommandHistoryAsync(koreId, limit, ct);
        return Ok(history);
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 3 — BANK ACCOUNTABILITY LEDGER
    // ══════════════════════════════════════════════════════════
    /// <summary>Get bank accountability record by SWIFT BIC.</summary>
    [HttpGet("accountability/{bankSwift}")]
    public async Task<IActionResult> GetBankAccountability(string bankSwift, CancellationToken ct)
    {
        _logger.LogInformation("[GBCC-COMPLIANCE] Get accountability: {BankSwift}", bankSwift);
        var record = await _controlPlane.GetBankAccountabilityAsync(bankSwift, ct);
        return Ok(record);
    }
    /// <summary>Record a bank accountability event (SLA breach, non-compliance, escalation).</summary>
    [HttpPost("accountability/event")]
    public async Task<IActionResult> RecordAccountabilityEvent([FromBody] BankAccountabilityEvent evt, CancellationToken ct)
    {
        if (evt == null)
            return BadRequest(new { error = "event is required" });
        _logger.LogInformation("[GBCC-COMPLIANCE] Record accountability event - bank={BankSwift} type={EventType}", evt.BankSwift, evt.EventType);
        try
        {
            var result = await _controlPlane.RecordAccountabilityEventAsync(evt, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Record accountability event failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Compute bank behavior index (compliance score) for a specific bank.</summary>
    [HttpGet("accountability/{bankSwift}/behavior-index")]
    public async Task<IActionResult> GetBankBehaviorIndex(string bankSwift, CancellationToken ct)
    {
        var index = await _controlPlane.ComputeBankBehaviorIndexAsync(bankSwift, ct);
        return Ok(index);
    }
    /// <summary>Get behavior indices for all tracked banks.</summary>
    [HttpGet("accountability/behavior-indices/all")]
    public async Task<IActionResult> GetAllBankBehaviorIndices(CancellationToken ct)
    {
        var indices = await _controlPlane.GetAllBankBehaviorIndicesAsync(ct);
        return Ok(indices);
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 4 — AUTOMATED WITHDRAWAL ORCHESTRATION
    // ══════════════════════════════════════════════════════════
    /// <summary>Execute a live GBCC-authorised withdrawal.</summary>
    [HttpPost("withdrawal/execute")]
    public async Task<IActionResult> ExecuteWithdrawal([FromBody] LiveWithdrawalRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "withdrawal request is required" });
        _logger.LogInformation("[GBCC-COMPLIANCE] Execute withdrawal - bank={SourceBankSwift} koreId={KoreId}", request.SourceBankSwift, request.KoreId);
        try
        {
            var result = await _controlPlane.ExecuteLiveWithdrawalAsync(request, ct);
            return result.Success ? Ok(result) : BadRequest(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Withdrawal execution failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get withdrawal template for a bank.</summary>
    [HttpGet("withdrawal/template/{bankSwift}")]
    public async Task<IActionResult> GetWithdrawalTemplate(string bankSwift, CancellationToken ct)
    {
        var template = await _controlPlane.GetWithdrawalTemplateAsync(bankSwift, ct);
        return Ok(template);
    }
    /// <summary>Get all withdrawal templates across all banks.</summary>
    [HttpGet("withdrawal/templates")]
    public async Task<IActionResult> GetAllWithdrawalTemplates(CancellationToken ct)
    {
        var templates = await _controlPlane.GetAllWithdrawalTemplatesAsync(ct);
        return Ok(templates);
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 5 — REGULATOR AUTO-DISPATCH
    // ══════════════════════════════════════════════════════════
    /// <summary>Dispatch a compliance report to a regulator.</summary>
    [HttpPost("regulator/dispatch")]
    public async Task<IActionResult> DispatchToRegulator([FromBody] RegulatorDispatchRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "dispatch request is required" });
        _logger.LogInformation("[GBCC-COMPLIANCE] Dispatch to regulator - bank={BankSwift} regulator={TargetRegulator}", request.BankSwift, request.TargetRegulator);
        try
        {
            var result = await _controlPlane.DispatchToRegulatorAsync(request, ct);
            return result.Success ? Ok(result) : BadRequest(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Regulator dispatch failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Check if a bank is eligible for automatic regulator dispatch.</summary>
    [HttpGet("regulator/eligibility/{bankSwift}")]
    public async Task<IActionResult> CheckDispatchEligibility(string bankSwift, CancellationToken ct)
    {
        var eligibility = await _controlPlane.CheckDispatchEligibilityAsync(bankSwift, ct);
        return Ok(eligibility);
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 6 — CORRIDOR SELF-HEALING
    // ══════════════════════════════════════════════════════════
    /// <summary>Get corridor health status.</summary>
    [HttpGet("corridor/{corridorId}/health")]
    public async Task<IActionResult> GetCorridorHealth(string corridorId, CancellationToken ct)
    {
        var health = await _controlPlane.GetCorridorHealthAsync(corridorId, ct);
        return Ok(health);
    }
    /// <summary>Trigger GBCC corridor self-healing for a degraded corridor.</summary>
    [HttpPost("corridor/{corridorId}/heal")]
    public async Task<IActionResult> HealCorridor(string corridorId, CancellationToken ct)
    {
        _logger.LogInformation("[GBCC-COMPLIANCE] Heal corridor: {CorridorId}", corridorId);
        try
        {
            var result = await _controlPlane.HealCorridorAsync(corridorId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Corridor heal failed for {CorridorId}", corridorId);
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get health status for all corridors.</summary>
    [HttpGet("corridor/health/all")]
    public async Task<IActionResult> GetAllCorridorHealth(CancellationToken ct)
    {
        var results = await _controlPlane.GetAllCorridorHealthAsync(ct);
        return Ok(results);
    }

    // ══════════════════════════════════════════════════════════
    // PHASE 7 — EMERGENCY SAFETY VALVE
    // ══════════════════════════════════════════════════════════
    /// <summary>Activate GBCC emergency governance hold (hard stop).</summary>
    [HttpPost("emergency/hold/activate")]
    public async Task<IActionResult> ActivateEmergencyHold([FromBody] EmergencyHoldRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "emergency hold request is required" });
        _logger.LogWarning("[GBCC-COMPLIANCE] EMERGENCY HOLD ACTIVATION - scope={Scope} by={ActivatedBy}", request.Scope, request.ActivatedBy);
        try
        {
            var result = await _controlPlane.ActivateEmergencyHoldAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Emergency hold activation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Deactivate a GBCC emergency hold.</summary>
    [HttpPost("emergency/hold/{holdId}/deactivate")]
    public async Task<IActionResult> DeactivateEmergencyHold(string holdId, [FromBody] GBCCDeactivateHoldRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(holdId))
            return BadRequest(new { error = "holdId is required" });
        var deactivatedBy = request?.DeactivatedBy ?? User.Identity?.Name ?? "system";
        _logger.LogWarning("[GBCC-COMPLIANCE] Emergency hold deactivation - holdId={HoldId} by={DeactivatedBy}", holdId, deactivatedBy);
        try
        {
            var result = await _controlPlane.DeactivateEmergencyHoldAsync(holdId, deactivatedBy, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-COMPLIANCE] Emergency hold deactivation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get current emergency hold status.</summary>
    [HttpGet("emergency/hold/status")]
    public async Task<IActionResult> GetEmergencyHoldStatus(CancellationToken ct)
    {
        var status = await _controlPlane.GetEmergencyHoldStatusAsync(ct);
        return Ok(status);
    }

    // ══════════════════════════════════════════════════════════
    // CONTROL PLANE STATUS
    // ══════════════════════════════════════════════════════════
    /// <summary>Get full GBCC Authority Control Plane status.</summary>
    [HttpGet("status")]
    public async Task<IActionResult> GetControlPlaneStatus(CancellationToken ct)
    {
        var status = await _controlPlane.GetControlPlaneStatusAsync(ct);
        return Ok(status);
    }
}

public class GBCCDeactivateHoldRequest
{
    public string? DeactivatedBy { get; set; }
    public string? Reason { get; set; }
}
