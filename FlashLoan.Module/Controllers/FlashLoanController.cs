using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using FlashLoan.Module.Services;

namespace FlashLoan.Module.Controllers;

[ApiController]
[Route("api/v1/flashloan")]
[Authorize]
public class FlashLoanController : ControllerBase
{
    private readonly IFlashLoanService _service;
    private readonly ILogger<FlashLoanController> _logger;

    public FlashLoanController(IFlashLoanService service, ILogger<FlashLoanController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteFlashLoanAsync([FromBody] FlashLoanRequest request)
    {
        var result = await _service.ExecuteFlashLoanAsync(request);
        return Ok(result);
    }

    [HttpGet("{operationId}/status")]
    public async Task<IActionResult> GetFlashLoanStatusAsync([FromRoute] string operationId)
    {
        var result = await _service.GetFlashLoanStatusAsync(operationId);
        return Ok(result);
    }

    [HttpGet("history")]
    public async Task<IActionResult> GetFlashLoanHistoryAsync(string? chain = null, string? limit = null)
    {
        var lim = int.TryParse(limit, out var l) ? l : 100;
        var result = await _service.GetFlashLoanHistoryAsync(chain, lim);
        return Ok(result);
    }

    [HttpGet("config/{chain}")]
    public async Task<IActionResult> GetFlashLoanConfigAsync([FromRoute] string chain)
    {
        var result = await _service.GetFlashLoanConfigAsync(chain);
        return Ok(result);
    }

    [HttpPost("calculate-fee")]
    public async Task<IActionResult> CalculateFlashLoanFeeAsync(string? chain = null, string? tokenAddress = null, string? amount = null)
    {
        var amt = decimal.TryParse(amount, out var a) ? a : 0m;
        var result = await _service.CalculateFlashLoanFeeAsync(chain ?? string.Empty, tokenAddress ?? string.Empty, amt);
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