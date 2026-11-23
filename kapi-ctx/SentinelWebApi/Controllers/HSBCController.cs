using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class HSBCController : ControllerBase
{
    private readonly ILogger<HSBCController> _logger;
    private readonly IHSBCDissolvedFundsService _hsbcService;

    public HSBCController(
        ILogger<HSBCController> logger,
        IHSBCDissolvedFundsService hsbcService)
    {
        _logger = logger;
        _hsbcService = hsbcService;
    }

    /// <summary>
    /// Generate Dissolved Funds Documents.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-dissolved-funds-documents")]
    public async Task<IActionResult> GenerateDissolvedFundsDocuments()
    {
        try
        {
            var amount500B = 500_000_000_000m;
            var amount600B = 600_000_000_000m;

            var documents = await _hsbcService.GenerateSupportingDocuments(amount500B, amount600B);

            _logger.LogInformation("Generated {DocumentCount} HSBC dissolved funds documents", documents.Count);

            return Ok(new
            {
                message = "HSBC dissolved funds supporting documents generated successfully",
                documents = documents,
                totalAmount = amount500B + amount600B,
                generatedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating HSBC dissolved funds documents");
            return StatusCode(500, new { error = "Failed to generate HSBC dissolved funds documents" });
        }
    }

    /// <summary>
    /// Get Dissolved Funds Report.
    /// </summary>
    /// <param name="fundType">The type classification.</param>
    /// <param name="amount">The monetary amount.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dissolved-funds-report/{fundType}")]
    public async Task<IActionResult> GetDissolvedFundsReport(string fundType, [FromQuery] decimal amount)
    {
        try
        {
            var report = await _hsbcService.GenerateDissolvedFundsReport(fundType, amount);

            return Ok(new
            {
                fundType = fundType,
                amount = amount,
                report = report,
                generatedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating dissolved funds report for {FundType}", fundType);
            return StatusCode(500, new { error = "Failed to generate dissolved funds report" });
        }
    }
}
