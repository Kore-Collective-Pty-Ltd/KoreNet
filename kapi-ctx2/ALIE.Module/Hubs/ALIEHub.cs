using ALIE.Module.Models;
using ALIE.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.SignalR;

namespace ALIE.Module.Hubs;

[Authorize]
public sealed class ALIEHub : Hub
{
    private readonly IALIEService _alie;
    private readonly ILiquidityTelemetryService _telemetry;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly IInterventionEngineService _intervention;
    private readonly ILogger<ALIEHub> _logger;

    public ALIEHub(
        IALIEService alie,
        ILiquidityTelemetryService telemetry,
        IPredictiveLiquidityService predictive,
        IRailIntelligenceService railIntelligence,
        IInterventionEngineService intervention,
        ILogger<ALIEHub> logger)
    {
        _alie = alie;
        _telemetry = telemetry;
        _predictive = predictive;
        _railIntelligence = railIntelligence;
        _intervention = intervention;
        _logger = logger;
    }

    public override async Task OnConnectedAsync()
    {
        var userId = Context.User?.Identity?.Name ?? "anonymous";
        var zeroTrustToken = Context.GetHttpContext()?.Request.Headers["X-Zero-Trust-Token"].FirstOrDefault();
        _logger.LogInformation("ALIEHub connected connectionId={ConnectionId} user={User} hasZeroTrustToken={HasToken}",
            Context.ConnectionId, userId, !string.IsNullOrEmpty(zeroTrustToken));
        await Groups.AddToGroupAsync(Context.ConnectionId, "alie-global");
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        _logger.LogInformation("ALIEHub disconnected connectionId={ConnectionId}", Context.ConnectionId);
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, "alie-global");
        await base.OnDisconnectedAsync(exception);
    }

    public async Task GetDashboard()
    {
        try
        {
            var dashboard = await _alie.GetDashboardAsync();
            await Clients.Caller.SendAsync("DashboardUpdate", dashboard);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetDashboard failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Failed to load dashboard", correlationId = Context.ConnectionId });
        }
    }

    public async Task GetSystemIndex()
    {
        try
        {
            var index = await _alie.GetSystemIndexAsync();
            await Clients.Caller.SendAsync("SystemIndexUpdate", index);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetSystemIndex failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Failed to load system index", correlationId = Context.ConnectionId });
        }
    }

    public async Task GetAssetScores(string assetId)
    {
        try
        {
            var scores = await _predictive.CalculateScoresAsync(assetId);
            await Clients.Caller.SendAsync("AssetScoresUpdate", scores);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAssetScores failed assetId={AssetId} connectionId={ConnectionId}", assetId, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Failed to load asset scores", correlationId = Context.ConnectionId });
        }
    }

    public async Task GetRailMetrics()
    {
        try
        {
            var metrics = await _railIntelligence.GetAllRailMetricsAsync();
            await Clients.Caller.SendAsync("RailMetricsUpdate", metrics);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetRailMetrics failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Failed to load rail metrics", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToAsset(string assetId)
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, $"asset-{assetId}");
            var scores = await _predictive.CalculateScoresAsync(assetId);
            await Clients.Caller.SendAsync("AssetScoresUpdate", scores);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToAsset failed assetId={AssetId} connectionId={ConnectionId}", assetId, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task UnsubscribeFromAsset(string assetId)
    {
        try
        {
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"asset-{assetId}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UnsubscribeFromAsset failed assetId={AssetId} connectionId={ConnectionId}", assetId, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Unsubscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToAlerts()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "alerts");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToAlerts failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToInterventions()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "interventions");
            var active = await _intervention.GetActiveActionsAsync();
            await Clients.Caller.SendAsync("ActiveInterventions", active);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToInterventions failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }
}
