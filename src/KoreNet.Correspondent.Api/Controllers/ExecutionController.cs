namespace KoreNet.Correspondent.Api.Controllers;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;
using KoreNet.Correspondent.Workers;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/execution")]
public sealed class ExecutionController : ControllerBase
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly ExecutionGateService _gateService;

    public ExecutionController(ICorrespondentRepository repo, IEventPublisher publisher, ExecutionGateService gateService)
    {
        _repo = repo;
        _publisher = publisher;
        _gateService = gateService;
    }

    [HttpPost("request")]
    public new async Task<IActionResult> Request([FromBody] ExecutionRequestDto request, CancellationToken ct)
    {
        var execRequest = new ExecutionRequest
        {
            ConnectorId = request.ConnectorId,
            CorridorId = request.CorridorId,
            Amount = request.Amount,
            Currency = request.Currency
        };

        var worker = new ExecutionGateWorker(_repo, _publisher, _gateService);
        await worker.ProcessAsync(
            execRequest,
            request.Visibility,
            request.AmlPassing,
            request.SanctionsPassing,
            request.RegulatoryLock,
            ct);

        var state = await _repo.GetExecutionStateAsync(request.ConnectorId, ct);
        return Ok(state);
    }

    [HttpGet("connector/{id}")]
    public async Task<IActionResult> ConnectorState(string id, CancellationToken ct)
    {
        var state = await _repo.GetExecutionStateAsync(id, ct);
        if (state is null) return NotFound();
        return Ok(state);
    }
}

public sealed class ExecutionRequestDto
{
    public string ConnectorId { get; set; } = string.Empty;
    public Guid CorridorId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public VisibilityState Visibility { get; set; }
    public bool AmlPassing { get; set; }
    public bool SanctionsPassing { get; set; }
    public bool RegulatoryLock { get; set; }
}
