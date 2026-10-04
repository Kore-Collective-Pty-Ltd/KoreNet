using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services.Integrations;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>§57: integration gateway status + journaled call inspection.</summary>
[ApiController]
[Route("api/integrations")]
public class IntegrationsController : ControllerBase
{
    private readonly IntegrationStatusService _svc;
    public IntegrationsController(IntegrationStatusService svc) { _svc = svc; }

    /// <summary>Configured/unconfigured per gateway — unconfigured declared fail-closed.</summary>
    [HttpGet("status")]
    public IActionResult Status() => Ok(_svc.Status());

    /// <summary>Journal of external calls (filterable by gateway/outcome).</summary>
    [HttpGet("calls")]
    public async Task<IActionResult> Calls(
        [FromQuery] int limit = 50,
        [FromQuery] string? gateway = null,
        [FromQuery] string? outcome = null,
        CancellationToken ct = default)
        => Ok(await _svc.CallsAsync(limit, gateway, outcome, ct));
}
