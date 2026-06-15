using ALIE.Module.Models;
using ALIE.Module.Services;
using Microsoft.AspNetCore.SignalR;

namespace ALIE.Module.Hubs;

public sealed class ALIEHub : Hub
{
    private readonly IALIEService _alie;
    private readonly ILiquidityTelemetryService _telemetry;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly IInterventionEngineService _intervention;

    public ALIEHub(
        IALIEService alie,
        ILiquidityTelemetryService telemetry,
        IPredictiveLiquidityService predictive,
        IRailIntelligenceService railIntelligence,
        IInterventionEngineService intervention)
    {
        _alie = alie;
        _telemetry = telemetry;
        _predictive = predictive;
        _railIntelligence = railIntelligence;
        _intervention = intervention;
    }

    public async Task GetDashboard()
    {
        var dashboard = await _alie.GetDashboardAsync();
        await Clients.Caller.SendAsync("DashboardUpdate", dashboard);
    }

    public async Task GetSystemIndex()
    {
        var index = await _alie.GetSystemIndexAsync();
        await Clients.Caller.SendAsync("SystemIndexUpdate", index);
    }

    public async Task GetAssetScores(string assetId)
    {
        var scores = await _predictive.CalculateScoresAsync(assetId);
        await Clients.Caller.SendAsync("AssetScoresUpdate", scores);
    }

    public async Task GetRailMetrics()
    {
        var metrics = await _railIntelligence.GetAllRailMetricsAsync();
        await Clients.Caller.SendAsync("RailMetricsUpdate", metrics);
    }

    public async Task SubscribeToAsset(string assetId)
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, $"asset-{assetId}");
        var scores = await _predictive.CalculateScoresAsync(assetId);
        await Clients.Caller.SendAsync("AssetScoresUpdate", scores);
    }

    public async Task UnsubscribeFromAsset(string assetId)
    {
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"asset-{assetId}");
    }

    public async Task SubscribeToAlerts()
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, "alerts");
    }

    public async Task SubscribeToInterventions()
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, "interventions");
        var active = await _intervention.GetActiveActionsAsync();
        await Clients.Caller.SendAsync("ActiveInterventions", active);
    }

    public override async Task OnConnectedAsync()
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, "alie-global");
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, "alie-global");
        await base.OnDisconnectedAsync(exception);
    }
}
