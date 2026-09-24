using GRU.Module.Models;
using GRU.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace GRU.Module.Controllers;

[ApiController]
[Route("gru")]
[Produces("application/json")]
public sealed class GruController : ControllerBase
{
    private readonly IGruStateService _state;
    private readonly IOracleInputService _oracle;
    private readonly IReserveBasketService _basket;
    private readonly IGruValuationEngine _valuation;
    private readonly ILogger<GruController> _logger;

    public GruController(
        IGruStateService state,
        IOracleInputService oracle,
        IReserveBasketService basket,
        IGruValuationEngine valuation,
        ILogger<GruController> logger)
    {
        _state = state;
        _oracle = oracle;
        _basket = basket;
        _valuation = valuation;
        _logger = logger;
    }

    /// <summary>GET /gru/state — Get current GRU state.</summary>
    [HttpGet("state")]
    [ProducesResponseType(typeof(GruState), 200)]
    public async Task<IActionResult> GetState(CancellationToken ct) =>
        Ok(await _state.GetCurrentStateAsync(ct));

    /// <summary>POST /gru/oracle/input — Submit oracle price input.</summary>
    [HttpPost("oracle/input")]
    [ProducesResponseType(typeof(OracleInput), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SubmitOracleInput([FromBody] OracleInput input, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _oracle.AcceptInputAsync(input, ct);
        return Accepted(result);
    }

    /// <summary>POST /gru/valuation/compute — Trigger GRU valuation computation.</summary>
    [HttpPost("valuation/compute")]
    [ProducesResponseType(typeof(GruValuationResult), 200)]
    public async Task<IActionResult> ComputeValuation(CancellationToken ct) =>
        Ok(await _valuation.ComputeValuationAsync(ct));

    /// <summary>GET /gru/basket — Get reserve basket composition.</summary>
    [HttpGet("basket")]
    [ProducesResponseType(typeof(ReserveBasket), 200)]
    public async Task<IActionResult> GetBasket(CancellationToken ct) =>
        Ok(await _basket.GetBasketAsync(ct));

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "GRU" });
}
