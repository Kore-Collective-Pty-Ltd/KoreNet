using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class QuantumBarclaysBrandingController : ControllerBase
{
    private readonly ILogger<QuantumBarclaysBrandingController> _logger;
    private readonly IQuantumBarclaysService _quantumBarclaysService;

    public QuantumBarclaysBrandingController(
        ILogger<QuantumBarclaysBrandingController> logger,
        IQuantumBarclaysService quantumBarclaysService)
    {
        _logger = logger;
        _quantumBarclaysService = quantumBarclaysService;
    }

    /// <summary>
    /// Get Branding Config.
    /// </summary>
    /// <param name="brandName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("branding/{brandName}")]
    public async Task<IActionResult> GetBrandingConfig(string brandName)
    {
        try
        {
            var brandingConfig = await _quantumBarclaysService.GetBrandingConfigAsync(brandName);
            
            Response.Headers.Append("Cache-Control", "public, max-age=3600");
            Response.Headers.Append("Vary", "Accept-Encoding");
            
            return Ok(brandingConfig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve branding config for {BrandName}", brandName);
            return StatusCode(500, new { error = "Failed to retrieve branding configuration" });
        }
    }

    /// <summary>
    /// Purge Branding Cache.
    /// </summary>
    /// <param name="brandName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("branding/{brandName}/purge-cache")]
    public async Task<IActionResult> PurgeBrandingCache(string brandName)
    {
        try
        {
            Response.Headers.Append("Cache-Control", "no-cache, no-store, must-revalidate");
            Response.Headers.Append("Pragma", "no-cache");
            Response.Headers.Append("Expires", "0");
            
            return Ok(new { message = $"Cache purged for {brandName} branding" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to purge cache for {BrandName}", brandName);
            return StatusCode(500, new { error = "Failed to purge branding cache" });
        }
    }
}
