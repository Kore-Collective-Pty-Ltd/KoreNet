using AFRA.Module.Models;
using AFRA.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace AFRA.Module.Controllers;

[ApiController]
[Route("afra")]
[Produces("application/json")]
public sealed class AfraController : ControllerBase
{
    private readonly IResourceRegistryService _registry;
    private readonly ICommodityValuationService _valuation;
    private readonly IReserveBackingService _backing;
    private readonly ILogger<AfraController> _logger;

    public AfraController(
        IResourceRegistryService registry,
        ICommodityValuationService valuation,
        IReserveBackingService backing,
        ILogger<AfraController> logger)
    {
        _registry = registry;
        _valuation = valuation;
        _backing = backing;
        _logger = logger;
    }

    /// <summary>POST /afra/resource — Register a sovereign resource asset.</summary>
    [HttpPost("resource")]
    [ProducesResponseType(typeof(ResourceAsset), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RegisterResource([FromBody] ResourceAsset asset, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _registry.RegisterAssetAsync(asset, ct);
        return CreatedAtAction(nameof(GetResource), new { id = result.AssetId }, result);
    }

    /// <summary>GET /afra/resource/{id} — Retrieve resource asset by ID.</summary>
    [HttpGet("resource/{id}")]
    [ProducesResponseType(typeof(ResourceAsset), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetResource(string id, CancellationToken ct)
    {
        var result = await _registry.GetAssetAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /afra/resource/nation/{nationCode} — Get all resources for a nation.</summary>
    [HttpGet("resource/nation/{nationCode}")]
    [ProducesResponseType(typeof(IReadOnlyList<ResourceAsset>), 200)]
    public async Task<IActionResult> GetByNation(string nationCode, CancellationToken ct) =>
        Ok(await _registry.GetByNationAsync(nationCode, ct));

    /// <summary>GET /afra/commodity/{code}/valuation — Get commodity valuation.</summary>
    [HttpGet("commodity/{code}/valuation")]
    [ProducesResponseType(typeof(CommodityValuation), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetCommodityValuation(string code, CancellationToken ct)
    {
        try { return Ok(await _valuation.GetValuationAsync(code, ct)); }
        catch (KeyNotFoundException) { return NotFound(new { error = "COMMODITY_NOT_FOUND", code }); }
    }

    /// <summary>GET /afra/commodity/valuations — Get all commodity valuations.</summary>
    [HttpGet("commodity/valuations")]
    [ProducesResponseType(typeof(IReadOnlyList<CommodityValuation>), 200)]
    public async Task<IActionResult> GetAllValuations(CancellationToken ct) =>
        Ok(await _valuation.GetAllValuationsAsync(ct));

    /// <summary>POST /afra/reserve/backing — Submit GRU reserve backing contribution.</summary>
    [HttpPost("reserve/backing")]
    [ProducesResponseType(typeof(ReserveBackingContribution), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SubmitBacking([FromBody] ReserveBackingContribution contribution, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _backing.SubmitBackingAsync(contribution, ct);
        return Accepted(result);
    }

    /// <summary>GET /afra/reserve/total — Get total USD reserve backing.</summary>
    [HttpGet("reserve/total")]
    [ProducesResponseType(typeof(object), 200)]
    public async Task<IActionResult> GetReserveTotal(CancellationToken ct) =>
        Ok(new { totalUsd = await _backing.GetTotalReserveBackingUsdAsync(ct), asAt = DateTimeOffset.UtcNow });

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "AFRA" });
}
