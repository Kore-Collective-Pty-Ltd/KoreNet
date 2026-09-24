using GBCC.Core.Services;
using Microsoft.AspNetCore.Mvc;

namespace GBCC.Api.Controllers;

[ApiController]
[Route("api/v1/gbcc/escalations")]
public class EscalationController : ControllerBase
{
    private readonly EscalationService _escalations;
    private readonly ILogger<EscalationController> _logger;

    public EscalationController(EscalationService escalations, ILogger<EscalationController> logger)
    {
        _escalations = escalations;
        _logger = logger;
    }

    /// <summary>Create an escalation entry.</summary>
    [HttpPost]
    public IActionResult Escalate([FromBody] EscalateRequest request)
    {
        if (string.IsNullOrEmpty(request.Source))
            return BadRequest(new { error = "source is required" });
        if (string.IsNullOrEmpty(request.Severity))
            return BadRequest(new { error = "severity is required" });
        if (string.IsNullOrEmpty(request.AssignedTo))
            return BadRequest(new { error = "assignedTo is required" });
        try
        {
            var result = _escalations.Escalate(
                request.Source,
                request.Severity,
                request.Description ?? string.Empty,
                request.AssignedTo);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Escalation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Resolve an open escalation.</summary>
    [HttpPost("{escalationId}/resolve")]
    public IActionResult Resolve(string escalationId, [FromBody] ResolveRequest request)
    {
        if (string.IsNullOrEmpty(escalationId))
            return BadRequest(new { error = "escalationId is required" });
        if (string.IsNullOrEmpty(request.ResolvedBy))
            return BadRequest(new { error = "resolvedBy is required" });
        try
        {
            var result = _escalations.Resolve(escalationId, request.ResolvedBy);
            if (result == null)
                return NotFound(new { error = $"Escalation {escalationId} not found" });
            return Ok(result);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Resolve failed for escalation {EscalationId}", escalationId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get all open escalations.</summary>
    [HttpGet("open")]
    public IActionResult GetOpen()
    {
        var open = _escalations.GetOpen();
        return Ok(open);
    }
}

public class EscalateRequest
{
    public string? Source { get; set; }
    public string? Severity { get; set; }
    public string? Description { get; set; }
    public string? AssignedTo { get; set; }
}

public class ResolveRequest
{
    public string? ResolvedBy { get; set; }
}
