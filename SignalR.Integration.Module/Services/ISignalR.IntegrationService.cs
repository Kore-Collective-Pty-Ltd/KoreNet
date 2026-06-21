namespace SignalR.Integration.Module.Services;

public interface ISignalRIntegrationService
{
    Task<HealthCheckResult> GetHealthAsync();
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
}

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);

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
