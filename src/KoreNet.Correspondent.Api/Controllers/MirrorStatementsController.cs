namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Infrastructure.Parsing;
using KoreNet.Correspondent.Workers;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/mirror-statements")]
public sealed class MirrorStatementsController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public MirrorStatementsController(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    /// <summary>
    /// Submit.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost]
    public async Task<IActionResult> Submit([FromBody] MirrorStatementRequest request, CancellationToken ct)
    {
        var statement = request.Format switch
        {
            StatementFormat.CAMT053 or StatementFormat.CAMT054 => CamtParser.Parse(request.RawPayload, request.GliId),
            _ => Mt94xParser.Parse(request.RawPayload, request.GliId)
        };

        await _repo.SaveStatementAsync(statement, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.MirrorStatementIngested,
            Subject = EventTypes.MirrorStatementIngested,
            Payload = new { statement.Id, statement.GliId, statement.Format, TxnCount = statement.Transactions.Count }
        }, ct);

        var deltaWorker = new DeltaWorker(_repo, _publisher);
        await deltaWorker.ProcessAsync(statement, request.InternalBalanceEstimate, request.BreachThreshold, ct);

        return Ok(new { statementId = statement.Id, transactionCount = statement.Transactions.Count });
    }
}

public sealed class MirrorStatementRequest
{
    public string GliId { get; set; } = string.Empty;
    public StatementFormat Format { get; set; }
    public string RawPayload { get; set; } = string.Empty;
    public decimal InternalBalanceEstimate { get; set; }
    public decimal BreachThreshold { get; set; } = 1000m;
}
