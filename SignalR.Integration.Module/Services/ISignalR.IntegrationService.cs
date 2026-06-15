namespace SignalR.Integration.Module.Services;

public interface ISignalRIntegrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Hub Management
    Task<HubInfo> GetHubInfoAsync(string hubName);
    Task<IEnumerable<HubInfo>> ListHubsAsync();
    Task<HubStats> GetHubStatsAsync(string hubName);
    
    // Connection Management
    Task<ConnectionResult> ConnectAsync(ConnectRequest request);
    Task<bool> DisconnectAsync(string connectionId);
    Task<ConnectionInfo> GetConnectionInfoAsync(string connectionId);
    Task<IEnumerable<ConnectionInfo>> GetConnectionsAsync(ConnectionQueryRequest query);
    Task<int> GetConnectionCountAsync(string? hubName = null, string? groupName = null);
    
    // Group Management
    Task<bool> AddToGroupAsync(string connectionId, string groupName);
    Task<bool> RemoveFromGroupAsync(string connectionId, string groupName);
    Task<IEnumerable<string>> GetGroupsForConnectionAsync(string connectionId);
    Task<IEnumerable<string>> GetConnectionsInGroupAsync(string groupName);
    Task<GroupInfo> GetGroupInfoAsync(string groupName);
    Task<IEnumerable<GroupInfo>> ListGroupsAsync(string? hubName = null);
    
    // Messaging - Send
    Task<SendResult> SendToConnectionAsync(string connectionId, string method, object[] args);
    Task<SendResult> SendToGroupAsync(string groupName, string method, object[] args);
    Task<SendResult> SendToAllAsync(string hubName, string method, object[] args);
    Task<SendResult> SendToUserAsync(string userId, string method, object[] args);
    Task<SendResult> SendToUsersAsync(IEnumerable<string> userIds, string method, object[] args);
    Task<SendResult> SendToGroupExceptAsync(string groupName, IEnumerable<string> excludedConnectionIds, string method, object[] args);
    
    // Messaging - Broadcast
    Task<BroadcastResult> BroadcastAsync(BroadcastRequest request);
    Task<BroadcastResult> BroadcastToHubAsync(string hubName, BroadcastRequest request);
    
    // User Management
    Task<bool> MapUserToConnectionAsync(string userId, string connectionId);
    Task<bool> UnmapUserFromConnectionAsync(string userId, string connectionId);
    Task<IEnumerable<string>> GetConnectionsForUserAsync(string userId);
    Task<UserPresence> GetUserPresenceAsync(string userId);
    Task<IEnumerable<UserPresence>> GetUsersPresenceAsync(IEnumerable<string> userIds);
    
    // Streaming
    Task<StreamResult> StartStreamAsync(StartStreamRequest request);
    Task<bool> StopStreamAsync(string streamId);
    Task<StreamInfo> GetStreamInfoAsync(string streamId);
    Task<bool> SendStreamItemAsync(string streamId, object item);
    
    // Events & Callbacks
    Task<bool> RegisterEventHandlerAsync(EventHandlerRegistration registration);
    Task<bool> UnregisterEventHandlerAsync(string handlerId);
    Task<IEnumerable<EventHandlerInfo>> ListEventHandlersAsync();
    
    // Metrics & Monitoring
    Task<SignalRMetrics> GetMetricsAsync(MetricsRequest request);
    Task<IEnumerable<MessageLog>> GetMessageLogsAsync(MessageLogQuery query);
}

// Hub Types
public record HubInfo(string HubName, string Endpoint, int ConnectionCount, int GroupCount, bool IsActive, DateTime CreatedAt);
public record HubStats(string HubName, int ConnectionCount, int GroupCount, long MessagesSent, long MessagesReceived, double AvgLatencyMs, DateTime AsOf);

// Connection Types
public record ConnectRequest(string HubName, string? UserId = null, Dictionary<string, string>? Headers = null, Dictionary<string, object>? QueryParams = null);
public record ConnectionResult(bool Success, string? ConnectionId, string? Url, string? AccessToken, string? ErrorMessage);
public record ConnectionInfo(string ConnectionId, string HubName, string? UserId, IEnumerable<string> Groups, DateTime ConnectedAt, DateTime LastActivityAt, string Status);
public record ConnectionQueryRequest(string? HubName = null, string? UserId = null, string? GroupName = null, int Limit = 100);

// Group Types
public record GroupInfo(string GroupName, string HubName, int ConnectionCount, DateTime CreatedAt, DateTime LastActivityAt);

// Messaging Types
public record SendResult(bool Success, string? MessageId, int RecipientsCount, string? ErrorMessage);
public record BroadcastRequest(string Method, object[] Args, IEnumerable<string>? ExcludeConnectionIds = null, Dictionary<string, object>? Metadata = null);
public record BroadcastResult(bool Success, string? BroadcastId, int RecipientsCount, string? ErrorMessage);

// User Types
public record UserPresence(string UserId, bool IsOnline, IEnumerable<string> ConnectionIds, DateTime? LastSeenAt);

// Streaming Types
public record StartStreamRequest(string HubName, string Method, string ConnectionId, Dictionary<string, object>? Metadata = null);
public record StreamResult(bool Success, string? StreamId, string? ErrorMessage);
public record StreamInfo(string StreamId, string HubName, string Method, string ConnectionId, string Status, DateTime StartedAt, long ItemsSent);

// Event Types
public record EventHandlerRegistration(string HubName, string EventName, string CallbackUrl, Dictionary<string, string>? Headers = null);
public record EventHandlerInfo(string HandlerId, string HubName, string EventName, string CallbackUrl, DateTime RegisteredAt, bool IsActive);

// Metrics Types
public record MetricsRequest(DateTime From, DateTime To, string? HubName = null, string Granularity = "minute");
public record SignalRMetrics(int TotalConnections, int ActiveConnections, long MessagesSent, long MessagesReceived, double AvgLatencyMs, IEnumerable<HubMetrics> ByHub, DateTime From, DateTime To);
public record HubMetrics(string HubName, int Connections, long MessagesSent, long MessagesReceived, double AvgLatencyMs);
public record MessageLogQuery(string? HubName = null, string? ConnectionId = null, string? Method = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record MessageLog(string MessageId, string HubName, string Method, string? ConnectionId, string Direction, DateTime Timestamp, int PayloadSize);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int TotalConnections, int ActiveHubs);
