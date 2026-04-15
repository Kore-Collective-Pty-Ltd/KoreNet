using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using FlashMint.Module.Services;

namespace FlashMint.Module.Controllers;

[ApiController]
[Route("api/v1/flashmint")]
[Authorize]
public class FlashMintController : ControllerBase
{
    private readonly IFlashMintService _service;
    private readonly ILogger<FlashMintController> _logger;

    public FlashMintController(IFlashMintService service, ILogger<FlashMintController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteFlashMintAsync([FromBody] FlashMintRequest request)
    {
        var result = await _service.ExecuteFlashMintAsync(request);
        return Ok(result);
    }

    [HttpGet("{operationId}/status")]
    public async Task<IActionResult> GetFlashMintStatusAsync([FromRoute] string operationId)
    {
        var result = await _service.GetFlashMintStatusAsync(operationId);
        return Ok(result);
    }

    [HttpGet("history")]
    public async Task<IActionResult> GetFlashMintHistoryAsync(string? chain = null, string? limit = null)
    {
        var result = await _service.GetFlashMintHistoryAsync(chain, limit);
        return Ok(result);
    }

    [HttpGet("config/{chain}")]
    public async Task<IActionResult> GetFlashMintConfigAsync([FromRoute] string chain)
    {
        var result = await _service.GetFlashMintConfigAsync(chain);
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