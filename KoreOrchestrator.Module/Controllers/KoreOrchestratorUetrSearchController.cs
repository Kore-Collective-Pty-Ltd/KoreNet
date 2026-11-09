using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreOrchestrator.Module.Services;

namespace KoreOrchestrator.Module.Controllers;

/// <summary>
/// Production UETR Search API for KoreOrchestrator — backed by the local
/// KoreOrchestratorUetrSearchService (EventBus, Graph API, Transaction Store).
/// Consumed remotely by every module's optional IKoreOrchestratorUetrSearchService
/// cross-search injection via KoreNet.Messaging.Clients.KoreOrchestratorUetrSearchClient.
/// </summary>
[ApiController]
[Authorize]
[Route("api/v1/koreorchestrator/uetr")]
public class KoreOrchestratorUetrSearchController : ControllerBase
{
    private readonly IKoreOrchestratorUetrSearchService _service;

    public KoreOrchestratorUetrSearchController(IKoreOrchestratorUetrSearchService service)
    {
        _service = service;
    }

    /// <summary>Search by UETR across KoreOrchestrator and integrated services.</summary>
    [HttpGet("search/{uetr}")]
    public async Task<IActionResult> SearchByUetr([FromRoute] string uetr, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(uetr)) return BadRequest("uetr is required");
        var result = await _service.SearchByUetrAsync(uetr, ct);
        return Ok(result);
    }

    /// <summary>Search by KoreID with full cross-service integration.</summary>
    [HttpGet("search-by-kore-id/{koreId}")]
    public async Task<IActionResult> SearchByKoreId([FromRoute] string koreId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(koreId)) return BadRequest("koreId is required");
        var result = await _service.SearchByKoreIdAsync(koreId, ct);
        return Ok(result);
    }

    [HttpGet("search-by-kore-id")]
    public Task<IActionResult> SearchByKoreIdQuery([FromQuery] string koreId, CancellationToken ct)
        => SearchByKoreId(koreId, ct);

    /// <summary>Batch UETR search across KoreOrchestrator and all integrated services.</summary>
    [HttpPost("batch-search")]
    public async Task<IActionResult> BatchSearchByUetr([FromBody] IEnumerable<string> uetrs, CancellationToken ct)
    {
        if (uetrs is null) return BadRequest("uetrs body is required");
        var results = await _service.BatchSearchByUetrAsync(uetrs, ct);
        return Ok(results);
    }

    /// <summary>Get UETR sync status for KoreOrchestrator.</summary>
    [HttpGet("sync-status/uetr")]
    public async Task<IActionResult> GetUetrSyncStatus(CancellationToken ct)
        => Ok(await _service.GetUetrSyncStatusAsync(ct));

    /// <summary>Get UV sync status for KoreOrchestrator.</summary>
    [HttpGet("sync-status/uv")]
    public async Task<IActionResult> GetUvSyncStatus(CancellationToken ct)
        => Ok(await _service.GetUvSyncStatusAsync(ct));

    /// <summary>Get rail sync status for KoreOrchestrator.</summary>
    [HttpGet("sync-status/rail")]
    public async Task<IActionResult> GetRailSyncStatus(CancellationToken ct)
        => Ok(await _service.GetRailSyncStatusAsync(ct));

    /// <summary>Get ledger sync status for KoreOrchestrator.</summary>
    [HttpGet("sync-status/ledger")]
    public async Task<IActionResult> GetLedgerSyncStatus(CancellationToken ct)
        => Ok(await _service.GetLedgerSyncStatusAsync(ct));

    /// <summary>Validate topology sync across KoreOrchestrator.</summary>
    [HttpGet("sync-status/topology")]
    public async Task<IActionResult> ValidateTopologySync(CancellationToken ct)
        => Ok(await _service.ValidateTopologySyncAsync(ct));
}
