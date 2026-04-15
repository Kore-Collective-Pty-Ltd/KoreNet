using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using AtomicSettlement.Module.Services;

namespace AtomicSettlement.Module.Controllers;

[ApiController]
[Route("api/v1/atomic")]
[Authorize]
public class AtomicSettlementController : ControllerBase
{
    private readonly IAtomicSettlementService _service;
    private readonly ILogger<AtomicSettlementController> _logger;

    public AtomicSettlementController(IAtomicSettlementService service, ILogger<AtomicSettlementController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("swaps/initiate")]
    public async Task<IActionResult> InitiateAtomicSwapAsync([FromBody] AtomicSwapRequest request)
    {
        var result = await _service.InitiateAtomicSwapAsync(request);
        return Ok(result);
    }

    [HttpPost("swaps/{swapId}/complete")]
    public async Task<IActionResult> CompleteAtomicSwapAsync([FromRoute] string swapId, [FromQuery] string secret, [FromQuery] string lickSignature)
    {
        var result = await _service.CompleteAtomicSwapAsync(swapId, secret, lickSignature);
        return Ok(result);
    }

    [HttpPost("swaps/{swapId}/refund")]
    public async Task<IActionResult> RefundAtomicSwapAsync([FromRoute] string swapId, [FromQuery] string lickSignature)
    {
        var result = await _service.RefundAtomicSwapAsync(swapId, lickSignature);
        return Ok(result);
    }

    [HttpPost("settlement/initiate")]
    public async Task<IActionResult> InitiateAtomicSettlementAsync([FromBody] AtomicSettlementRequest request)
    {
        var result = await _service.InitiateAtomicSettlementAsync(request);
        return Ok(result);
    }

    [HttpPost("settlement/{settlementId}/finalize")]
    public async Task<IActionResult> FinalizeSettlementAsync([FromRoute] string settlementId, [FromQuery] string lickSignature)
    {
        var result = await _service.FinalizeSettlementAsync(settlementId, lickSignature);
        return Ok(result);
    }

    [HttpGet("swaps/{swapId}")]
    public async Task<IActionResult> GetSwapAsync([FromRoute] string swapId)
    {
        var result = await _service.GetSwapAsync(swapId);
        return Ok(result);
    }

    [HttpGet("swaps/active")]
    public async Task<IActionResult> GetActiveSwapsAsync()
    {
        var result = await _service.GetActiveSwapsAsync();
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy ? Ok(new { status = "healthy", version = "7.7.7" }) : StatusCode(503);
    }
}
