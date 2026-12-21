using Microsoft.AspNetCore.Mvc;
using UBI.Module.Models;
using UBI.Module.Services;

namespace UBI.Module.Controllers;

[ApiController]
[Route("ubi")]
[Produces("application/json")]
public sealed class UbiController : ControllerBase
{
    private readonly IUbiRecipientService _recipients;
    private readonly IUbiDistributionService _distribution;
    private readonly IUbiContractService _contracts;
    private readonly ILogger<UbiController> _logger;

    public UbiController(
        IUbiRecipientService recipients,
        IUbiDistributionService distribution,
        IUbiContractService contracts,
        ILogger<UbiController> logger)
    {
        _recipients = recipients;
        _distribution = distribution;
        _contracts = contracts;
        _logger = logger;
    }

    /// <summary>POST /ubi/recipient/enrol — Enrol a new UBI recipient.</summary>
    [HttpPost("recipient/enrol")]
    [ProducesResponseType(typeof(UbiRecipient), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Enrol([FromBody] UbiRecipient recipient, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _recipients.EnrolAsync(recipient, ct);
        return CreatedAtAction(nameof(GetRecipient), new { id = result.RecipientId }, result);
    }

    /// <summary>GET /ubi/recipient/{id} — Get recipient by ID.</summary>
    [HttpGet("recipient/{id}")]
    [ProducesResponseType(typeof(UbiRecipient), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetRecipient(string id, CancellationToken ct)
    {
        var result = await _recipients.GetRecipientAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /ubi/recipient/{id}/verify — Verify a recipient.</summary>
    [HttpPost("recipient/{id}/verify")]
    [ProducesResponseType(typeof(UbiRecipient), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> Verify(string id, CancellationToken ct)
    {
        try { return Ok(await _recipients.VerifyRecipientAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "RECIPIENT_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>GET /ubi/recipient/nation/{nationCode} — Get recipients by nation.</summary>
    [HttpGet("recipient/nation/{nationCode}")]
    [ProducesResponseType(typeof(IReadOnlyList<UbiRecipient>), 200)]
    public async Task<IActionResult> GetByNation(string nationCode, CancellationToken ct) =>
        Ok(await _recipients.GetByNationAsync(nationCode, ct));

    /// <summary>POST /ubi/distribution/cycle — Create a distribution cycle.</summary>
    [HttpPost("distribution/cycle")]
    [ProducesResponseType(typeof(DistributionCycle), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> CreateCycle([FromBody] DistributionCycle cycle, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _distribution.CreateCycleAsync(cycle, ct);
        return CreatedAtAction(nameof(GetCycle), new { id = result.CycleId }, result);
    }

    /// <summary>POST /ubi/distribution/{cycleId}/execute — Execute a distribution cycle.</summary>
    [HttpPost("distribution/{cycleId}/execute")]
    [ProducesResponseType(typeof(IReadOnlyList<UbiDisbursement>), 202)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> ExecuteCycle(string cycleId, CancellationToken ct)
    {
        try { return Accepted(await _distribution.ExecuteCycleAsync(cycleId, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "CYCLE_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>GET /ubi/distribution/{id} — Get distribution cycle.</summary>
    [HttpGet("distribution/{id}")]
    [ProducesResponseType(typeof(DistributionCycle), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetCycle(string id, CancellationToken ct)
    {
        var result = await _distribution.GetCycleAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /ubi/contract — Register a UBI smart contract.</summary>
    [HttpPost("contract")]
    [ProducesResponseType(typeof(UbiContract), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RegisterContract([FromBody] UbiContract contract, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _contracts.RegisterContractAsync(contract, ct);
        return CreatedAtAction(nameof(GetContract), new { id = result.ContractId }, result);
    }

    /// <summary>GET /ubi/contract/{id} — Get UBI contract.</summary>
    [HttpGet("contract/{id}")]
    [ProducesResponseType(typeof(UbiContract), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetContract(string id, CancellationToken ct)
    {
        var result = await _contracts.GetContractAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "UBI" });
}
