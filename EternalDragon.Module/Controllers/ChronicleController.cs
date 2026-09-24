using EternalDragon.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace EternalDragon.Module.Controllers;

[ApiController]
[Route("api/v1/chronicles")]
public sealed class ChronicleController : ControllerBase
{
    private readonly IChronicleService _chronicle;

    public ChronicleController(IChronicleService chronicle) => _chronicle = chronicle;

    [HttpGet("{entryId:guid}")]
    public async Task<IActionResult> Get(Guid entryId, CancellationToken ct)
    {
        var entry = await _chronicle.GetAsync(entryId, ct);
        return entry is null ? NotFound() : Ok(entry);
    }

    [HttpGet]
    public async Task<IActionResult> Query(
        [FromQuery] string entryType,
        [FromQuery] DateTimeOffset from,
        [FromQuery] DateTimeOffset to,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(entryType)) return BadRequest("entryType is required.");
        if (from >= to) return BadRequest("'from' must be before 'to'.");

        var entries = await _chronicle.QueryAsync(entryType, from, to, ct);
        return Ok(entries);
    }

    // Chronicle writes are internal-only (Service Bus → ChronicleService).
    // No public POST endpoint — append is triggered by platform events only.
}
