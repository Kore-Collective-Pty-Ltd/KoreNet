using Microsoft.AspNetCore.Mvc;
using Treaty.Module.Models;
using Treaty.Module.Services;

namespace Treaty.Module.Controllers;

[ApiController]
[Route("treaty")]
[Produces("application/json")]
public sealed class TreatyController : ControllerBase
{
    private readonly ITreatyRegistryService _registry;
    private readonly ITreatyEnforcementService _enforcement;
    private readonly ITreatyAuditService _audit;
    private readonly ILogger<TreatyController> _logger;

    public TreatyController(
        ITreatyRegistryService registry,
        ITreatyEnforcementService enforcement,
        ITreatyAuditService audit,
        ILogger<TreatyController> logger)
    {
        _registry = registry;
        _enforcement = enforcement;
        _audit = audit;
        _logger = logger;
    }

    /// <summary>POST /treaty — Register a sovereign treaty.</summary>
    [HttpPost]
    [ProducesResponseType(typeof(TreatyRecord), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Register([FromBody] TreatyRecord treaty, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _registry.RegisterTreatyAsync(treaty, ct);
        return CreatedAtAction(nameof(GetTreaty), new { id = result.TreatyId }, result);
    }

    /// <summary>GET /treaty/{id} — Get treaty by ID.</summary>
    [HttpGet("{id}")]
    [ProducesResponseType(typeof(TreatyRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetTreaty(string id, CancellationToken ct)
    {
        var result = await _registry.GetTreatyAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /treaty/nation/{nationCode} — Get treaties for a nation.</summary>
    [HttpGet("nation/{nationCode}")]
    [ProducesResponseType(typeof(IReadOnlyList<TreatyRecord>), 200)]
    public async Task<IActionResult> GetByNation(string nationCode, CancellationToken ct) =>
        Ok(await _registry.GetByNationAsync(nationCode, ct));

    /// <summary>POST /treaty/{id}/activate — Activate a treaty (all parties must have signed).</summary>
    [HttpPost("{id}/activate")]
    [ProducesResponseType(typeof(TreatyRecord), 200)]
    [ProducesResponseType(404)]
    [ProducesResponseType(409)]
    public async Task<IActionResult> Activate(string id, CancellationToken ct)
    {
        try { return Ok(await _registry.ActivateTreatyAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "TREATY_NOT_FOUND", message = ex.Message }); }
        catch (InvalidOperationException ex) { return Conflict(new { error = "TREATY_ACTIVATION_BLOCKED", message = ex.Message }); }
    }

    /// <summary>POST /treaty/enforcement — File a treaty enforcement action.</summary>
    [HttpPost("enforcement")]
    [ProducesResponseType(typeof(TreatyEnforcementRequest), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> FileEnforcement([FromBody] TreatyEnforcementRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _enforcement.FileEnforcementAsync(request, ct);
        return Accepted(result);
    }

    /// <summary>GET /treaty/enforcement/{id} — Get an enforcement action.</summary>
    [HttpGet("enforcement/{id}")]
    [ProducesResponseType(typeof(TreatyEnforcementRequest), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetEnforcement(string id, CancellationToken ct)
    {
        var result = await _enforcement.GetEnforcementAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /treaty/{id}/audit — Get immutable audit trail for a treaty.</summary>
    [HttpGet("{id}/audit")]
    [ProducesResponseType(typeof(IReadOnlyList<TreatyAuditEvent>), 200)]
    public async Task<IActionResult> GetAuditTrail(string id, CancellationToken ct) =>
        Ok(await _audit.GetAuditTrailAsync(id, ct));

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Treaty" });
}
