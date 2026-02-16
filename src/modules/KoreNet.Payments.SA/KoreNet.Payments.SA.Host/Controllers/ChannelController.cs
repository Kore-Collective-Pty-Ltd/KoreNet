using KoreNet.Channel.SA.Application.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("channel")]
public sealed class ChannelController : ControllerBase
{
    private readonly IChannelRefreshService _channelSvc;

    public ChannelController(IChannelRefreshService channelSvc)
    {
        _channelSvc = channelSvc;
    }

    [HttpPost("refresh")]
    public async Task<IActionResult> Refresh([FromBody] ChannelRefreshRequest request, CancellationToken ct)
    {
        var result = await _channelSvc.RefreshAsync(request.TenantId, request.TransactionId, request.Actor ?? "system", ct);
        return Ok(result);
    }

    [HttpGet("sync-status")]
    public async Task<IActionResult> GetSyncStatus([FromQuery] Guid? transactionId, CancellationToken ct)
    {
        var results = await _channelSvc.GetSyncStatusAsync(transactionId, ct);
        return Ok(new { count = results.Count, syncLogs = results });
    }
}

public sealed record ChannelRefreshRequest
{
    public Guid TenantId { get; init; }
    public Guid? TransactionId { get; init; }
    public string? Actor { get; init; }
}
