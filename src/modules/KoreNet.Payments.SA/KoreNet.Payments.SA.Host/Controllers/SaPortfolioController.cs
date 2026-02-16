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

    [HttpGet("snapshot")]
    public async Task<IActionResult> GetSnapshot(CancellationToken ct)
    {
        var snapshot = await _portfolioService.GetSnapshotAsync(ct);
        return Ok(snapshot);
    }
}
