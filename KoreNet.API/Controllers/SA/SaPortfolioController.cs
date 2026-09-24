using KoreNet.Payments.SA.Application.Remediation;
using KoreNet.Payments.SA.Application.Remediation.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers.SA;

[ApiController]
[Route("sa")]
[Authorize]
public sealed class SaPortfolioController : ControllerBase
{
    private readonly ISaPortfolioService _portfolioService;
    private readonly ILogger<SaPortfolioController> _logger;

    public SaPortfolioController(ISaPortfolioService portfolioService, ILogger<SaPortfolioController> logger)
    {
        _portfolioService = portfolioService;
        _logger = logger;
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
    [HttpGet("portfolio/snapshot")]
    [ProducesResponseType(typeof(PortfolioSnapshot), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSnapshot(CancellationToken ct)
    {
        var snapshot = await _portfolioService.GetSnapshotAsync(ct);
        return Ok(snapshot);
    }

    /// <summary>
    /// Search Transactions.
    /// </summary>
    /// <param name="bank">The bank parameter.</param>
    /// <param name="state">The state parameter.</param>
    /// <param name="rail">The rail parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("transactions/search")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public IActionResult SearchTransactions(
        [FromQuery] string? bank, [FromQuery] string? state, [FromQuery] string? rail,
        [FromQuery] int limit = 50, [FromQuery] int offset = 0)
    {
        _logger.LogInformation("SA transaction search: bank={Bank}, state={State}, rail={Rail}", bank, state, rail);
        return Ok(new { Items = Array.Empty<object>(), Total = 0, Limit = limit, Offset = offset });
    }

    /// <summary>
    /// Get Transaction Timeline.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("transactions/{id}/timeline")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public IActionResult GetTransactionTimeline(Guid id)
    {
        _logger.LogInformation("SA transaction timeline requested for {TxnId}", id);
        return Ok(new { TransactionId = id, Events = Array.Empty<object>() });
    }
}
