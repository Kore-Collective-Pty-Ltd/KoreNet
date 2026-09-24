using System.Text.Json.Nodes;
using KoreNet.Workspace.Application.Services;
using KoreNet.Workspace.Core.FailGate;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Workspace.Host.Controllers;

[ApiController]
[Route("api/workspace/signatures")]
public sealed class SignatureController : ControllerBase
{
    private readonly ISignatureService _service;

    public SignatureController(ISignatureService service)
    {
        _service = service;
    }

    [HttpPost("submit")]
    public async Task<IActionResult> Submit(
        [FromBody] JsonNode? payload,
        [FromHeader(Name = "x-correlation-id")] string? correlationId,
        CancellationToken ct)
    {
        var validatedCorrelationId = WorkspaceRequestGuard.RequireCorrelationId(correlationId);
        var validatedPayload = WorkspaceRequestGuard.RequirePayload(payload, validatedCorrelationId);
        var result = await _service.SubmitAsync(validatedPayload, validatedCorrelationId, ct);
        return Ok(result);
    }
}
