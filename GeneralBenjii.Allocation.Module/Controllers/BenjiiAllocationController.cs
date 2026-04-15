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

    [HttpPost("allocate")]
    public async Task<IActionResult> AllocateFundsAsync([FromBody] AllocationRequest request)
    {
        var result = await _service.AllocateFundsAsync(request);
        return Ok(result);
    }

    [HttpGet("{allocationId}")]
    public async Task<IActionResult> GetAllocationAsync([FromRoute] string allocationId)
    {
        var result = await _service.GetAllocationAsync(allocationId);
        return Ok(result);
    }

    [HttpGet("")]
    public async Task<IActionResult> GetAllAllocationsAsync(string? status = null, string? limit = null)
    {
        var result = await _service.GetAllAllocationsAsync(status, limit);
        return Ok(result);
    }

    [HttpPost("{allocationId}/approve")]
    public async Task<IActionResult> ApproveAllocationAsync([FromRoute] string allocationId, string? approverSignature = null)
    {
        var result = await _service.ApproveAllocationAsync(allocationId, approverSignature);
        return Ok(result);
    }

    [HttpPost("{allocationId}/reject")]
    public async Task<IActionResult> RejectAllocationAsync([FromRoute] string allocationId, string? reason = null, string? rejectorSignature = null)
    {
        var result = await _service.RejectAllocationAsync(allocationId, reason, rejectorSignature);
        return Ok(result);
    }

    [HttpPost("rebalance")]
    public async Task<IActionResult> RebalanceAllocationsAsync(string? strategy = null, string? lickSignature = null)
    {
        var result = await _service.RebalanceAllocationsAsync(strategy, lickSignature);
        return Ok(result);
    }

    [HttpGet("dashboard")]
    public async Task<IActionResult> GetAllocationDashboardAsync()
    {
        var result = await _service.GetAllocationDashboardAsync();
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