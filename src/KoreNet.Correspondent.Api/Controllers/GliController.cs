namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Interfaces;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/gli")]
public sealed class GliController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;

    public GliController(ICorrespondentRepository repo)
    {
        _repo = repo;
    }

    /// <summary>
    /// Latest Delta.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id}/latest-delta")]
    public async Task<IActionResult> LatestDelta(string id, CancellationToken ct)
    {
        var delta = await _repo.GetLatestDeltaAsync(id, ct);
        if (delta is null) return NotFound();
        return Ok(delta);
    }

    /// <summary>
    /// Visibility.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id}/visibility")]
    public async Task<IActionResult> Visibility(string id, CancellationToken ct)
    {
        var statements = await _repo.GetStatementsAsync(id, ct);
        var deltas = await _repo.GetDeltasAsync(id, ct);
        return Ok(new
        {
            gliId = id,
            statementCount = statements.Count,
            latestDelta = deltas.Count > 0 ? deltas[0] : null,
            latestStatement = statements.Count > 0 ? new { statements[0].Id, statements[0].ClosingBalance, statements[0].IngestedUtc } : null
        });
    }
}
