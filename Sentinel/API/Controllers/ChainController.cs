using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ChainController : ControllerBase
{
    private readonly ILogger<ChainController> _logger;
    private readonly IChainLaunchService _chainService;

    public ChainController(ILogger<ChainController> logger, IChainLaunchService chainService)
    {
        _logger = logger;
        _chainService = chainService;
    }

    /// <summary>
    /// Launch Chain.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("launch")]
    public async Task<IActionResult> LaunchChain([FromBody] ChainLaunchRequest request)
    {
        try
        {
            var chainId = await _chainService.LaunchChain(request);
            return Ok(new { ChainId = chainId, Status = "Launched", Name = request.ChainName });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error launching chain");
            return StatusCode(500, new { error = "Chain launch failed" });
        }
    }

    /// <summary>
    /// Get Supported Chain Types.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("supported-types")]
    public async Task<IActionResult> GetSupportedChainTypes()
    {
        try
        {
            var chainTypes = await _chainService.GetSupportedChainTypes();
            return Ok(new { ChainTypes = chainTypes, Count = chainTypes.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving supported chain types");
            return StatusCode(500, new { error = "Failed to retrieve chain types" });
        }
    }
}
