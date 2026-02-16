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

    [HttpPost("refresh")]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public async Task<IActionResult> Refresh([FromBody] ChannelRefreshRequest request, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "system";
        var result = await _channelService.RefreshAsync(request.TenantId, request.TransactionId, actor, ct);
        return Ok(result);
    }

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
