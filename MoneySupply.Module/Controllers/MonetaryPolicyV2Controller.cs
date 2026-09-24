using Microsoft.AspNetCore.Mvc;
using MoneySupply.Module.Services;

namespace MoneySupply.Module.Controllers;

[ApiController]
[Route("api/monetary-policy/v2")]
public sealed class MonetaryPolicyV2Controller : ControllerBase
{
    private readonly IMonetaryPolicyV2Service _svc;
    private readonly ILogger<MonetaryPolicyV2Controller> _log;

    public MonetaryPolicyV2Controller(
        IMonetaryPolicyV2Service svc,
        ILogger<MonetaryPolicyV2Controller> log)
    {
        _svc = svc;
        _log = log;
    }

    /// <summary>Execute an M1 burn cycle — retires M1 and credits M0 symmetrically.</summary>
    [HttpPost("burn-cycle")]
    [ProducesResponseType(typeof(BurnCycleResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ExecuteBurnCycle(
        [FromBody] BurnCycleRequest request,
        CancellationToken ct)
    {
        if (request is null)
            return BadRequest(new { error = "Request body is required." });

        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be positive." });

        _log.LogInformation("[MPv2] HTTP burn-cycle requested: {Amount} {Currency} vault={SourceVault}",
            request.Amount, request.Currency, request.SourceVault);

        var result = await _svc.ExecuteBurnCycleAsync(request, ct);

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>Seed the sovereign M0 reserve from genesis — once only.</summary>
    [HttpPost("seed-genesis")]
    [ProducesResponseType(typeof(GenesisReserveSeedResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SeedGenesis(
        [FromBody] GenesisReserveSeedRequest request,
        CancellationToken ct)
    {
        if (request is null)
            return BadRequest(new { error = "Request body is required." });

        var result = await _svc.SeedGenesisReserveAsync(request, ct);

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>Mint KUSDv2 (M1) to a vault, bounded by the reserve ratio.</summary>
    [HttpPost("mint-m1")]
    [ProducesResponseType(typeof(MintM1Result), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> MintM1(
        [FromBody] MintM1Request request,
        CancellationToken ct)
    {
        if (request is null)
            return BadRequest(new { error = "Request body is required." });

        var result = await _svc.MintM1Async(request, ct);

        if (!result.Success)
            return BadRequest(new { error = result.ErrorMessage });

        return Ok(result);
    }

    /// <summary>Return the live monetary policy state for a given currency.</summary>
    [HttpGet("state/{currency}")]
    [ProducesResponseType(typeof(MonetaryPolicyState), 200)]
    public async Task<IActionResult> GetPolicyState(string currency, CancellationToken ct)
    {
        var state = await _svc.GetPolicyStateAsync(currency, ct);
        return Ok(state);
    }

    /// <summary>Return the most recent burn cycle records.</summary>
    [HttpGet("burn-cycles/{currency}")]
    [ProducesResponseType(typeof(IReadOnlyList<BurnCycleRecord>), 200)]
    public async Task<IActionResult> GetBurnCycleHistory(
        string currency,
        [FromQuery] int limit = 20,
        CancellationToken ct = default)
    {
        var history = await _svc.GetBurnCycleHistoryAsync(currency, limit, ct);
        return Ok(history);
    }

    /// <summary>Update the reserve ratio (policy governance).</summary>
    [HttpPost("reserve-ratio")]
    [ProducesResponseType(200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SetReserveRatio(
        [FromBody] SetReserveRatioRequest request,
        CancellationToken ct)
    {
        if (request is null)
            return BadRequest(new { error = "Request body is required." });

        var ok = await _svc.SetReserveRatioAsync(request, ct);

        if (!ok)
            return BadRequest(new { error = "Reserve ratio update rejected by policy engine." });

        return Ok(new { updated = true });
    }
}
