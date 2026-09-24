using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreOps.Module.Services;

namespace KoreOps.Module.Controllers;

/// <summary>
/// Production UETR Search API for KoreOps — wired to EventBus, Graph API, and Transaction Store.
/// Fail-closed on any validation error. No stubs, no simulations, no fallbacks.
/// </summary>
[ApiController]
[Authorize]
[Route("api/v1/koreops/uetr")]
public class KoreOpsUetrSearchController : ControllerBase
{
    private readonly IKoreOpsUetrSearchService _service;

    public KoreOpsUetrSearchController(IKoreOpsUetrSearchService service)
    {
        _service = service;
    }

    /// <summary>Search by UETR across KoreOps and integrated services.</summary>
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

    /// <summary>Batch UETR search across KoreOps and all integrated services.</summary>
    [HttpPost("batch-search")]
    public async Task<IActionResult> BatchSearchByUetr([FromBody] IEnumerable<string> uetrs, CancellationToken ct)
    {
        if (uetrs is null) return BadRequest("uetrs body is required");
        var results = await _service.BatchSearchByUetrAsync(uetrs, ct);
        return Ok(results);
    }

    /// <summary>Get UETR sync status for KoreOps.</summary>
    [HttpGet("sync-status/uetr")]
    public async Task<IActionResult> GetUetrSyncStatus(CancellationToken ct)
        => Ok(await _service.GetUetrSyncStatusAsync(ct));

    /// <summary>Get UV sync status for KoreOps.</summary>
    [HttpGet("sync-status/uv")]
    public async Task<IActionResult> GetUvSyncStatus(CancellationToken ct)
        => Ok(await _service.GetUvSyncStatusAsync(ct));

    /// <summary>Get rail sync status for KoreOps.</summary>
    [HttpGet("sync-status/rail")]
    public async Task<IActionResult> GetRailSyncStatus(CancellationToken ct)
        => Ok(await _service.GetRailSyncStatusAsync(ct));

    /// <summary>Get ledger sync status for KoreOps.</summary>
    [HttpGet("sync-status/ledger")]
    public async Task<IActionResult> GetLedgerSyncStatus(CancellationToken ct)
        => Ok(await _service.GetLedgerSyncStatusAsync(ct));

    /// <summary>Validate topology sync across KoreOps.</summary>
    [HttpGet("sync-status/topology")]
    public async Task<IActionResult> ValidateTopologySync(CancellationToken ct)
        => Ok(await _service.ValidateTopologySyncAsync(ct));
}
