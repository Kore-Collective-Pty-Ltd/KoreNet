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
