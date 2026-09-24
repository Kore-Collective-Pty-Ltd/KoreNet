using System.Text.Json.Nodes;
using KoreNet.Workspace.Application.Services;
using KoreNet.Workspace.Core.FailGate;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Workspace.Host.Controllers;

[ApiController]
[Route("api/workspace/accounting")]
public sealed class AccountingController : ControllerBase
{
    private readonly IAccountingService _service;

    public AccountingController(IAccountingService service)
    {
        _service = service;
    }

    [HttpPost("entries")]
    public async Task<IActionResult> Record(
        [FromBody] JsonNode? payload,
        [FromHeader(Name = "x-correlation-id")] string? correlationId,
        CancellationToken ct)
    {
        var validatedCorrelationId = WorkspaceRequestGuard.RequireCorrelationId(correlationId);
        var validatedPayload = WorkspaceRequestGuard.RequirePayload(payload, validatedCorrelationId);
        var result = await _service.RecordAsync(validatedPayload, validatedCorrelationId, ct);
        return Ok(result);
    }
}
