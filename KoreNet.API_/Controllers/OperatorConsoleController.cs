using KoreNet.API.Services.OperatorConsole;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/operator-console")]
[Authorize(Roles = "admin,superadmin,portal_admin,operator")]
public sealed class OperatorConsoleController : ControllerBase
{
    private readonly IOperatorConsoleService _operatorConsole;

    public OperatorConsoleController(IOperatorConsoleService operatorConsole)
    {
        _operatorConsole = operatorConsole;
    }

    [HttpGet("overview")]
    public async Task<ActionResult<OperatorOverview>> GetOverview(CancellationToken cancellationToken)
    {
        var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault();
        if (!Guid.TryParse(correlationId, out var parsedCorrelationId))
        {
            parsedCorrelationId = Guid.NewGuid();
        }

        Response.Headers["X-Correlation-Id"] = parsedCorrelationId.ToString();
        return Ok(await _operatorConsole.GetOverviewAsync(parsedCorrelationId.ToString(), cancellationToken));
    }
}