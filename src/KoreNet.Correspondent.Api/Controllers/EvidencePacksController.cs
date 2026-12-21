namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Infrastructure.Services;
using KoreNet.Correspondent.Workers;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/evidence-packs")]
public sealed class EvidencePacksController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public EvidencePacksController(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    /// <summary>
    /// Generate.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost]
    public async Task<IActionResult> Generate([FromBody] EvidencePackRequest request, CancellationToken ct)
    {
        var evidenceService = new EvidencePackService(_repo);
        var worker = new EvidencePackWorker(_publisher, evidenceService);
        await worker.ProcessAsync(request.RequestId, request.GliId, ct);

        return Ok(new { requestId = request.RequestId, status = "generated" });
    }
}

public sealed class EvidencePackRequest
{
    public Guid RequestId { get; set; } = Guid.NewGuid();
    public string GliId { get; set; } = string.Empty;
}
