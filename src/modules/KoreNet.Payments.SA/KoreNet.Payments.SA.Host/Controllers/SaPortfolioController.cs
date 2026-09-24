using KoreNet.Payments.SA.Application.Remediation;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("sa/portfolio")]
public sealed class SaPortfolioController : ControllerBase
{
    private readonly ISaPortfolioService _portfolioService;

    public SaPortfolioController(ISaPortfolioService portfolioService)
    {
        _portfolioService = portfolioService;
    }

    /// <summary>
    /// Get Snapshot.
    /// </summary>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("snapshot")]
    public async Task<IActionResult> GetSnapshot(CancellationToken ct)
    {
        var snapshot = await _portfolioService.GetSnapshotAsync(ct);
        return Ok(snapshot);
    }
}
