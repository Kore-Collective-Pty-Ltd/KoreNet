using KoreNet.GovernanceDashboard.Services;
using Microsoft.AspNetCore.SignalR;

namespace KoreNet.GovernanceDashboard.Hubs;

/// <summary>
/// SignalR hub for real-time governance dashboard updates.
/// Pushes governance decisions, topology changes, and system health to connected clients.
/// </summary>
public sealed class GovernanceHub : Hub
{
    private readonly GovernanceDashboardDataService _dataService;
    private readonly ILogger<GovernanceHub> _logger;

    public GovernanceHub(GovernanceDashboardDataService dataService, ILogger<GovernanceHub> logger)
    {
        _dataService = dataService;
        _logger = logger;
    }

    public async Task RequestRecentDecisions(int count = 50)
    {
        var records = await _dataService.GetRecentAuditRecordsAsync(count);
        await Clients.Caller.SendAsync("ReceiveRecentDecisions", records);
    }

    public async Task RequestDecisionStats()
    {
        var stats = await _dataService.GetDecisionStatsAsync();
        await Clients.Caller.SendAsync("ReceiveDecisionStats", stats);
    }

    public async Task RequestSystemHealth()
    {
        var health = await _dataService.GetSystemHealthAsync();
        await Clients.Caller.SendAsync("ReceiveSystemHealth", health);
    }

    public override async Task OnConnectedAsync()
    {
        _logger.LogInformation("Dashboard client connected: {ConnectionId}", Context.ConnectionId);
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        _logger.LogInformation("Dashboard client disconnected: {ConnectionId}", Context.ConnectionId);
        await base.OnDisconnectedAsync(exception);
    }
}
