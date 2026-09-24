using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;

namespace GSSC.Module.Hubs;

[Authorize]
public sealed class GSSCHub : Hub
{
    private readonly ILogger<GSSCHub> _logger;

    public GSSCHub(ILogger<GSSCHub> logger)
    {
        _logger = logger;
    }

    public override async Task OnConnectedAsync()
    {
        var userId = Context.User?.Identity?.Name ?? "anonymous";
        var zeroTrustToken = Context.GetHttpContext()?.Request.Headers["X-Zero-Trust-Token"].FirstOrDefault();
        _logger.LogInformation("GSSCHub connected connectionId={ConnectionId} user={User} hasZeroTrustToken={HasToken}",
            Context.ConnectionId, userId, !string.IsNullOrEmpty(zeroTrustToken));
        await Groups.AddToGroupAsync(Context.ConnectionId, "all-updates");
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        _logger.LogInformation("GSSCHub disconnected connectionId={ConnectionId}", Context.ConnectionId);
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, "all-updates");
        await base.OnDisconnectedAsync(exception);
    }

    public async Task SubscribeToSRI()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "sri-updates");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToSRI failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToModeChanges()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "mode-changes");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToModeChanges failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToDecisions()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "decisions");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToDecisions failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToDirectives()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "directives");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToDirectives failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
        }
    }

    public async Task SubscribeToIncidents()
    {
        try
        {
            await Groups.AddToGroupAsync(Context.ConnectionId, "incidents");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SubscribeToIncidents failed connectionId={ConnectionId}", Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Subscribe failed", correlationId = Context.ConnectionId });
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

    public async Task Unsubscribe(string group)
    {
        try
        {
            await Groups.RemoveFromGroupAsync(Context.ConnectionId, group);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Unsubscribe failed group={Group} connectionId={ConnectionId}", group, Context.ConnectionId);
            await Clients.Caller.SendAsync("Error", new { message = "Unsubscribe failed", correlationId = Context.ConnectionId });
        }
    }
}
