using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using UnifiedAccountView.Module.Services;

namespace UnifiedAccountView.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class UnifiedAccountViewController : ControllerBase
{
    private readonly IUnifiedAccountViewService _service;
    private readonly ILogger<UnifiedAccountViewController> _logger;

    public UnifiedAccountViewController(IUnifiedAccountViewService service, ILogger<UnifiedAccountViewController> logger) { _service = service; _logger = logger; }

    [HttpGet("{entityId}")]
    public async Task<IActionResult> GetUnifiedView(string entityId, CancellationToken ct) => Ok(await _service.GetUnifiedViewAsync(entityId, ct));

    [HttpGet("{entityId}/balances")]
    public async Task<IActionResult> GetUnifiedBalances(string entityId, CancellationToken ct) => Ok(await _service.GetUnifiedBalancesAsync(entityId, ct));

    [HttpGet("{entityId}/statement")]
    public async Task<IActionResult> GetConsolidatedStatement(string entityId, [FromQuery] DateTime? fromDate, [FromQuery] DateTime? toDate, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.GetConsolidatedStatementAsync(entityId, new StatementQuery(fromDate, toDate, limit), ct));

    [HttpGet("{entityId}/summaries")]
    public async Task<IActionResult> GetAccountSummaries(string entityId, CancellationToken ct) => Ok(await _service.GetAccountSummariesAsync(entityId, ct));

    [HttpPost("link")]
    public async Task<IActionResult> LinkAccount([FromBody] LinkAccountRequest request, CancellationToken ct) => Ok(await _service.LinkAccountAsync(request, ct));

    [HttpPost("unlink/{linkId}")]
    public async Task<IActionResult> UnlinkAccount(string linkId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.UnlinkAccountAsync(linkId, lickSignature, ct));

    [HttpGet("{entityId}/linked")]
    public async Task<IActionResult> GetLinkedAccounts(string entityId, CancellationToken ct) => Ok(await _service.GetLinkedAccountsAsync(entityId, ct));

    [HttpGet("{entityId}/position")]
    public async Task<IActionResult> GetAggregatePosition(string entityId, [FromQuery] string currency, CancellationToken ct) => Ok(await _service.GetAggregatePositionAsync(entityId, currency, ct));

    [HttpGet("{entityId}/exposure")]
    public async Task<IActionResult> GetExposure(string entityId, CancellationToken ct) => Ok(await _service.GetExposureAsync(entityId, ct));

    [HttpPost("{entityId}/reconcile")]
    public async Task<IActionResult> ReconcileUnifiedView(string entityId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.ReconcileUnifiedViewAsync(entityId, lickSignature, ct));

    [HttpGet("{entityId}/infinity-vortex")]
    public async Task<IActionResult> GetInfinityVortexDashboard(string entityId, CancellationToken ct) => Ok(await _service.GetInfinityVortexDashboardAsync(entityId, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _service.GetHealthAsync(), module = "UnifiedAccountView", version = "7.7.7" });
}
