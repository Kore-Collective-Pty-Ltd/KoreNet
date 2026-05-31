using Microsoft.AspNetCore.Mvc;
using SovereignGlobal.Module.Models;
using SovereignGlobal.Module.Services;

namespace SovereignGlobal.Module.Controllers;

[ApiController]
[Route("sovereign-global")]
[Produces("application/json")]
public sealed class SovereignGlobalController : ControllerBase
{
    private readonly IUnResolutionService _un;
    private readonly IImfDebtService _imf;
    private readonly IBisAlignmentService _bis;
    private readonly ICentralBankInteropService _centralBank;
    private readonly ILogger<SovereignGlobalController> _logger;

    public SovereignGlobalController(
        IUnResolutionService un,
        IImfDebtService imf,
        IBisAlignmentService bis,
        ICentralBankInteropService centralBank,
        ILogger<SovereignGlobalController> logger)
    {
        _un = un;
        _imf = imf;
        _bis = bis;
        _centralBank = centralBank;
        _logger = logger;
    }

    // ── UN ────────────────────────────────────────────────────────────────

    /// <summary>POST /sovereign-global/un/resolution — File a UN resolution.</summary>
    [HttpPost("un/resolution")]
    [ProducesResponseType(typeof(UnResolution), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> FileResolution([FromBody] UnResolution resolution, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _un.FileResolutionAsync(resolution, ct);
        return CreatedAtAction(nameof(GetResolution), new { id = result.ResolutionId }, result);
    }

    /// <summary>GET /sovereign-global/un/resolution/{id} — Get a UN resolution.</summary>
    [HttpGet("un/resolution/{id}")]
    [ProducesResponseType(typeof(UnResolution), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetResolution(string id, CancellationToken ct)
    {
        var result = await _un.GetResolutionAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /sovereign-global/un/resolutions — List all UN resolutions.</summary>
    [HttpGet("un/resolutions")]
    [ProducesResponseType(typeof(IReadOnlyList<UnResolution>), 200)]
    public async Task<IActionResult> GetResolutions(CancellationToken ct) =>
        Ok(await _un.GetAllAsync(ct));

    /// <summary>POST /sovereign-global/un/resolution/{id}/alignment — Set KoreNet alignment.</summary>
    [HttpPost("un/resolution/{id}/alignment")]
    [ProducesResponseType(typeof(UnResolution), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> SetAlignment(string id, [FromQuery] string alignment, CancellationToken ct)
    {
        try { return Ok(await _un.SetAlignmentAsync(id, alignment, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "RESOLUTION_NOT_FOUND", message = ex.Message }); }
    }

    // ── IMF ───────────────────────────────────────────────────────────────

    /// <summary>POST /sovereign-global/imf/debt — Record IMF debt position.</summary>
    [HttpPost("imf/debt")]
    [ProducesResponseType(typeof(ImfDebtRecord), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RecordDebt([FromBody] ImfDebtRecord record, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _imf.RecordDebtAsync(record, ct);
        return CreatedAtAction(nameof(GetDebtRecord), new { id = result.RecordId }, result);
    }

    /// <summary>GET /sovereign-global/imf/debt/{id} — Get IMF debt record.</summary>
    [HttpGet("imf/debt/{id}")]
    [ProducesResponseType(typeof(ImfDebtRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetDebtRecord(string id, CancellationToken ct)
    {
        var result = await _imf.GetRecordAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /sovereign-global/imf/debt/nation/{nationCode} — Get IMF debt by nation.</summary>
    [HttpGet("imf/debt/nation/{nationCode}")]
    [ProducesResponseType(typeof(ImfDebtRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetDebtByNation(string nationCode, CancellationToken ct)
    {
        var result = await _imf.GetByNationAsync(nationCode, ct);
        return result is null ? NotFound() : Ok(result);
    }

    // ── BIS ───────────────────────────────────────────────────────────────

    /// <summary>POST /sovereign-global/bis/alignment — Assess BIS regulatory alignment.</summary>
    [HttpPost("bis/alignment")]
    [ProducesResponseType(typeof(BisAlignment), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> AssessBisAlignment([FromBody] BisAlignment alignment, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _bis.AssessAlignmentAsync(alignment, ct);
        return CreatedAtAction(nameof(GetBisAlignment), new { id = result.AlignmentId }, result);
    }

    /// <summary>GET /sovereign-global/bis/alignment/{id} — Get BIS alignment assessment.</summary>
    [HttpGet("bis/alignment/{id}")]
    [ProducesResponseType(typeof(BisAlignment), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetBisAlignment(string id, CancellationToken ct)
    {
        var result = await _bis.GetAlignmentAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    // ── CENTRAL BANK ──────────────────────────────────────────────────────

    /// <summary>POST /sovereign-global/centralbank/interop — Initiate central bank interoperability.</summary>
    [HttpPost("centralbank/interop")]
    [ProducesResponseType(typeof(CentralBankInteropRequest), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> InitiateInterop([FromBody] CentralBankInteropRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _centralBank.InitiateInteropAsync(request, ct);
        return Accepted(result);
    }

    /// <summary>GET /sovereign-global/centralbank/interop/{id} — Get interop status.</summary>
    [HttpGet("centralbank/interop/{id}")]
    [ProducesResponseType(typeof(CentralBankInteropRequest), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetInterop(string id, CancellationToken ct)
    {
        var result = await _centralBank.GetInteropAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /sovereign-global/centralbank/interop/{id}/settle — Settle an interop.</summary>
    [HttpPost("centralbank/interop/{id}/settle")]
    [ProducesResponseType(typeof(CentralBankInteropRequest), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> SettleInterop(string id, CancellationToken ct)
    {
        try { return Ok(await _centralBank.SettleInteropAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "INTEROP_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "SovereignGlobal" });
}
