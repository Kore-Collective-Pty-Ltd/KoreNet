namespace SignalR.Integration.Module.Services;

public interface ISignalRService
{
    Task<bool> SendToUserAsync(string userId, string method, object message);
    Task<bool> SendToGroupAsync(string groupName, string method, object message);
    Task<bool> SendToAllAsync(string method, object message);
    Task<bool> AddToGroupAsync(string connectionId, string groupName);
    Task<bool> RemoveFromGroupAsync(string connectionId, string groupName);
    Task<IEnumerable<ConnectedClient>> GetConnectedClientsAsync();
    Task<IEnumerable<string>> GetUserConnectionsAsync(string userId);
    Task<IEnumerable<string>> GetGroupMembersAsync(string groupName);
    Task<bool> DisconnectUserAsync(string userId, string reason);
    Task<HubStatistics> GetHubStatisticsAsync();
    Task<bool> BroadcastNotificationAsync(NotificationMessage notification);
    Task<bool> SendTransactionUpdateAsync(string userId, TransactionUpdate update);
    Task<bool> SendAlertAsync(string userId, AlertMessage alert);
    Task<IEnumerable<HubGroup>> GetActiveGroupsAsync();
    Task<bool> CreateGroupAsync(string groupName, GroupConfiguration config);
}

public record ConnectedClient(
    string ConnectionId, string UserId, DateTime ConnectedAt,
    string? IpAddress, string? UserAgent, string[] Groups);

public record HubStatistics(
    int TotalConnections, int UniqueUsers, int ActiveGroups,
    long MessagesSent, long MessagesReceived,
    double AverageLatencyMs, DateTime LastUpdated);

public record NotificationMessage(
    string NotificationId, string Type, string Title,
    string Body, string? ActionUrl, DateTime Timestamp,
    Dictionary<string, object>? Data);

public record TransactionUpdate(
    string TransactionId, string KoreId, string Status,
    decimal Amount, string Currency, DateTime Timestamp,
    string? Message);

public record AlertMessage(
    string AlertId, string Severity, string Title,
    string Description, DateTime Timestamp, bool RequiresAction);

public record HubGroup(
    string GroupName, int MemberCount, DateTime CreatedAt,
    GroupConfiguration Config);

public record GroupConfiguration(
    int MaxMembers, bool RequiresAuthentication,
    string[] AllowedRoles, bool PersistMessages);
