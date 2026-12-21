using KoreCRM.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreCRM.Module.Controllers;

/// <summary>
/// Business Suite PMO — master-nexus orchestration API that cross-integrates CRM,
/// four-eyes approvals, and the dead-letter queue with validation, monitoring,
/// fan-out, and an apex-elite grandmaster supreme eternal global audit trail.
/// </summary>
[ApiController]
[Route("api/v1/crm/pmo")]
public class BusinessSuitePmoController : ControllerBase
{
    private readonly IBusinessSuitePmoOrchestrator _pmo;
    private readonly ILogger<BusinessSuitePmoController> _logger;

    public BusinessSuitePmoController(IBusinessSuitePmoOrchestrator pmo, ILogger<BusinessSuitePmoController> logger)
    {
        _pmo = pmo;
        _logger = logger;
    }

    /// <summary>Cross-suite nexus dashboard (CRM + approvals + DLQ + PMO).</summary>
    [HttpGet("dashboard")]
    public async Task<IActionResult> Dashboard() => Ok(await _pmo.GetSuiteDashboardAsync());

    /// <summary>Launch an orchestrated program tied to a CRM contact.</summary>
    [HttpPost("programs")]
    public async Task<IActionResult> LaunchProgram([FromBody] LaunchProgramDto dto)
    {
        try
        {
            var result = await _pmo.LaunchProgramAsync(dto);
            return Created($"/api/v1/crm/pmo/programs/{result.ProgramId}", result);
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
    }

    /// <summary>List programs (optionally filter by status / contact).</summary>
    [HttpGet("programs")]
    public async Task<IActionResult> ListPrograms([FromQuery] string? status = null, [FromQuery] string? contactId = null, [FromQuery] int limit = 100)
    {
        var results = await _pmo.ListProgramsAsync(status, contactId, limit);
        return Ok(new { programs = results, total = results.Count });
    }

    /// <summary>Get a single program.</summary>
    [HttpGet("programs/{programId}")]
    public async Task<IActionResult> GetProgram(string programId)
    {
        var result = await _pmo.GetProgramAsync(programId);
        return result == null ? NotFound() : Ok(result);
    }

    /// <summary>Advance a program to its next milestone (validated + gated + fanned out).</summary>
    [HttpPost("programs/{programId}/advance")]
    public async Task<IActionResult> AdvanceProgram(string programId, [FromBody] AdvanceProgramDto dto)
    {
        try
        {
            var result = await _pmo.AdvanceProgramAsync(programId, dto);
            return Ok(result);
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>Cancel a program.</summary>
    [HttpPost("programs/{programId}/cancel")]
    public async Task<IActionResult> CancelProgram(string programId, [FromBody] CancelProgramRequest? req = null)
    {
        try
        {
            var result = await _pmo.CancelProgramAsync(programId, req?.Actor ?? "system", req?.Reason);
            return Ok(result);
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message }); }
    }

    /// <summary>Cross-integration validation report for a program.</summary>
    [HttpGet("programs/{programId}/validate")]
    public async Task<IActionResult> ValidateProgram(string programId)
    {
        try { return Ok(await _pmo.ValidateProgramAsync(programId)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>Monitoring status/health rollup for a program.</summary>
    [HttpGet("programs/{programId}/status")]
    public async Task<IActionResult> ProgramStatus(string programId)
    {
        try { return Ok(await _pmo.GetProgramStatusAsync(programId)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>Register a fan-out target.</summary>
    [HttpPost("fanout/targets")]
    public async Task<IActionResult> RegisterFanoutTarget([FromBody] RegisterFanoutTargetDto dto)
    {
        try
        {
            var result = await _pmo.RegisterFanoutTargetAsync(dto);
            return Created($"/api/v1/crm/pmo/fanout/targets/{result.SubscriptionId}", result);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
    }

    /// <summary>List registered fan-out targets.</summary>
    [HttpGet("fanout/targets")]
    public async Task<IActionResult> ListFanoutTargets()
    {
        var results = await _pmo.ListFanoutTargetsAsync();
        return Ok(new { targets = results, total = results.Count });
    }

    /// <summary>Eternal global audit trail.</summary>
    [HttpGet("audit")]
    public async Task<IActionResult> GlobalAudit([FromQuery] int limit = 200)
    {
        var results = await _pmo.GetGlobalAuditAsync(limit);
        return Ok(new { audit = results, total = results.Count });
    }
}

public record CancelProgramRequest(string? Actor, string? Reason);
