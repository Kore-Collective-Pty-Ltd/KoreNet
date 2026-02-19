namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Workers;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/connectors")]
public sealed class ConnectorsController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public ConnectorsController(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    [HttpPost("{id}/evaluate")]
    public async Task<IActionResult> Evaluate(string id, [FromBody] ConnectorEvaluateRequest request, CancellationToken ct)
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = id,
            EvidenceScore = request.EvidenceScore,
            ReasonCodesScore = request.ReasonCodesScore,
            ReversalScore = request.ReversalScore,
            IsoScore = request.IsoScore,
            AuditExportScore = request.AuditExportScore
        };

        var worker = new ConnectorCertificationWorker(_repo, _publisher);
        await worker.ProcessAsync(input, ct);

        var cert = await _repo.GetLatestCertificationAsync(id, ct);
        return Ok(cert);
    }

    [HttpGet("{id}/latest-certification")]
    public async Task<IActionResult> LatestCertification(string id, CancellationToken ct)
    {
        var cert = await _repo.GetLatestCertificationAsync(id, ct);
        if (cert is null) return NotFound();
        return Ok(cert);
    }
}

public sealed class ConnectorEvaluateRequest
{
    public int EvidenceScore { get; set; }
    public int ReasonCodesScore { get; set; }
    public int ReversalScore { get; set; }
    public int IsoScore { get; set; }
    public int AuditExportScore { get; set; }
}
