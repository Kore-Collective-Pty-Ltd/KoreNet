using Microsoft.AspNetCore.Mvc;
using RTGSConnector.Module.Models;
using RTGSConnector.Module.Services;

namespace RTGSConnector.Module.Controllers;

[ApiController]
[Route("api/pasa")]
public class PasaController : ControllerBase
{
    private readonly IPasaSettlementClient _client;
    private readonly IRtgsLedger _ledger;
    private readonly ILogger<PasaController> _log;

    public PasaController(IPasaSettlementClient client, IRtgsLedger ledger, ILogger<PasaController> log)
    {
        _client = client;
        _ledger = ledger;
        _log    = log;
    }

    [HttpPost("universal/settle")]
    public async Task<IActionResult> Settle([FromBody] PasaSettlementRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return ValidationProblem(ModelState);
        try
        {
            var result = await _client.SettleAsync(request, ct);
            return result.State == ApoState.FAILED
                ? StatusCode(502, result)
                : Ok(result);
        }
        catch (RailNotProvisionedException ex)
        {
            // Deterministic pre-submission refusal — surfaced with explicit FAILED
            // evidence so callers may fail over or terminate; never an unknown outcome.
            return StatusCode(502, new { error = ex.Message, uetr = request.Uetr, state = "FAILED", disposition = "RAIL_ENDPOINT_UNPROVISIONED", failClosed = true, preSubmission = true });
        }
        catch (ArgumentException ex)   { return BadRequest(new { error = ex.Message }); }
        catch (UnauthorizedAccessException ex) { return StatusCode(401, new { error = ex.Message }); }
        catch (Exception ex)
        {
            _log.LogError(ex, "PASA settle failure for UETR {uetr}", request.Uetr);
            return StatusCode(502, new { error = ex.Message, uetr = request.Uetr, failClosed = true });
        }
    }

    [HttpGet("{uetr}")]
    public async Task<IActionResult> Get(string uetr)
    {
        var rec = await _ledger.GetAsync(uetr);
        return rec is null ? NotFound(new { uetr, error = "not found" }) : Ok(rec);
    }

    [HttpGet]
    public async Task<IActionResult> List([FromQuery] int limit = 100)
        => Ok(await _ledger.ListAsync(SettlementRail.PASA_UNIVERSAL, Math.Min(limit, 500)));
}
