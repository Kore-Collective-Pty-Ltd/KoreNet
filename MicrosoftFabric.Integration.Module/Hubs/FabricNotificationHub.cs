using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.SignalR;

namespace MicrosoftFabric.Integration.Module.Hubs;

/// <summary>Real-time channel for Microsoft Fabric ledger verification and job status events.</summary>
[Authorize]
public sealed class FabricNotificationHub : Hub
{
    public const string GroupName = "fabric-notifications";

    public override async Task OnConnectedAsync()
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, GroupName);
        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, GroupName);
        await base.OnDisconnectedAsync(exception);
    }
}

public sealed record LedgerVerifiedNotification(
    bool Verified,
    long EntryCount,
    long AccountCount,
    long CurrencyMismatchCount,
    long LatestBalanceMismatchCount,
    DateTimeOffset? LastEntryUtc,
    DateTimeOffset VerifiedAtUtc,
    string? ErrorMessage);

public sealed record JobStatusChangedNotification(
    string ItemId,
    string? JobType,
    string Status,
    DateTimeOffset ObservedAtUtc);

public interface IFabricNotificationPublisher
{
    Task PublishLedgerVerifiedAsync(LedgerVerifiedNotification notification, CancellationToken cancellationToken = default);
    Task PublishJobStatusChangedAsync(JobStatusChangedNotification notification, CancellationToken cancellationToken = default);
}

public sealed class FabricNotificationPublisher : IFabricNotificationPublisher
{
    private readonly IHubContext<FabricNotificationHub> _hubContext;

    public FabricNotificationPublisher(IHubContext<FabricNotificationHub> hubContext)
    {
        _hubContext = hubContext;
    }

    public Task PublishLedgerVerifiedAsync(LedgerVerifiedNotification notification, CancellationToken cancellationToken = default) =>
        _hubContext.Clients.Group(FabricNotificationHub.GroupName)
            .SendAsync("LedgerVerified", notification, cancellationToken);

    public Task PublishJobStatusChangedAsync(JobStatusChangedNotification notification, CancellationToken cancellationToken = default) =>
        _hubContext.Clients.Group(FabricNotificationHub.GroupName)
            .SendAsync("JobStatusChanged", notification, cancellationToken);
}
