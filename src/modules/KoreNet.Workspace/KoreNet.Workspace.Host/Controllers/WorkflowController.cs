using System.Text.Json.Nodes;
using KoreNet.Workspace.Application.Services;
using KoreNet.Workspace.Core.FailGate;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Workspace.Host.Controllers;

[ApiController]
[Route("api/workspace/workflows")]
public sealed class WorkflowController : ControllerBase
{
    private readonly IWorkflowService _service;

    public WorkflowController(IWorkflowService service)
    {
        _service = service;
    }

    [HttpPost("execute")]
    public async Task<IActionResult> Execute(
        [FromBody] JsonNode? payload,
        [FromHeader(Name = "x-correlation-id")] string? correlationId,
        CancellationToken ct)
    {
        var validatedCorrelationId = WorkspaceRequestGuard.RequireCorrelationId(correlationId);
        var validatedPayload = WorkspaceRequestGuard.RequirePayload(payload, validatedCorrelationId);
        var result = await _service.ExecuteAsync(validatedPayload, validatedCorrelationId, ct);
        return Ok(result);
    }
}
