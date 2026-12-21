using KoreNet.Workspace.Application.Services;
using KoreNet.Workspace.Core.FailGate;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Workspace.Host.Controllers;

[ApiController]
[Route("api/workspace/dashboard")]
public sealed class WorkspaceDashboardController : ControllerBase
{
    private readonly IWorkspaceDashboardService _service;

    public WorkspaceDashboardController(IWorkspaceDashboardService service)
    {
        _service = service;
    }

    [HttpGet]
    public async Task<IActionResult> Get(
        [FromHeader(Name = "x-correlation-id")] string? correlationId,
        CancellationToken ct)
    {
        var validatedCorrelationId = WorkspaceRequestGuard.RequireCorrelationId(correlationId);
        var result = await _service.GetDashboardAsync(validatedCorrelationId, ct);
        return Ok(result);
    }
}
