using ACB.Module.Models;
using ACB.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace ACB.Module.Controllers;

[ApiController]
[Route("acb")]
[Produces("application/json")]
public sealed class AcbController : ControllerBase
{
    private readonly IClearingService _clearing;
    private readonly IInterbankSettlementService _settlement;
    private readonly ICorridorLiquidityService _liquidity;
    private readonly ISovereignSettlementCoordinatorService _sovereign;
    private readonly ILogger<AcbController> _logger;

    public AcbController(
        IClearingService clearing,
        IInterbankSettlementService settlement,
        ICorridorLiquidityService liquidity,
        ISovereignSettlementCoordinatorService sovereign,
        ILogger<AcbController> logger)
    {
        _clearing = clearing;
        _settlement = settlement;
        _liquidity = liquidity;
        _sovereign = sovereign;
        _logger = logger;
    }

    /// <summary>POST /acb/clearing — Submit a regional clearing instruction.</summary>
    [HttpPost("clearing")]
    [ProducesResponseType(typeof(ClearingResult), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SubmitClearing([FromBody] ClearingInstruction instruction, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var result = await _clearing.ProcessClearingAsync(instruction, ct);
            return Accepted(result);
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Clearing instruction rejected: {InstructionId}", instruction.InstructionId);
            return BadRequest(new { error = "CLEARING_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /acb/clearing/{id} — Retrieve clearing result.</summary>
    [HttpGet("clearing/{id}")]
    [ProducesResponseType(typeof(ClearingResult), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetClearing(string id, CancellationToken ct)
    {
        var result = await _clearing.GetClearingResultAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /acb/settlement — Submit interbank settlement.</summary>
    [HttpPost("settlement")]
    [ProducesResponseType(typeof(ClearingResult), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SubmitSettlement([FromBody] InterbankSettlementRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var result = await _settlement.SettleAsync(request, ct);
            return Accepted(result);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = "SETTLEMENT_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /acb/liquidity/{corridorId} — Get corridor liquidity position.</summary>
    [HttpGet("liquidity/{corridorId}")]
    [ProducesResponseType(typeof(CorridorLiquidityPosition), 200)]
    public async Task<IActionResult> GetLiquidity(string corridorId, CancellationToken ct) =>
        Ok(await _liquidity.GetLiquidityAsync(corridorId, ct));

    /// <summary>GET /acb/liquidity — Get all corridor liquidity positions.</summary>
    [HttpGet("liquidity")]
    [ProducesResponseType(typeof(IReadOnlyList<CorridorLiquidityPosition>), 200)]
    public async Task<IActionResult> GetAllLiquidity(CancellationToken ct) =>
        Ok(await _liquidity.GetAllCorridorsAsync(ct));

    /// <summary>POST /acb/sovereign/coordinate — Coordinate sovereign settlement via central bank.</summary>
    [HttpPost("sovereign/coordinate")]
    [ProducesResponseType(typeof(ClearingResult), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> CoordinateSovereign([FromBody] SovereignCoordinationRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var result = await _sovereign.CoordinateSovereignSettlementAsync(request, ct);
            return Accepted(result);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = "SOVEREIGN_COORDINATION_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "ACB" });
}
