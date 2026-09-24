using EternalDragon.Module.Models;
using EternalDragon.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace EternalDragon.Module.Controllers;

[ApiController]
[Route("api/v1/doctrines")]
public sealed class DoctrineController : ControllerBase
{
    private readonly IDoctrineService _doctrine;

    public DoctrineController(IDoctrineService doctrine) => _doctrine = doctrine;

    [HttpGet("{doctrineId:guid}")]
    public async Task<IActionResult> GetById(Guid doctrineId, CancellationToken ct)
    {
        var doc = await _doctrine.GetByIdAsync(doctrineId, ct);
        return doc is null ? NotFound() : Ok(doc);
    }

    [HttpGet("active")]
    public async Task<IActionResult> GetActive([FromQuery] string key, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(key)) return BadRequest("key is required.");
        var doc = await _doctrine.GetActiveAsync(key, ct);
        return doc is null ? NotFound() : Ok(doc);
    }

    [HttpPost("ratify")]
    public async Task<IActionResult> Ratify([FromBody] RatifyRequest req, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);

        var doc = await _doctrine.RatifyAsync(
            req.DoctrineKey, req.Title, req.Scope,
            req.CanonicalJson, req.CustodianId, ct);

        return CreatedAtAction(nameof(GetById), new { doctrineId = doc.DoctrineId }, doc);
    }

    [HttpPost("supersede")]
    public async Task<IActionResult> Supersede([FromBody] SupersedeRequest req, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);

        try
        {
            var doc = await _doctrine.SupersedeAsync(
                req.DoctrineKey, req.NewCanonicalJson, req.CustodianId, req.Reason, ct);
            return Ok(doc);
        }
        catch (KeyNotFoundException ex)
        {
            return NotFound(ex.Message);
        }
    }
}

public sealed record RatifyRequest
{
    public required string DoctrineKey { get; init; }
    public required string Title { get; init; }
    public required string Scope { get; init; }
    public required string CanonicalJson { get; init; }
    public required string CustodianId { get; init; }
}

public sealed record SupersedeRequest
{
    public required string DoctrineKey { get; init; }
    public required string NewCanonicalJson { get; init; }
    public required string CustodianId { get; init; }
    public required string Reason { get; init; }
}
