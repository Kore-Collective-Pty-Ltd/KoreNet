using KoreNet.Channel.SA.Application.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers.SA;

[ApiController]
[Route("channel")]
[Authorize]
public sealed class ChannelController : ControllerBase
{
    private readonly IChannelRefreshService _channelService;
    private readonly ILogger<ChannelController> _logger;

    public ChannelController(IChannelRefreshService channelService, ILogger<ChannelController> logger)
    {
        _channelService = channelService;
        _logger = logger;
    }

    /// <summary>
    /// Refresh.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("refresh")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> Refresh([FromBody] ChannelRefreshRequest request, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "system";
        var result = await _channelService.RefreshAsync(request.TenantId, request.TransactionId, actor, ct);
        return Ok(result);
    }

    /// <summary>
    /// Get Sync Status.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sync-status")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSyncStatus([FromQuery] Guid? transactionId, CancellationToken ct)
    {
        var logs = await _channelService.GetSyncStatusAsync(transactionId, ct);
        return Ok(new { Items = logs, Total = logs.Count });
    }
}

public sealed record ChannelRefreshRequest
{
    public Guid TenantId { get; init; }
    public Guid? TransactionId { get; init; }
}
