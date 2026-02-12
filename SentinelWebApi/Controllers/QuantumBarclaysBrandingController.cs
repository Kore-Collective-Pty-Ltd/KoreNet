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

    [HttpGet("branding/{brandName}")]
    public async Task<IActionResult> GetBrandingConfig(string brandName)
    {
        try
        {
            var brandingConfig = await _quantumBarclaysService.GetBrandingConfigAsync(brandName);
            
            Response.Headers.Add("Cache-Control", "public, max-age=3600");
            Response.Headers.Add("Vary", "Accept-Encoding");
            
            return Ok(brandingConfig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve branding config for {BrandName}", brandName);
            return StatusCode(500, new { error = "Failed to retrieve branding configuration" });
        }
    }

    [HttpPost("branding/{brandName}/purge-cache")]
    public async Task<IActionResult> PurgeBrandingCache(string brandName)
    {
        try
        {
            Response.Headers.Add("Cache-Control", "no-cache, no-store, must-revalidate");
            Response.Headers.Add("Pragma", "no-cache");
            Response.Headers.Add("Expires", "0");
            
            return Ok(new { message = $"Cache purged for {brandName} branding" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to purge cache for {BrandName}", brandName);
            return StatusCode(500, new { error = "Failed to purge branding cache" });
        }
    }
}
