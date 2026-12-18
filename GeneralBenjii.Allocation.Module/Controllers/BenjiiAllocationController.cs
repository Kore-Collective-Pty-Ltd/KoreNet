using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using GeneralBenjii.Allocation.Module.Services;

namespace GeneralBenjii.Allocation.Module.Controllers;

[ApiController]
[Route("api/v1/benjii/allocation")]
[Authorize]
public class BenjiiAllocationController : ControllerBase
{
    private readonly IBenjiiAllocationService _service;
    private readonly ILogger<BenjiiAllocationController> _logger;

    public BenjiiAllocationController(IBenjiiAllocationService service, ILogger<BenjiiAllocationController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("create")]
    public async Task<IActionResult> CreateAllocationAsync([FromBody] CreateAllocationRequest request, CancellationToken ct)
    {
        var result = await _service.CreateAllocationAsync(request, ct);
        return Ok(result);
    }

    [HttpPost("{allocationId}/execute")]
    public async Task<IActionResult> ExecuteAllocationAsync([FromRoute] string allocationId, [FromQuery] string lickSignature, CancellationToken ct)
    {
        var result = await _service.ExecuteAllocationAsync(allocationId, lickSignature, ct);
        return Ok(result);
    }

    [HttpGet("{allocationId}")]
    public async Task<IActionResult> GetAllocationAsync([FromRoute] string allocationId, CancellationToken ct)
    {
        var result = await _service.GetAllocationAsync(allocationId, ct);
        if (result == null) return NotFound();
        return Ok(result);
    }

    [HttpGet("")]
    public async Task<IActionResult> QueryAllocationsAsync([FromQuery] string? portfolioId = null, [FromQuery] string? state = null,
        [FromQuery] string? category = null, [FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var query = new AllocationQuery(portfolioId, state, category, null, null, limit);
        var result = await _service.QueryAllocationsAsync(query, ct);
        return Ok(result);
    }

    [HttpPost("{allocationId}/approve")]
    public async Task<IActionResult> ApproveAllocationAsync([FromRoute] string allocationId, [FromQuery] string approverId, [FromQuery] string lickSignature, CancellationToken ct)
    {
        var result = await _service.ApproveAllocationAsync(allocationId, approverId, lickSignature, ct);
        return Ok(result);
    }

    [HttpPost("{allocationId}/reject")]
    public async Task<IActionResult> RejectAllocationAsync([FromRoute] string allocationId, [FromQuery] string rejecterId, [FromQuery] string? reason = null, CancellationToken ct = default)
    {
        var result = await _service.RejectAllocationAsync(allocationId, rejecterId, reason ?? "No reason provided", ct);
        return Ok(result);
    }

    [HttpPost("{allocationId}/reverse")]
    public async Task<IActionResult> ReverseAllocationAsync([FromRoute] string allocationId, [FromQuery] string reverserId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct)
    {
        var result = await _service.ReverseAllocationAsync(allocationId, reverserId, reason, lickSignature, ct);
        return Ok(result);
    }

    [HttpGet("summary/{portfolioId}")]
    public async Task<IActionResult> GetAllocationSummaryAsync([FromRoute] string portfolioId, CancellationToken ct)
    {
        var result = await _service.GetAllocationSummaryAsync(portfolioId, ct);
        return Ok(result);
    }

    [HttpPost("rebalance/{portfolioId}")]
    public async Task<IActionResult> RebalancePortfolioAsync([FromRoute] string portfolioId, [FromBody] RebalanceRequest request, CancellationToken ct)
    {
        var result = await _service.RebalancePortfolioAsync(portfolioId, request, ct);
        return Ok(result);
    }

    [HttpPut("limits/{portfolioId}")]
    public async Task<IActionResult> SetAllocationLimitsAsync([FromRoute] string portfolioId, [FromBody] AllocationLimits limits, CancellationToken ct)
    {
        var result = await _service.SetAllocationLimitsAsync(portfolioId, limits, ct);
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
