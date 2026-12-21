using KoreDiplomat.Module.Models;
using KoreDiplomat.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreDiplomat.Module.Controllers;

[ApiController]
[Route("diplomat")]
[Produces("application/json")]
public sealed class DiplomatController : ControllerBase
{
    private readonly IDiplomatService _diplomat;
    private readonly ILogger<DiplomatController> _logger;

    public DiplomatController(IDiplomatService diplomat, ILogger<DiplomatController> logger)
    {
        _diplomat = diplomat;
        _logger = logger;
    }

    /// <summary>POST /diplomat/request — Submit a sovereign inter-platform request.</summary>
    [HttpPost("request")]
    [ProducesResponseType(typeof(object), 202)]
    [ProducesResponseType(400)]
    [ProducesResponseType(403)]
    public async Task<IActionResult> SubmitRequest([FromBody] SovereignRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var decision = await _diplomat.SubmitRequestAsync(request, ct);
            return Accepted(new { request_id = decision.RequestId, status = decision.Outcome });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Sovereign request rejected.");
            return StatusCode(403, new { error = "REQUEST_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /diplomat/request/{id} — Get sovereign request by ID.</summary>
    [HttpGet("request/{id}")]
    [ProducesResponseType(typeof(SovereignRequest), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetRequest(string id, CancellationToken ct)
    {
        var req = await _diplomat.GetRequestAsync(id, ct);
        return req is null ? NotFound() : Ok(req);
    }

    /// <summary>POST /diplomat/decision/{id} — Issue a decision on a pending sovereign request.</summary>
    [HttpPost("decision/{id}")]
    [ProducesResponseType(typeof(SovereignDecision), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(403)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> IssueDecision(string id, [FromBody] SovereignDecision decision, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var result = await _diplomat.IssueDecisionAsync(id, decision, ct);
            return Ok(result);
        }
        catch (InvalidOperationException ex) when (ex.Message.Contains("not found"))
        {
            return NotFound(new { error = "REQUEST_NOT_FOUND", message = ex.Message });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Decision rejected.");
            return StatusCode(403, new { error = "DECISION_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /health — Liveness probe.</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "KoreDiplomat" });
}
