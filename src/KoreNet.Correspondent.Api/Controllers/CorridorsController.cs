namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Workers;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/corridors")]
public sealed class CorridorsController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public CorridorsController(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    /// <summary>
    /// Score Inputs.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id}/score-inputs")]
    public async Task<IActionResult> ScoreInputs(Guid id, [FromBody] CorridorScoreInputsRequest request, CancellationToken ct)
    {
        var inputs = new CorridorScoreInputs
        {
            CorridorId = id,
            SlaPerformance = request.SlaPerformance,
            RejectionRate = request.RejectionRate,
            LatencyMs = request.LatencyMs,
            RegulatoryVolatility = request.RegulatoryVolatility
        };

        var worker = new CorridorScoringWorker(_repo, _publisher);
        await worker.ProcessAsync(inputs, ct);

        var latest = await _repo.GetLatestCorridorScoreAsync(id, ct);
        return Ok(latest);
    }

    /// <summary>
    /// Telemetry.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id}/telemetry")]
    public async Task<IActionResult> Telemetry(Guid id, [FromBody] CorridorTelemetryRequest request, CancellationToken ct)
    {
        var telemetry = new CorridorTelemetry
        {
            CorridorId = id,
            SlaPerformance = request.SlaPerformance,
            RejectionRate = request.RejectionRate,
            LatencyMs = request.LatencyMs,
            RegulatoryVolatility = request.RegulatoryVolatility
        };

        var worker = new TelemetryRollupWorker(_repo, _publisher);
        await worker.ProcessAsync(telemetry, ct);

        return Ok(new { accepted = true });
    }

    /// <summary>
    /// Latest Score.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id}/latest-score")]
    public async Task<IActionResult> LatestScore(Guid id, CancellationToken ct)
    {
        var score = await _repo.GetLatestCorridorScoreAsync(id, ct);
        if (score is null) return NotFound();
        return Ok(score);
    }
}

public sealed class CorridorScoreInputsRequest
{
    public double SlaPerformance { get; set; }
    public double RejectionRate { get; set; }
    public double LatencyMs { get; set; }
    public double RegulatoryVolatility { get; set; }
}

public sealed class CorridorTelemetryRequest
{
    public double SlaPerformance { get; set; }
    public double RejectionRate { get; set; }
    public double LatencyMs { get; set; }
    public double RegulatoryVolatility { get; set; }
}
