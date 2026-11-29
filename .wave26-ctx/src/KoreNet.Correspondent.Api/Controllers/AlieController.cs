namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;
using KoreNet.Correspondent.Workers;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/alie")]
public sealed class AlieController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly AlieRoutingService _routingService;

    public AlieController(ICorrespondentRepository repo, IEventPublisher publisher, AlieRoutingService routingService)
    {
        _repo = repo;
        _publisher = publisher;
        _routingService = routingService;
    }

    /// <summary>
    /// Route.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("routes")]
    public async Task<IActionResult> Route([FromBody] AlieRouteRequestDto request, CancellationToken ct)
    {
        var routeRequest = new AlieRouteRequest
        {
            SourceCountry = request.SourceCountry,
            DestinationCountry = request.DestinationCountry,
            Currency = request.Currency,
            Amount = request.Amount,
            Band = request.Band
        };

        var worker = new AlieRoutingWorker(_repo, _publisher, _routingService);
        await worker.ProcessAsync(routeRequest, ct);

        return Ok(new { requestId = routeRequest.Id });
    }
}

public sealed class AlieRouteRequestDto
{
    public string SourceCountry { get; set; } = string.Empty;
    public string DestinationCountry { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public AmountBand Band { get; set; }
}
