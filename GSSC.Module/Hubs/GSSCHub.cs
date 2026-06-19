using Microsoft.AspNetCore.SignalR;

namespace GSSC.Module.Hubs;

public sealed class GSSCHub : Hub
{
    public async Task SubscribeToSRI() =>
        await Groups.AddToGroupAsync(Context.ConnectionId, "sri-updates");

    public async Task SubscribeToModeChanges() =>
        await Groups.AddToGroupAsync(Context.ConnectionId, "mode-changes");

    public async Task SubscribeToDecisions() =>
        await Groups.AddToGroupAsync(Context.ConnectionId, "decisions");

    public async Task SubscribeToDirectives() =>
        await Groups.AddToGroupAsync(Context.ConnectionId, "directives");

    public async Task SubscribeToIncidents() =>
        await Groups.AddToGroupAsync(Context.ConnectionId, "incidents");

    public async Task SubscribeToAlerts() =>
        await Groups.AddToGroupAsync(Context.ConnectionId, "alerts");

    public async Task Unsubscribe(string group) =>
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, group);

    public override async Task OnConnectedAsync()
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, "all-updates");
        await base.OnConnectedAsync();
    }
}
